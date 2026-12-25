#!/usr/bin/env python3
"""Continuous multi-coin portfolio backtest of Kronos on Upbit KRW markets.

Needs kronos_upbit_bench.py in the same folder. See README_UPBIT.md.

  python kronos_upbit_backtest.py selftest
  python kronos_upbit_backtest.py fetch
  python kronos_upbit_backtest.py run --kronos ./Kronos
"""
from __future__ import annotations

import argparse
import json
import tempfile
import time
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd

import kronos_upbit_bench as kb

STABLE = {"USDT", "USDC", "USDS", "USD1", "USDE", "DAI", "TUSD", "PYUSD", "FDUSD", "RLUSD"}
LIQ_DAYS = 30            # universe = top N by trailing 30-day traded value
RECENT_15M = pd.Timedelta(days=180)
DAILY_FROM = "2023-06-01"
BTC = "KRW-BTC"
MIN_REBALANCES = 60      # shorter tests are reported but never pass


# ---------------------------------------------------------------- data
def start_of(name, a, end):
    if a.start:
        return pd.Timestamp(a.start)
    if name == "15m":
        return max(pd.Timestamp(kb.PRETRAIN_END), (end - RECENT_15M).floor("D"))
    return pd.Timestamp(kb.PRETRAIN_END)


def daily_value(data):
    """Traded value per day and market (NaN before listing, 0 on days without trades)."""
    out = {}
    for f in sorted(Path(data).glob("KRW-*_1d.csv")):
        d = pd.read_csv(f, parse_dates=["ts"]).set_index("ts")["amount"]
        out[f.name[:-7]] = d
    if not out:
        raise SystemExit("No daily candles. Run `fetch` first.")
    A = pd.DataFrame(out).sort_index()
    A = A.reindex(pd.date_range(A.index[0], A.index[-1], freq="1D"))
    listed = A.notna().cummax()
    return A.fillna(0.0).where(listed)


class Universe:
    """Point-in-time liquidity ranking: only days that closed before `t` are used."""

    def __init__(self, value, size):
        self.liq, self.size = value.rolling(LIQ_DAYS, min_periods=LIQ_DAYS).mean(), size

    def at(self, t):
        k = self.liq.index.searchsorted(t - pd.Timedelta(days=1), side="right") - 1
        if k < 0:
            return []
        r = self.liq.iloc[k].dropna()
        return list(r[r > 0].sort_values(ascending=False, kind="stable").index[:self.size])


def cmd_fetch(a):
    import requests
    out = Path(a.data)
    out.mkdir(parents=True, exist_ok=True)
    end = pd.Timestamp(a.end) if a.end else pd.Timestamp.now(tz="UTC").tz_localize(None)
    names = a.intervals.split(",")

    def get(s, m, name, start):
        f = out / f"{m}_{name}.csv"
        if f.exists() and not a.refresh:
            return
        df = kb.fetch_market(s, a.api, m, kb.INTERVALS[name], start, end, a.pause)
        if df is None or df.empty:
            print(f"WARN {m} {name}: no data")
            return
        tmp = f.with_suffix(".tmp")
        df.to_csv(tmp, index=False)
        tmp.replace(f)

    with requests.Session() as s:
        ms = [x["market"] for x in kb.http_get(s, f"{a.api}/v1/market/all", {})]
        ms = sorted(m for m in ms if m.startswith("KRW-") and m[4:] not in STABLE)
        print(f"{len(ms)} KRW markets (stablecoins excluded)")
        for i, m in enumerate(ms, 1):
            get(s, m, "1d", pd.Timestamp(DAILY_FROM))
            print(f"\r1d {i}/{len(ms)} {m:<14}", end="", flush=True)
        print()
        uni = Universe(daily_value(out), a.universe)
        for name in [n for n in names if n != "1d"]:
            iv, t0 = kb.INTERVALS[name], start_of(name, a, end)
            need = sorted(set().union({BTC}, *(uni.at(t) for t in pd.date_range(t0, end, freq="1D"))))
            print(f"{name}: {len(need)} markets were in the top {a.universe} since {t0.date()}")
            for i, m in enumerate(need, 1):
                get(s, m, name, t0 - (iv.lookback + 600) * pd.Timedelta(iv.freq))
                print(f"\r{name} {i}/{len(need)} {m:<14}", end="", flush=True)
            print()


def load(data, name):
    """All coins on one grid. Gaps carry the last close with zero volume and filled=True."""
    ms = sorted(f.name[:-len(name) - 5] for f in Path(data).glob(f"KRW-*_{name}.csv"))
    panel = kb.load_panel(data, name, ms)
    if BTC not in panel:
        raise SystemExit(f"{BTC} {name} candles are required as a benchmark; run `fetch`.")
    end = max(d.index[-1] for d in panel.values())
    for m, d in panel.items():
        d = d.reindex(pd.date_range(d.index[0], end, freq=kb.INTERVALS[name].freq))
        miss = d.close.isna()
        d["close"] = d.close.ffill()
        for c in ("open", "high", "low"):
            d[c] = d[c].fillna(d.close)
        d[["volume", "amount"]] = d[["volume", "amount"]].fillna(0.0)
        d["filled"] = d.filled.where(~miss, True).astype(bool)
        panel[m] = d
    return panel


# ---------------------------------------------------------------- forecasts (resumable)
def plan(panel, uni, iv, start, max_fill):
    """(t0, market, row) for every rebalance. Uses nothing at or after t0."""
    idx = panel[BTC].index
    grid = idx[idx >= start]
    rebal = [grid[k] for k in range(0, len(grid) - iv.horizon, iv.horizon)]
    rows = []
    for t0 in rebal:
        for m in uni.at(t0):
            d = panel.get(m)
            if d is None:
                continue
            i = d.index.searchsorted(t0)
            if i < iv.lookback or d.filled.values[i - iv.lookback:i].mean() > max_fill:
                continue
            rows.append((t0, m, i))
    return rebal, rows


def forecast(engine, panel, rows, iv, a, cache=None):
    L, H = iv.lookback, iv.horizon
    cols = ["t0", "market", "anchored", "raw", "momentum"]
    done = pd.DataFrame(columns=cols)
    if cache and cache.exists():
        done = pd.read_csv(cache, parse_dates=["t0"])
    seen = set(zip(done.t0, done.market))
    todo, parts, t_start = [r for r in rows if (r[0], r[1]) not in seen], [done], time.time()
    if seen:
        print(f"  resuming: {len(seen)} forecasts already saved")
    for b in range(0, len(todo), a.batch):
        chunk, X, XS, YS, norm = todo[b:b + a.batch], [], [], [], []
        for t0, m, i in chunk:
            d = panel[m]
            x, mu, sd = kb.normalize(kb.features(d, i - L, i, a.volume))
            X.append(x)
            XS.append(kb.time_features(d.index[i - L:i]))
            YS.append(kb.time_features(pd.date_range(t0, periods=H, freq=iv.freq)))
            norm.append((mu[3], sd[3]))
        P = engine.paths(*map(np.stack, (X, XS, YS)), a.samples, T=0.6, top_p=0.9)[..., 3]
        out = []
        for j, (t0, m, i) in enumerate(chunk):
            c, (mu, sd) = panel[m].close.values, norm[j]
            pp = np.maximum(P[j] * sd + mu, c[i - 1] * 1e-3)
            end = pp[:, -1].mean()
            out.append((t0, m, end / pp[:, 0].mean() - 1, end / c[i - 1] - 1, c[i - 1] / c[i - L] - 1))
        part = pd.DataFrame(out, columns=cols)
        parts.append(part)
        if cache:
            # fixed format: pandas drops the time when every row of a chunk is midnight
            part.to_csv(cache, mode="a", header=not cache.exists(), index=False, date_format="%Y-%m-%d %H:%M:%S")
        n, el = b + len(chunk), time.time() - t_start
        print(f"\r  {n}/{len(todo)} forecasts, {el:.0f}s, ETA {el / n * (len(todo) - n) / 60:.0f} min ", end="", flush=True)
    print()
    keep = pd.DataFrame([r[:2] for r in rows], columns=["t0", "market"])
    return keep.merge(pd.concat([p for p in parts if len(p)]), on=["t0", "market"], how="left")


# ---------------------------------------------------------------- portfolio
def simulate(weights_at, R, side):
    """weights_at(p) -> (S, M) target weights (sum <= 1, the rest is cash).
    R: (P, M) open-to-open returns. Fees are charged on traded value only."""
    P, w, net, turn = len(R), None, [], []
    for p in range(P):
        W = weights_at(p)
        w = np.zeros_like(W) if w is None else w
        t = np.abs(W - w).sum(1)
        g = 1 + W @ R[p]
        w = W * (1 + R[p]) / g[:, None]
        f = 1 - side * t
        if p == P - 1:  # liquidate at the end
            f = f * (1 - side * w.sum(1))
        net.append(f * g - 1)
        turn.append(t)
    return np.stack(net, 1), np.stack(turn, 1)


def bar_equity(W, net, turn, side, O, C, starts, H):
    """Equity at every bar close, for drawdown and Sharpe."""
    eq, out = 1.0, []
    for p, s in enumerate(starts):
        out.append(eq * (1 - side * turn[p]) * (1 + (C[s:s + H] / O[s] - 1) @ W[p]))
        eq *= 1 + net[p]
    out = np.concatenate(out)
    out[-1] = eq
    return out


def top_k(score, uni, K, threshold=None):
    """Equal 1/K weights for the K best scores; unused slots stay in cash."""
    S = np.where(uni & np.isfinite(score), score, -np.inf)
    W = np.zeros_like(S)
    for p, row in enumerate(S):
        pick = np.argsort(-row, kind="stable")[:K]
        pick = pick[np.isfinite(row[pick])]
        if threshold is not None:
            pick = pick[row[pick] > threshold]
        W[p, pick] = 1 / K
    return W


def random_sims(counts, uni, R, K, side, n, rng):
    """Same number of positions per rebalance (order shuffled), random coins: tests picks and timing."""
    M = uni.shape[1]
    order = np.argsort(rng.random((n, len(counts))), 1)
    cap = uni.sum(1)

    def at(p):
        k = np.minimum(counts[order[:, p]], cap[p])
        key = np.where(uni[p], rng.random((n, M)), np.inf)
        rank = np.argsort(np.argsort(key, 1), 1)
        return (rank < k[:, None]) / K
    return np.prod(1 + simulate(at, R, side)[0], 1) - 1


def summarize(eq, times, W, turn):
    s = pd.Series(np.r_[1.0, eq], index=[times[0] - (times[1] - times[0])] + list(times))
    d = s.resample("1D").last().ffill().pct_change().dropna()
    yrs = max((times[-1] - times[0]).total_seconds() / 31_557_600, 1e-9)
    return {"total": float(eq[-1] - 1), "cagr": float(max(eq[-1], 1e-12) ** (1 / yrs) - 1),
            "sharpe": float(d.mean() / d.std() * np.sqrt(365)) if d.std() > 0 else None,
            "mdd": float((s / s.cummax() - 1).min()), "exposure": float(W.sum(1).mean()),
            "turnover": float(np.sum(turn))}


def backtest(fc, panel, rebal, iv, a, seed=0):
    ms = sorted(set(fc.market) | {BTC})
    grid = panel[BTC].index
    O = np.stack([panel[m].open.reindex(grid).values for m in ms], 1)
    C = np.stack([panel[m].close.reindex(grid).values for m in ms], 1)
    starts, H = grid.searchsorted(pd.DatetimeIndex(rebal)), iv.horizon
    R = O[starts + H] / O[starts] - 1
    piv = lambda c: fc.pivot(index="t0", columns="market", values=c).reindex(index=rebal, columns=ms).values.astype(float)
    sig, raw, mom = piv("anchored"), piv("raw"), piv("momentum")
    uni = np.isfinite(sig) & np.isfinite(R)
    R, O, C = np.nan_to_num(R), np.where(np.isfinite(O), O, 1.0), np.where(np.isfinite(C), C, 1.0)
    btc = np.zeros_like(sig)
    btc[:, ms.index(BTC)] = 1.0
    W = {"Kronos": top_k(sig, uni, a.top, a.cost),
         "Kronos raw": top_k(raw, uni, a.top, a.cost),
         "Equal weight": uni / np.maximum(uni.sum(1, keepdims=True), 1),
         "BTC hold": btc,
         "Momentum": top_k(mom, uni, a.top, 0.0),
         "Reversal": top_k(-mom, uni, a.top, 0.0)}
    times = grid[starts[0]:starts[-1] + H]
    side, stat, curves, nets = a.cost / 2, {}, {}, {}
    for k, w in W.items():
        net, turn = simulate(lambda p, w=w: w[p][None], R, side)
        nets[k] = net[0]
        curves[k] = bar_equity(w, net[0], turn[0], side, O, C, starts, H)
        stat[k] = summarize(curves[k], times, w, turn[0])
    kw = W["Kronos"]
    counts = np.rint(kw.sum(1) * a.top).astype(int)
    rnd = random_sims(counts, uni, R, a.top, side, a.sims, np.random.default_rng(seed))
    tot = stat["Kronos"]["total"]
    res = {"period": [str(times[0]), str(times[-1])], "rebalances": len(rebal), "coins": int(uni.any(0).sum()),
           "avg_universe": float(uni.sum(1).mean()), "positions": int(counts.sum()),
           "stats": stat, "random_median": float(np.median(rnd)), "random_p95": float(np.quantile(rnd, 0.95)),
           "p_random": float(((rnd >= tot).sum() + 1) / (len(rnd) + 1)) if counts.sum() else 1.0}
    on = kw > 0
    res["win_rate"] = float((R[on] > a.cost).mean()) if on.any() else None
    res["cost_sensitivity"] = {
        f"{c:.2%}": {k: float(np.prod(1 + simulate(lambda p, k=k: W[k][p][None], R, c / 2)[0]) - 1)
                     for k in ("Kronos", "Equal weight")} for c in (0.0, 0.001, 0.002, 0.004)}
    t = pd.DatetimeIndex(rebal)
    lab = [f"{y} H{1 if m <= 6 else 2}" for y, m in zip(t.year, t.month)]
    res["subperiods"] = {k: g for k, g in pd.DataFrame(
        {k: nets[k] for k in ("Kronos", "Equal weight", "BTC hold")}).groupby(np.array(lab)).apply(
        lambda g: (1 + g).prod() - 1).to_dict("index").items()}
    # one coin at a time: long for a horizon when the forecast beats the cost, otherwise cash
    coins = []
    for j, m in enumerate(ms):
        u = uni[:, j]
        if not u.any():
            continue
        r, s = R[u, j], sig[u, j]
        go = s > a.cost
        coins.append({"market": m, "n": int(u.sum()), "trades": int(go.sum()),
                      "mae_ratio": float(np.abs(s - r).mean() / max(np.abs(r).mean(), 1e-12)),
                      "hit_rate": float((np.sign(s) == np.sign(r))[r != 0].mean()) if (r != 0).any() else None,
                      "kronos_net": float(np.prod(np.where(go, (1 + r) * (1 - a.cost), 1.0)) - 1),
                      "hold": float(np.prod(1 + r) - 1)})
    return res, pd.DataFrame(coins).sort_values("n", ascending=False), curves, times, rnd


def judge(all_res):
    names = list(all_res)
    # always correct for all three intervals, also when they are run one at a time
    ps = [all_res[n]["p_random"] for n in names]
    adj = kb.holm(ps + [1.0] * (len(kb.INTERVALS) - len(ps)))
    out = {}
    for n, p in zip(names, adj):
        s = all_res[n]["stats"]
        sh = lambda k: s[k]["sharpe"] if s[k]["sharpe"] is not None else 0.0
        c = {"profit": s["Kronos"]["total"] > 0,
             "beats_benchmarks": sh("Kronos") > max(sh("Equal weight"), sh("BTC hold")),
             "beats_random": p < 0.05,
             "enough_data": all_res[n]["rebalances"] >= MIN_REBALANCES}
        out[n] = {**{k: bool(v) for k, v in c.items()}, "p_holm": p, "pass": bool(all(c.values()))}
    return out


# ---------------------------------------------------------------- output
def plot(curves, times, name, a, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.ticker import FixedLocator, FuncFormatter, MaxNLocator, NullLocator
    ink, muted = "#191919", "#666666"
    fig, ax = plt.subplots(figsize=(10, 5.2), dpi=150)
    ser = [("Kronos", "#257de0"), ("Equal weight", "#f47230"), ("BTC hold", "#00b894")]
    ends = []
    for k, col in ser:
        y = curves[k] * 100
        ax.plot(times, y, color=col, lw=2, label=k, solid_capstyle="round", zorder=3)
        ends.append([np.log(y[-1]), k, y[-1], col])
    ax.set_yscale("log")
    lo, hi = np.log(ax.get_ylim())
    gap = (hi - lo) * 0.055
    ends.sort()
    for q in range(1, len(ends)):  # keep end labels apart
        ends[q][0] = max(ends[q][0], ends[q - 1][0] + gap)
    x1 = times[-1] + (times[-1] - times[0]) * 0.015
    for ly, k, v, col in ends:
        ax.plot(times[-1], v, "o", ms=7, color=col, mec="white", mew=1.5, zorder=4, clip_on=False)
        ax.text(x1, np.exp(ly), f"{k} {v:,.0f}", color=ink, fontsize=9, va="center")
    ax.axhline(100, color=muted, lw=1, ls=(0, (6, 4)), zorder=1)
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:,.0f}"))
    if hi - lo < 2:  # under about 7x range, round linear steps read better than powers of ten
        tv = MaxNLocator(7, steps=[1, 2, 2.5, 5, 10]).tick_values(np.exp(lo), np.exp(hi))
        ax.yaxis.set_major_locator(FixedLocator([v for v in tv if np.exp(lo) <= v <= np.exp(hi)]))
        ax.yaxis.set_minor_locator(NullLocator())
    ax.grid(axis="y", color="#e7e7e7", lw=0.8)
    for sp in ("top", "right", "left"):
        ax.spines[sp].set_visible(False)
    ax.spines["bottom"].set_color("#c2c2c2")
    ax.tick_params(colors=muted, labelsize=9, length=0, which="both")
    fig.suptitle(f"Kronos top {a.top} on Upbit, {name} candles", x=0.06, ha="left", color=ink, fontsize=13)
    ax.set_title(f"Start = 100, log scale, after {a.cost:.2%} round-trip cost", loc="left", color=muted, fontsize=9.5)
    fig.subplots_adjust(left=0.06, right=0.84, top=0.87, bottom=0.08)
    fig.savefig(path)
    plt.close(fig)


def report(all_res, coins, ver, a, path):
    pc = lambda x: "-" if x is None or not np.isfinite(x) else f"{x:+.1%}"
    nu = lambda x, d=2: "-" if x is None or not np.isfinite(x) else f"{x:.{d}f}"
    ox = lambda b: "O" if b else "X"
    L = ["# Kronos × 업비트 다종목 백테스트", "",
         f"- 모델 `{a.model}`, 샘플 {a.samples}개. 직전 30일 거래대금 상위 {a.universe}개 중 최대 {a.top}개를 동일 비중 매수, 공매도 없음",
         f"- 왕복 비용 {a.cost:.2%}. 예측 수익률이 이 비용보다 클 때만 매수하고 남는 자금은 현금", "",
         "## 판정", "", "| 봉 | 결과 | 수익 | 샤프 > 균등·BTC | 무작위보다 나음 (보정 p) | 리밸런싱 60회 이상 |", "|---|---|---|---|---|---|"]
    for n, v in ver.items():
        L.append(f"| {n} | {'**통과**' if v['pass'] else '불통과'} | {ox(v['profit'])} | {ox(v['beats_benchmarks'])} | {ox(v['beats_random'])} ({nu(v['p_holm'], 3)}) | {ox(v['enough_data'])} |")
    ko = {"Kronos": "**Kronos**", "Kronos raw": "Kronos (보정 전 출력)", "Equal weight": "균등 보유", "BTC hold": "BTC 보유", "Momentum": "모멘텀", "Reversal": "반전"}
    for n, r in all_res.items():
        c = coins[n]
        L += ["", f"## {n}", "", f"{r['period'][0]} ~ {r['period'][1]} (UTC), 리밸런싱 {r['rebalances']}회, 코인 {r['coins']}개, 매수 {r['positions']}건, 비용 차감 승률 {nu((r['win_rate'] or 0) * 100, 1)}%", "",
              f"![{n}](equity_{n}.png)", "",
              "| 전략 | 총수익 | 연수익 | 샤프 | 최대낙폭 | 평균 투자비중 |", "|---|---|---|---|---|---|"]
        for k, s in r["stats"].items():
            L.append(f"| {ko[k]} | {pc(s['total'])} | {pc(s['cagr'])} | {nu(s['sharpe'])} | {pc(s['mdd'])} | {s['exposure']:.0%} |")
        L.append(f"| 무작위 선택 (중앙값 / 상위 5%) | {pc(r['random_median'])} / {pc(r['random_p95'])} | - | - | - | - |")
        L += ["", "| 왕복 비용 | Kronos | 균등 보유 |", "|---|---|---|"]
        L += [f"| {k} | {pc(v['Kronos'])} | {pc(v['Equal weight'])} |" for k, v in r["cost_sensitivity"].items()]
        L += ["", "| 구간 | Kronos | 균등 보유 | BTC 보유 |", "|---|---|---|---|"]
        L += [f"| {k} | {pc(v['Kronos'])} | {pc(v['Equal weight'])} | {pc(v['BTC hold'])} |" for k, v in r["subperiods"].items()]
        q = c[c.n >= 20]
        if len(q):
            L += ["", f"코인별(예측 20회 이상 {len(q)}개): naive보다 오차가 작은 코인 {int((q.mae_ratio < 1).sum())}개, 단순 보유보다 수익이 높은 코인 {int((q.kronos_net > q.hold).sum())}개", "",
                  "| 코인 | 예측 | 매수 | MAE 비율 | 방향 적중 | Kronos 순수익 | 같은 구간 보유 |", "|---|---|---|---|---|---|---|"]
            for x in q.head(40).itertuples():
                L.append(f"| {x.market} | {x.n} | {x.trades} | {nu(x.mae_ratio)} | {nu((x.hit_rate or 0) * 100, 0)}% | {pc(x.kronos_net)} | {pc(x.hold)} |")
    L += ["", "MAE 비율은 1보다 작아야 '가격이 그대로'라는 예측보다 낫습니다. 코인별 결과는 참고용이며, 잘 나온 코인만 골라 쓰면 과최적화입니다.", "",
          "현재 상장된 코인만 조회되므로 그사이 상장폐지된 코인은 빠져 있습니다. 모든 전략의 수익이 실제보다 좋게 나올 수 있습니다."]
    Path(path).write_text("\n".join(L) + "\n", encoding="utf-8")


def cmd_run(a):
    import torch
    K = kb.import_kronos(a.kronos)
    dev = kb.pick_device(a.device)
    print(f"device: {dev}, loading {a.model}")
    tok, model = K.KronosTokenizer.from_pretrained(a.tokenizer), K.Kronos.from_pretrained(a.model)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    uni, all_res, coins = Universe(daily_value(a.data), a.universe), {}, {}
    for name in a.intervals.split(","):
        iv, panel = kb.INTERVALS[name], load(a.data, name)
        start = start_of(name, a, panel[BTC].index[-1])
        if start < pd.Timestamp(kb.PRETRAIN_END):
            print(f"WARN start is before {kb.PRETRAIN_END}: contaminated by pre-training data")
        rebal, rows = plan(panel, uni, iv, start, a.max_fill)
        if len(rebal) < 2 or not rows:
            raise SystemExit(f"Not enough {name} data after {start}")
        print(f"[{name}] {start.date()} ~, {len(rebal)} rebalances, {len(rows)} forecasts")
        eng = kb.Engine(model, tok, dev, K.sample_from_logits)
        torch.manual_seed(a.seed)
        liquid = {m: panel[m] for m in uni.at(start)[:10] if m in panel}
        eng.s2_pos, info = kb.choose_s2(eng, liquid or {BTC: panel[BTC]}, iv, a.volume, cut=start)
        print(f"  s2 positions: {eng.s2_pos} {info}")
        cache, key = out / f"forecasts_{name}.csv", out / f"forecasts_{name}.json"
        cfg = {k: getattr(a, k) for k in ("model", "tokenizer", "samples", "volume", "universe", "max_fill", "seed")} | {"start": str(start), "s2": eng.s2_pos}
        if a.fresh:
            cache.unlink(missing_ok=True)
        elif cache.exists() and (not key.exists() or json.loads(key.read_text()) != cfg):
            raise SystemExit(f"{cache} was made with other settings. Use --fresh or another --out.")
        key.write_text(json.dumps(cfg))
        fc = forecast(eng, panel, rows, iv, a, cache)
        r, c, curves, times, _ = backtest(fc, panel, rebal, iv, a, a.seed)
        r["s2"] = {"used": eng.s2_pos, **info}
        all_res[name], coins[name] = r, c
        c.to_csv(out / f"coins_{name}.csv", index=False)
        pd.DataFrame(curves, index=times).to_csv(out / f"equity_{name}.csv", index_label="ts")
        plot(curves, times, name, a, out / f"equity_{name}.png")
    ver = judge(all_res)
    (out / "summary.json").write_text(json.dumps({"results": all_res, "verdicts": ver}, indent=2, ensure_ascii=False), encoding="utf-8")
    report(all_res, coins, ver, a, out / "report.md")
    print((out / "report.md").read_text(encoding="utf-8"))


# ---------------------------------------------------------------- self test
def cmd_selftest(a):
    """No download, no torch: accounting, look-ahead and statistics on synthetic data."""
    rng = np.random.default_rng(0)
    # 1) accounting against an explicit cash-and-units ledger
    P, M, side = 30, 4, 0.001
    O = np.exp(np.cumsum(rng.normal(0, 0.05, (P + 1, M)), 0))
    W = rng.dirichlet(np.ones(M + 1), P)[:, :M]
    net, _ = simulate(lambda p: W[p][None], O[1:] / O[:-1] - 1, side)
    cash, units = 1.0, np.zeros(M)
    for p in range(P):
        eq = cash + units @ O[p]
        fee = side * np.abs(W[p] * eq - units * O[p]).sum()
        units = W[p] * (eq - fee) / O[p]
        cash = (eq - fee) - units @ O[p]
    v = units @ O[P]
    ledger = cash + v * (1 - side)
    print(f"accounting: simulator {np.prod(1 + net):.8f}, ledger {ledger:.8f}")
    assert abs(np.prod(1 + net) / ledger - 1) < 1e-9

    # 2) changing anything at or after T must not change decisions made up to T
    iv, days = kb.INTERVALS["4h"], pd.date_range("2024-01-01", "2025-06-30", freq="1D")
    bars = pd.date_range(days[0], days[-1] + pd.Timedelta(hours=20), freq="4h")
    ms = [BTC] + [f"KRW-C{i}" for i in range(14)]

    def world(r):
        pan, val = {}, {}
        for m in ms:
            c = 1000 * np.exp(np.cumsum(r.normal(0, 0.012, len(bars))))
            o = np.r_[c[0], c[:-1]]
            v = r.gamma(2, 1, len(bars)) * np.exp(np.cumsum(r.normal(0, 0.03, len(bars))))
            pan[m] = pd.DataFrame({"open": o, "high": np.maximum(o, c), "low": np.minimum(o, c), "close": c,
                                   "volume": v, "amount": v * c, "filled": False}, index=bars)
            val[m] = pan[m].amount.resample("1D").sum()
        return pan, pd.DataFrame(val)

    class Dummy:
        def paths(self, x, xs, ys, n, T, top_p):
            z = np.repeat(x[:, None, -1:, :], n, 1)
            drift = (x[:, -1] - x[:, -7])[:, None, None] * np.linspace(0, 1, ys.shape[1] + 1)[None, None, :, None]
            return z + drift + ys[..., :1].mean()

    ns = argparse.Namespace(volume=False, batch=16, samples=2, top=3, cost=0.002, sims=1000, max_fill=0.05)
    pan, val = world(rng)
    T, start = pd.Timestamp("2025-01-10 08:00"), pd.Timestamp("2024-07-01")

    def decide(pan, val):
        reb, rows = plan(pan, Universe(val, 6), iv, start, 0.05)
        return reb, forecast(Dummy(), pan, rows, iv, ns)

    reb, f0 = decide(pan, val)
    T = min(t for t in reb if t >= T)
    pan2 = {m: d.copy() for m, d in pan.items()}
    for d in pan2.values():
        k = d.index >= T
        d.loc[k, kb.COLS] *= rng.uniform(0.2, 5, (k.sum(), 6))
    val2 = pd.DataFrame({m: d.amount.resample("1D").sum() for m, d in pan2.items()})
    _, f1 = decide(pan2, val2)
    x, y = f0[f0.t0 <= T].reset_index(drop=True), f1[f1.t0 <= T].reset_index(drop=True)
    pd.testing.assert_frame_equal(x, y)
    assert not f0[f0.t0 > T].reset_index(drop=True).equals(f1[f1.t0 > T].reset_index(drop=True))
    print(f"look-ahead: {len(x)} decisions up to {T} unchanged after altering all later data")

    # 3) an interrupted run must resume to the same forecasts
    iv8 = replace(iv, horizon=16)  # origins fall on and off midnight
    _, rows = plan(pan, Universe(val, 6), iv8, start, 0.05)
    with tempfile.TemporaryDirectory() as tmp:
        c = Path(tmp) / "f.csv"
        forecast(Dummy(), pan, rows[:100], iv8, ns, c)
        again = forecast(Dummy(), pan, rows, iv8, ns, c)
    full = forecast(Dummy(), pan, rows, iv8, ns)
    assert len(again) == len(rows) and again.anchored.notna().all()
    assert np.allclose(again.anchored, full.anchored) and (again.t0 == full.t0).all()
    print(f"resume: {len(rows)} forecasts identical after an interruption")

    # 4) noise must fail, a planted signal must pass
    grid = pan[BTC].index
    st = grid.searchsorted(pd.DatetimeIndex(reb))
    fut = {m: d.open.values[st + iv.horizon] / d.open.values[st] - 1 for m, d in pan.items()}
    pos = {t: i for i, t in enumerate(reb)}
    f0["fut"] = [fut[m][pos[t]] for t, m in zip(f0.t0, f0.market)]
    for label, skill, want in (("noise", 0.0, False), ("signal", 0.5, True)):
        res = {}
        for q in range(3):
            f = f0.copy()
            f["anchored"] = f["raw"] = skill * f.fut + rng.normal(0, 0.03, len(f))
            res[str(q)] = backtest(f, pan, reb, iv, ns, q)[0]
        got = {k: v["pass"] for k, v in judge(res).items()}
        print(f"{label}: {got}, p={[round(r['p_random'], 3) for r in res.values()]}")
        assert all(g == want for g in got.values())
    print("selftest OK")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    c = argparse.ArgumentParser(add_help=False)
    c.add_argument("--intervals", default="1d,4h,15m")
    c.add_argument("--data", default="upbit_all")
    c.add_argument("--universe", type=int, default=20, help="top N markets by trailing 30-day traded value")
    c.add_argument("--start", default=None, help="UTC; default 2024-07-01 (15m: last 180 days)")
    f = sub.add_parser("fetch", parents=[c])
    f.add_argument("--end", default=None)
    f.add_argument("--pause", type=float, default=0.13)
    f.add_argument("--api", default=kb.API)
    f.add_argument("--refresh", action="store_true")
    r = sub.add_parser("run", parents=[c])
    r.add_argument("--kronos", required=True)
    r.add_argument("--model", default="NeoQuasar/Kronos-small")
    r.add_argument("--tokenizer", default="NeoQuasar/Kronos-Tokenizer-base")
    r.add_argument("--device", default="auto")
    r.add_argument("--out", default="backtest_results")
    r.add_argument("--top", type=int, default=5, help="maximum number of coins held")
    r.add_argument("--samples", type=int, default=10)
    r.add_argument("--batch", type=int, default=8)
    r.add_argument("--sims", type=int, default=2000, help="random portfolios")
    r.add_argument("--max-fill", type=float, default=0.05)
    r.add_argument("--cost", type=float, default=0.002, help="round trip")
    r.add_argument("--volume", action="store_true")
    r.add_argument("--seed", type=int, default=0)
    r.add_argument("--fresh", action="store_true", help="discard saved forecasts")
    sub.add_parser("selftest")
    a = p.parse_args()
    for n in getattr(a, "intervals", "").split(","):
        if n and n not in kb.INTERVALS:
            p.error(f"unknown interval {n}; choose from {','.join(kb.INTERVALS)}")
    {"fetch": cmd_fetch, "run": cmd_run, "selftest": cmd_selftest}[a.cmd](a)


if __name__ == "__main__":
    main()
