#!/usr/bin/env python3
"""Kronos vs. naive / GARCH benchmark on Upbit KRW candles (15m, 4h, 1d).

Python 3.10+, torch >= 2.0. See README_UPBIT.md for usage.

  python kronos_upbit_bench.py selftest --kronos ./Kronos
  python kronos_upbit_bench.py fetch
  python kronos_upbit_bench.py run --kronos ./Kronos
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import warnings
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

API = "https://api.upbit.com"
MARKETS = ("KRW-BTC,KRW-ETH,KRW-XRP,KRW-SOL,KRW-DOGE,"
           "KRW-ADA,KRW-AVAX,KRW-LINK,KRW-DOT,KRW-TRX")
PRETRAIN_END = "2024-07-01"  # the paper's pre-training data runs through June 2024
GARCH_BARS = 1000


@dataclass(frozen=True)
class Interval:
    path: str
    freq: str
    lookback: int  # lookback / horizon follow Table 8 of the Kronos paper
    horizon: int


INTERVALS = {
    "15m": Interval("minutes/15", "15min", 160, 32),
    "4h": Interval("minutes/240", "4h", 90, 18),
    "1d": Interval("days", "1D", 40, 12),
}
COLS = ["open", "high", "low", "close", "volume", "amount"]


# ---------------------------------------------------------------- data
def http_get(session, url, params, tries=6):
    import requests
    for k in range(tries):
        try:
            r = session.get(url, params=params, timeout=15)
        except (requests.ConnectionError, requests.Timeout):
            time.sleep(1.5 * (k + 1))
            continue
        if r.status_code == 429 or r.status_code >= 500:
            time.sleep(1.0 * (k + 1))
            continue
        if r.status_code >= 400:
            raise RuntimeError(f"Upbit HTTP {r.status_code}: {r.text[:200]} ({params})")
        return r.json()
    raise RuntimeError(f"Upbit request failed after {tries} tries: {url} {params}")


def fetch_market(session, api, market, iv, start, end, pause):
    """Page backwards from `end` (exclusive) to `start`; candles come newest first."""
    rows, cursor = [], end
    while cursor > start:
        page = http_get(session, f"{api}/v1/candles/{iv.path}", {
            "market": market, "count": 200, "to": cursor.strftime("%Y-%m-%dT%H:%M:%SZ")})
        if not page:
            break
        rows += page
        oldest = pd.Timestamp(page[-1]["candle_date_time_utc"])
        if oldest >= cursor:
            raise RuntimeError("pagination did not advance; the API may have changed")
        cursor = oldest
        time.sleep(pause)
    if not rows:
        return None
    df = pd.DataFrame(rows).rename(columns={
        "candle_date_time_utc": "ts", "opening_price": "open", "high_price": "high",
        "low_price": "low", "trade_price": "close",
        "candle_acc_trade_volume": "volume", "candle_acc_trade_price": "amount"})
    df["ts"] = pd.to_datetime(df["ts"])
    df = df.drop_duplicates("ts").sort_values("ts")
    # keep closed candles only
    df = df[(df.ts >= start) & (df.ts + pd.Timedelta(iv.freq) <= end)]
    return df[["ts"] + COLS].reset_index(drop=True)


def cmd_fetch(a):
    import requests
    out = Path(a.data)
    out.mkdir(parents=True, exist_ok=True)
    end = pd.Timestamp(a.end) if a.end else pd.Timestamp.now(tz="UTC").tz_localize(None)
    with requests.Session() as s:
        for name in a.intervals.split(","):
            iv = INTERVALS[name]
            bars = max(GARCH_BARS, iv.lookback + iv.horizon) + 200
            start = pd.Timestamp(a.start) - bars * pd.Timedelta(iv.freq)
            for m in a.markets.split(","):
                f = out / f"{m}_{name}.csv"
                if f.exists() and not a.refresh:
                    print(f"skip {f} (exists; use --refresh to re-download)")
                    continue
                df = fetch_market(s, a.api, m, iv, start, end, a.pause)
                if df is None or df.empty:
                    print(f"WARN {m} {name}: no data")
                    continue
                tmp = f.with_suffix(".tmp")
                df.to_csv(tmp, index=False)
                tmp.replace(f)
                print(f"{m} {name}: {len(df)} candles {df.ts.iloc[0]} ~ {df.ts.iloc[-1]}", flush=True)


def load_panel(data, name, markets):
    """Regular time grid. Upbit skips candles without trades: carry the last close, volume 0."""
    iv, panel = INTERVALS[name], {}
    for m in markets:
        f = Path(data) / f"{m}_{name}.csv"
        if not f.exists():
            print(f"WARN missing {f}")
            continue
        d = pd.read_csv(f, parse_dates=["ts"]).set_index("ts")[COLS].astype(float)
        d = d.reindex(pd.date_range(d.index[0], d.index[-1], freq=iv.freq))
        filled = d.close.isna()
        d["close"] = d.close.ffill()
        for c in ("open", "high", "low"):
            d[c] = d[c].fillna(d.close)
        d[["volume", "amount"]] = d[["volume", "amount"]].fillna(0.0)
        d["filled"] = filled
        panel[m] = d
    if not panel:
        raise SystemExit(f"No data for {name}. Run `fetch` first.")
    return panel


def time_features(idx):
    return np.stack([idx.minute, idx.hour, idx.weekday, idx.day, idx.month], 1).astype(np.float32)


# ---------------------------------------------------------------- Kronos with KV cache
class Engine:
    """Samples Kronos paths and returns every path (the library only returns their mean).

    s2_pos: 'aligned' = RoPE positions as in the training forward pass,
            'library' = what the unpatched repo does when decoding one step.
    """

    def __init__(self, model, tokenizer, device, sampler, s2_pos="aligned"):
        self.m, self.tok = model.to(device).eval(), tokenizer.to(device).eval()
        self.device, self.sampler, self.s2_pos = device, sampler, s2_pos

    @staticmethod
    def _rot(x, inv_freq, start):
        import torch
        t = torch.arange(start, start + x.shape[-2], device=x.device, dtype=inv_freq.dtype)
        f = torch.outer(t, inv_freq)
        e = torch.cat((f, f), -1)
        a, b = x.chunk(2, -1)
        return x * e.cos() + torch.cat((-b, a), -1) * e.sin()

    @staticmethod
    def _split(x, att):
        return x.view(x.shape[0], x.shape[1], att.n_heads, att.head_dim).transpose(1, 2)

    def _embed(self, s1, s2, stamp):
        return self.m.embedding([s1, s2]) + self.m.time_emb(stamp)

    def _body(self, x, cache, pos):
        import torch
        import torch.nn.functional as F
        new = []
        for i, layer in enumerate(self.m.transformer):
            att, h = layer.self_attn, layer.norm1(x)
            inv = att.rotary.inv_freq
            q = self._rot(self._split(att.q_proj(h), att), inv, pos)
            k = self._rot(self._split(att.k_proj(h), att), inv, pos)
            v = self._split(att.v_proj(h), att)
            if cache is not None:
                k, v = torch.cat((cache[i][0], k), 2), torch.cat((cache[i][1], v), 2)
            new.append((k, v))
            o = F.scaled_dot_product_attention(q, k, v, is_causal=cache is None)
            x = x + att.out_proj(o.transpose(1, 2).reshape(x.shape))
            x = x + layer.ffn(layer.norm2(x))
        return self.m.norm(x), new

    def _cross_kv(self, h, pos, mode):
        att = self.m.dep_layer.cross_attn
        k = self._split(att.k_proj(h), att)
        if mode == "aligned":
            k = self._rot(k, att.rotary.inv_freq, pos)
        return k, self._split(att.v_proj(h), att)

    def _s2_logits(self, h, s1, k, v, pos, mode, causal=False):
        import torch.nn.functional as F
        att = self.m.dep_layer.cross_attn
        q = self._split(att.q_proj(self.m.embedding.emb_s1(s1)), att)
        if mode == "aligned":
            q = self._rot(q, att.rotary.inv_freq, pos)
        o = F.scaled_dot_product_attention(q, k, v, is_causal=causal)
        o = att.out_proj(o.transpose(1, 2).reshape(h.shape))
        return self.m.head.cond_forward(self.m.dep_layer.norm(h + o))

    def paths(self, x, x_stamp, y_stamp, n, T, top_p, top_k=0):
        """x: normalized (B, L, 6). Returns normalized (B, n, 1 + H, 6);
        index 0 is the model's reconstruction of the last observed candle."""
        import torch
        with torch.inference_mode():
            to = lambda z: torch.as_tensor(z, dtype=torch.float32, device=self.device)
            x, xs, ys = to(x), to(x_stamp), to(y_stamp)
            B, L, H = x.shape[0], x.shape[1], ys.shape[1]
            if L + H > 512:
                raise ValueError("lookback + horizon must be <= 512")
            c1, c2 = self.tok.encode(x, half=True)
            h, cache = self._body(self._embed(c1, c2, xs), None, 0)
            ck, cv = self._cross_kv(h, 0, self.s2_pos)
            rep = lambda z: z.repeat_interleave(n, 0)
            cache = [(rep(k), rep(v)) for k, v in cache]
            ck, cv, last, ys = rep(ck), rep(cv), rep(h[:, -1:]), rep(ys)
            g1, g2 = [], []
            for i in range(H):
                pos = L + i - 1
                s1 = self.sampler(self.m.head(last)[:, -1], temperature=T, top_k=top_k, top_p=top_p)
                l2 = self._s2_logits(last, s1, ck, cv, pos, self.s2_pos)[:, -1]
                s2 = self.sampler(l2, temperature=T, top_k=top_k, top_p=top_p)
                g1.append(s1)
                g2.append(s2)
                if i + 1 == H:
                    break
                last, cache = self._body(self._embed(s1, s2, ys[:, i:i + 1]), cache, L + i)
                k, v = self._cross_kv(last, L + i, self.s2_pos)
                ck, cv = torch.cat((ck, k), 2), torch.cat((cv, v), 2)
            z = self.tok.decode([torch.cat([rep(c1)] + g1, 1), torch.cat([rep(c2)] + g2, 1)], half=True)
            return z[:, L - 1:].reshape(B, n, H + 1, -1).float().cpu().numpy()

    def s2_nll(self, x, stamp):
        """Teacher-forced NLL of the fine token under both position conventions."""
        import torch
        import torch.nn.functional as F
        with torch.inference_mode():
            to = lambda z: torch.as_tensor(z, dtype=torch.float32, device=self.device)
            c1, c2 = self.tok.encode(to(x), half=True)
            h, _ = self._body(self._embed(c1[:, :-1], c2[:, :-1], to(stamp)[:, :-1]), None, 0)
            out = {}
            for mode in ("aligned", "library"):
                k, v = self._cross_kv(h, 0, mode)
                lg = self._s2_logits(h, c1[:, 1:], k, v, 0, mode, causal=True)
                out[mode] = F.cross_entropy(lg.transpose(1, 2), c2[:, 1:], reduction="none").mean(1).cpu().numpy()
            return out


def import_kronos(path):
    p = Path(path).resolve()
    if not (p / "model" / "kronos.py").exists():
        raise SystemExit(f"{p} is not a Kronos checkout (model/kronos.py not found)")
    sys.path.insert(0, str(p))
    from model import kronos
    return kronos


def pick_device(name):
    import torch
    if name != "auto":
        return name
    if torch.cuda.is_available():
        return "cuda:0"
    return "mps" if torch.backends.mps.is_available() else "cpu"


# ---------------------------------------------------------------- forecasts
def make_windows(panel, iv, start, max_origins, max_fill):
    """Origins are shared by all markets and at least one horizon apart (no overlapping targets)."""
    end = max(d.index[-1] for d in panel.values())
    grid = pd.date_range(pd.Timestamp(start), end, freq=iv.freq)
    last = len(grid) - iv.horizon
    if last < 1:
        raise SystemExit("Not enough data after the test start date.")
    n = min(max_origins, (last - 1) // iv.horizon + 1)
    picks = np.unique(np.linspace(0, last - 1, n).astype(int)) if n > 1 else np.array([0])
    rows = []
    for g in picks:
        t0 = grid[g]  # first target candle
        for m, d in panel.items():
            if t0 not in d.index:
                continue
            i = d.index.get_loc(t0)
            if i < iv.lookback or i + iv.horizon > len(d):
                continue
            if d.filled.values[i - iv.lookback:i + iv.horizon].mean() > max_fill:
                continue
            rows.append((t0, m, i))
    return rows


def normalize(raw, clip=5.0):
    mu, sd = raw.mean(0), raw.std(0) + 1e-5
    return np.clip((raw - mu) / sd, -clip, clip).astype(np.float32), mu, sd


def features(d, lo, hi, use_volume):
    raw = d[COLS].values[lo:hi].astype(np.float64).copy()
    if not use_volume:
        raw[:, 4:] = 0.0
    return raw


def garch_forecast(ret, horizon):
    """Variance forecast summed over the horizon; falls back to EWMA if the fit fails."""
    from arch import arch_model
    r = ret[-GARCH_BARS:]
    sd = r.std()
    if not np.isfinite(sd) or sd == 0:
        return np.nan, True
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            fit = arch_model(r / sd, mean="Zero", vol="GARCH", p=1, q=1, rescale=False).fit(disp="off")
            v = fit.forecast(horizon=horizon, reindex=False).variance.values[-1].sum() * sd ** 2
        if fit.convergence_flag == 0 and np.isfinite(v) and v > 0:
            return v, False
    except Exception as e:  # a failed fit must not stop the whole run
        print(f"WARN GARCH fit failed: {type(e).__name__}: {e}")
    return ewma_var(r) * horizon, True


def ewma_var(r, lam=0.94):
    w = lam ** np.arange(len(r))[::-1]
    return float((w * r ** 2).sum() / w.sum())


def choose_s2(engine, panel, iv, use_volume, n=64, cut=PRETRAIN_END):
    """Pick the RoPE convention on pre-test candles only."""
    X, S = [], []
    cut = pd.Timestamp(cut)
    for d in panel.values():
        hi = d.index.searchsorted(cut)
        for i in np.linspace(iv.lookback, hi, max(2, n // len(panel) + 1)).astype(int):
            if i < iv.lookback or i > hi:
                continue
            x, _, _ = normalize(features(d, i - iv.lookback, i, use_volume))
            X.append(x)
            S.append(time_features(d.index[i - iv.lookback:i]))
    if not X:
        print("WARN no pre-test candles for the s2 check; using 'aligned'")
        return "aligned", {}
    res = [engine.s2_nll(np.stack(X[k:k + 16]), np.stack(S[k:k + 16])) for k in range(0, len(X), 16)]
    a, b = (np.concatenate([r[m] for r in res]) for m in ("aligned", "library"))
    info = {"nll_aligned": float(a.mean()), "nll_library": float(b.mean()), "windows": len(a),
            "p_two_sided": float(stats.ttest_rel(a, b).pvalue)}
    return ("aligned" if a.mean() <= b.mean() else "library"), info


def forecast_interval(engine, panel, iv, a):
    rows = make_windows(panel, iv, a.start, a.max_origins, a.max_fill)
    if not rows:
        raise SystemExit("No usable windows; check the downloaded date range.")
    L, H, recs, t_start = iv.lookback, iv.horizon, [], time.time()
    for b in range(0, len(rows), a.batch):
        chunk, X, XS, YS, norm = rows[b:b + a.batch], [], [], [], []
        for t0, m, i in chunk:
            d = panel[m]
            x, mu, sd = normalize(features(d, i - L, i, a.volume))
            X.append(x)
            XS.append(time_features(d.index[i - L:i]))
            YS.append(time_features(d.index[i:i + H]))
            norm.append((mu[3], sd[3]))
        X, XS, YS = map(np.stack, (X, XS, YS))
        price = engine.paths(X, XS, YS, a.samples, T=0.6, top_p=0.9)[..., 3]
        vol = engine.paths(X, XS, YS, a.samples, T=0.9, top_p=0.9)[..., 3]
        for j, (t0, m, i) in enumerate(chunk):
            d, (mu, sd) = panel[m], norm[j]
            c = d.close.values
            last, act = c[i - 1], np.log(c[i:i + H] / c[i - 1])
            floor = last * 1e-3  # a sampled path can break down to <= 0
            pp = np.maximum(price[j] * sd + mu, floor)
            vp = np.maximum(vol[j] * sd + mu, floor)
            mean = pp[:, 1:].mean(0)
            raw, anc = np.log(mean / last), np.log(mean / pp[:, 0].mean())
            rv_paths = (np.diff(np.log(vp), axis=1) ** 2).sum(1)
            hist = np.diff(np.log(c[max(0, i - GARCH_BARS - 1):i]))
            g, fallback = garch_forecast(hist, H)
            lc = np.log(c[i - L:i])
            step = np.diff(np.concatenate(([0.0], act)))
            recs.append({
                "t0": t0, "market": m, "y": act[-1], "raw": raw[-1], "anchored": anc[-1],
                "path_mae_raw": np.abs(raw - act).mean(), "path_mae_anchored": np.abs(anc - act).mean(),
                "path_mae_naive": np.abs(act).mean(),
                "reversion": -(lc[-1] - lc.mean()),
                "trade_ret": np.log(c[i + H - 1] / d.open.values[i]),
                "rv2": (step ** 2).sum(), "rv2_kronos": rv_paths.mean(),
                "rv2_garch": g, "rv2_ewma": ewma_var(hist) * H,
                "rv2_hist": (hist[-L:] ** 2).mean() * H, "garch_fallback": fallback})
        done, el = b + len(chunk), time.time() - t_start
        print(f"\r  {done}/{len(rows)} forecasts, {el:.0f}s, ETA {el / done * (len(rows) - done):.0f}s ",
              end="", flush=True)
    print()
    return pd.DataFrame(recs)


# ---------------------------------------------------------------- evaluation
def dm_test(loss_model, loss_base, t0):
    """Diebold-Mariano with Newey-West errors, markets averaged per origin.
    One-sided p-value for 'model has the lower loss'."""
    d = (pd.Series(np.asarray(loss_model) - np.asarray(loss_base))
         .groupby(np.asarray(t0)).mean().sort_index().values)
    n = len(d)
    if n < 8:
        return np.nan, n
    e = d - d.mean()
    lag = int(n ** (1 / 3))
    s = (e @ e) / n + 2 * sum((1 - k / (lag + 1)) * (e[k:] @ e[:-k]) / n for k in range(1, lag + 1))
    if s <= 0:
        return np.nan, n
    return float(stats.t.cdf(d.mean() / np.sqrt(s / n), n - 1)), n


def cs_rankic(df, sig):
    ics = []
    for _, g in df.groupby("t0"):
        if len(g) >= 5 and g[sig].nunique() > 1 and g.y.nunique() > 1:
            ics.append(stats.spearmanr(g[sig], g.y).statistic)
    ics = np.array(ics)
    if len(ics) < 8 or ics.std() == 0:
        return None, None
    return float(ics.mean()), float(ics.mean() / (ics.std(ddof=1) / np.sqrt(len(ics))))


def trade_test(df, sig, cost, rng, n_perm=2000):
    """Long for one horizon when the forecast beats the round-trip cost. The permutation
    moves whole origins, so the co-movement between markets is kept."""
    S = df.pivot(index="t0", columns="market", values=sig).values
    R = df.pivot(index="t0", columns="market", values="trade_ret").values
    ok = np.isfinite(S) & np.isfinite(R)
    R0, on = np.where(ok, R, 0.0), ok & (np.where(ok, S, -np.inf) > np.log1p(cost))
    k = int(on.sum())
    base = float(R[ok].mean() * 1e4)
    out = {"trades": k, "always_long_gross_bp": base, "gross_bp": None, "net_bp": None, "p_perm": None}
    if k == 0:
        return out
    gross = R0[on].mean()
    out["gross_bp"], out["net_bp"] = float(gross * 1e4), float((gross - cost) * 1e4)
    if k < ok.sum():
        hits = tot = 0
        for _ in range(n_perm):
            sel = on[rng.permutation(len(on))] & ok
            if sel.any():
                tot += 1
                hits += R0[sel].mean() >= gross
        out["p_perm"] = float((hits + 1) / (tot + 1))
    return out


def evaluate(df, cost, seed=0):
    rng, r = np.random.default_rng(seed), {"n": len(df), "origins": int(df.t0.nunique()), "price": {}, "vol": {}}
    r["period"] = [str(df.t0.min()), str(df.t0.max())]
    naive = df.y.abs()
    for v in ("anchored", "raw"):
        err = (df[v] - df.y).abs()
        p, _ = dm_test(err, naive, df.t0)
        ic, t = cs_rankic(df, v)
        nz = df.y != 0
        r["price"][v] = {
            "mae_ratio": float(err.mean() / naive.mean()), "p_better_than_naive": p,
            "path_mae_ratio": float(df[f"path_mae_{v}"].mean() / df.path_mae_naive.mean()),
            "hit_rate": float((np.sign(df[v][nz]) == np.sign(df.y[nz])).mean()),
            "up_rate": float((df.y[nz] > 0).mean()),
            "cs_rankic": ic, "cs_rankic_t": t, **trade_test(df, v, cost, rng)}
    ic, t = cs_rankic(df, "reversion")
    r["price"]["reversion_baseline"] = {"cs_rankic": ic, "cs_rankic_t": t}
    q = df[(df.rv2 > 0) & (df.rv2_kronos > 0) & df.rv2_garch.notna()]
    r["vol_n"], r["garch_fallback_rate"] = len(q), float(df.garch_fallback.mean())
    ql, ab = {}, {}
    for v in ("kronos", "garch", "ewma", "hist"):
        f = q[f"rv2_{v}"].clip(lower=1e-12)
        ql[v] = q.rv2 / f - np.log(q.rv2 / f) - 1
        ab[v] = (np.sqrt(f) - np.sqrt(q.rv2)).abs()
        r["vol"][v] = {"qlike": float(ql[v].mean()), "mae": float(ab[v].mean()),
                       "bias": float(np.sqrt(f).mean() / np.sqrt(q.rv2).mean())}
    r["vol"]["kronos"]["p_better_than_garch"] = dm_test(ql["kronos"], ql["garch"], q.t0)[0]
    r["vol"]["kronos"]["p_better_than_garch_mae"] = dm_test(ab["kronos"], ab["garch"], q.t0)[0]
    return r


def holm(ps):
    """Holm-adjusted p-values; NaN counts as 1."""
    ps = [1.0 if p is None or not np.isfinite(p) else p for p in ps]
    order, adj, run = np.argsort(ps), [0.0] * len(ps), 0.0
    for r, i in enumerate(order):
        run = max(run, min(1.0, ps[i] * (len(ps) - r)))
        adj[i] = run
    return adj


def verdicts(res):
    """Pass rules are fixed in advance; only the 'anchored' forecast decides."""
    names = list(res)
    pa = holm([res[n]["price"]["anchored"]["p_better_than_naive"] for n in names])
    ta = holm([res[n]["price"]["anchored"]["p_perm"] for n in names])
    va = holm([res[n]["vol"]["kronos"]["p_better_than_garch"] for n in names])
    out = {}
    for i, n in enumerate(names):
        p = res[n]["price"]["anchored"]
        out[n] = {
            "price": bool(p["mae_ratio"] < 1 and pa[i] < 0.05), "price_p_holm": pa[i],
            "trade": bool((p["net_bp"] or -1) > 0 and ta[i] < 0.05), "trade_p_holm": ta[i],
            "vol": bool(res[n]["vol"]["kronos"]["qlike"] < res[n]["vol"]["garch"]["qlike"] and va[i] < 0.05),
            "vol_p_holm": va[i]}
    return out


def write_report(res, ver, meta, path):
    f = lambda x, d=3: "-" if x is None or not np.isfinite(x) else f"{x:.{d}f}"
    ok = lambda b: "**통과**" if b else "불통과"
    L = ["# Kronos × 업비트 벤치마크 결과", "",
         f"- 모델: `{meta['model']}`, 샘플 {meta['samples']}개, 왕복 비용 {meta['cost'] * 100:.2f}%, 거래량 입력 {'사용' if meta['volume'] else '미사용'}",
         f"- 테스트 시작: {meta['start']} (사전학습 데이터는 2024년 6월까지)", "",
         "## 판정", "",
         "| 봉 | 가격 예측 (naive 대비) | 매매 신호 (비용 차감) | 변동성 (GARCH 대비) |", "|---|---|---|---|"]
    for n, v in ver.items():
        L.append(f"| {n} | {ok(v['price'])} (p={f(v['price_p_holm'])}) | {ok(v['trade'])} (p={f(v['trade_p_holm'])}) "
                 f"| {ok(v['vol'])} (p={f(v['vol_p_holm'])}) |")
    L += ["", "p값은 봉 3종에 대해 Holm 보정한 단측 값입니다. 판정에는 `anchored`만 씁니다.", "",
          "## 가격", "",
          "| 봉 | 방식 | 예측 수 | MAE 비율 (1 미만이면 naive보다 나음) | 방향 적중 | 실제 상승 비율 | 횡단면 RankIC (t) | 거래 수 | 거래당 순수익 bp | 항상 매수 bp (비용 전) |",
          "|---|---|---|---|---|---|---|---|---|---|"]
    for n, r in res.items():
        for v in ("anchored", "raw"):
            p = r["price"][v]
            L.append(f"| {n} | {v} | {r['n']} | {f(p['mae_ratio'])} | {f(p['hit_rate'])} | {f(p['up_rate'])} "
                     f"| {f(p['cs_rankic'])} ({f(p['cs_rankic_t'], 1)}) | {p['trades']} | {f(p['net_bp'], 1)} | {f(p['always_long_gross_bp'], 1)} |")
        b = r["price"]["reversion_baseline"]
        L.append(f"| {n} | 평균회귀 규칙 | {r['n']} | - | - | - | {f(b['cs_rankic'])} ({f(b['cs_rankic_t'], 1)}) | - | - | - |")
    L += ["", "- `raw`: 라이브러리 출력 그대로. `anchored`: 토크나이저가 복원한 마지막 봉을 기준으로 수익률 계산.", "",
          "## 변동성", "", "| 봉 | 모델 | QLIKE (낮을수록 좋음) | MAE | 예측/실제 비율 |", "|---|---|---|---|---|"]
    for n, r in res.items():
        for v, label in (("kronos", "Kronos"), ("garch", "GARCH(1,1)"), ("ewma", "EWMA"), ("hist", "과거 평균")):
            q = r["vol"][v]
            L.append(f"| {n} | {label} | {f(q['qlike'])} | {f(q['mae'], 5)} | {f(q['bias'], 2)} |")
    L += ["", "## s2 위치 인코딩 확인", "", "| 봉 | aligned NLL | library NLL | p | 사용한 방식 |", "|---|---|---|---|---|"]
    for n, r in res.items():
        s = r.get("s2", {})
        L.append(f"| {n} | {f(s.get('nll_aligned'), 4)} | {f(s.get('nll_library'), 4)} | {f(s.get('p_two_sided'), 4)} | {r.get('s2_pos', '-')} |")
    L += ["", "`aligned`가 낮으면 저장소의 추론 코드가 학습 때와 어긋난다는 뜻입니다."]
    Path(path).write_text("\n".join(L) + "\n", encoding="utf-8")


def cmd_run(a):
    import torch
    if pd.Timestamp(a.start) < pd.Timestamp(PRETRAIN_END):
        print(f"WARN --start is before {PRETRAIN_END}: results may be contaminated by pre-training data")
    K = import_kronos(a.kronos)
    dev = pick_device(a.device)
    print(f"device: {dev}, loading {a.model}")
    tok, model = K.KronosTokenizer.from_pretrained(a.tokenizer), K.Kronos.from_pretrained(a.model)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    res = {}
    for name in a.intervals.split(","):
        iv, panel = INTERVALS[name], load_panel(a.data, name, a.markets.split(","))
        print(f"[{name}] {len(panel)} markets, lookback {iv.lookback}, horizon {iv.horizon}, "
              f"filled candles {np.mean([d.filled.mean() for d in panel.values()]):.2%}")
        torch.manual_seed(a.seed)
        eng = Engine(model, tok, dev, K.sample_from_logits)
        mode, info = choose_s2(eng, panel, iv, a.volume)
        eng.s2_pos = a.s2_pos if a.s2_pos != "auto" else mode
        print(f"  s2 positions: {eng.s2_pos} {info}")
        df = forecast_interval(eng, panel, iv, a)
        df.to_csv(out / f"forecasts_{name}.csv", index=False)
        res[name] = {**evaluate(df, a.cost, a.seed), "s2": info, "s2_pos": eng.s2_pos}
    ver = verdicts(res)
    meta = {k: getattr(a, k) for k in ("model", "samples", "cost", "start", "volume", "seed", "max_origins")}
    (out / "summary.json").write_text(json.dumps({"meta": meta, "results": res, "verdicts": ver}, indent=2, ensure_ascii=False), encoding="utf-8")
    write_report(res, ver, meta, out / "report.md")
    print((out / "report.md").read_text(encoding="utf-8"))


# ---------------------------------------------------------------- self test
def cmd_selftest(a):
    """No download needed: random weights + synthetic series."""
    import torch
    K = import_kronos(a.kronos)
    torch.manual_seed(0)
    drop = dict(ffn_dropout_p=0.0, attn_dropout_p=0.0, resid_dropout_p=0.0)
    model = K.Kronos(s1_bits=6, s2_bits=6, n_layers=3, d_model=64, n_heads=4, ff_dim=96,
                     token_dropout_p=0.0, learn_te=True, **drop).eval()
    tok = K.KronosTokenizer(d_in=6, d_model=32, n_heads=4, ff_dim=48, n_enc_layers=3, n_dec_layers=3, s1_bits=6,
                            s2_bits=6, beta=0.05, gamma0=1.0, gamma=1.1, zeta=0.05, group_size=4, **drop).eval()
    # 1) the cached engine must reproduce the repo's own decoding loop
    rot = model.dep_layer.cross_attn.rotary
    k = torch.randn(1, 4, 9, 16)
    patched = not torch.equal(rot(torch.randn(1, 4, 1, 16), k)[1], k)
    idx = pd.date_range("2025-01-01", periods=52, freq="15min")
    st = time_features(idx)
    x = np.random.default_rng(0).normal(size=(3, 40, 6)).astype(np.float32)
    xs, ys = np.stack([st[:40]] * 3), np.stack([st[40:]] * 3)
    sampler, logs = K.sample_from_logits, []

    def spy(logits, **kw):
        logs[-1].append(logits.detach().clone())
        return sampler(logits, **kw)

    def run(fn):
        logs.append([])
        return fn(), torch.stack(logs[-1])

    greedy = dict(T=1.0, top_k=1, top_p=1.0)
    K.sample_from_logits = spy
    ref, lref = run(lambda: K.auto_regressive_inference(
        tok, model, *map(torch.tensor, (x, xs, ys)), 512, 12, sample_count=1, **greedy))
    K.sample_from_logits = sampler
    same, other = ("aligned", "library") if patched else ("library", "aligned")
    got, lgot = run(lambda: Engine(model, tok, "cpu", spy, same).paths(x, xs, ys, 1, **greedy)[:, 0])
    _, loth = run(lambda: Engine(model, tok, "cpu", spy, other).paths(x, xs, ys, 1, **greedy))
    err, dif = (lref - lgot).abs().max().item(), (lref - loth).abs().max().item()
    print(f"repo patched: {patched}; logits vs repo loop: max diff {err:.1e} ({same}), {dif:.1e} ({other})")
    assert err < 1e-4 and np.abs(got - ref[:, 39:]).max() < 1e-4, "KV-cache engine does not match the repo"
    assert dif > 10 * err, "the comparison cannot tell the two RoPE conventions apart"

    # 2) the statistics must reject noise and accept a planted signal
    rng = np.random.default_rng(1)

    def fake(skill, vol_skill):
        rows = []
        for t in pd.date_range("2025-01-01", periods=250, freq="D"):
            mkt = rng.normal(0, 0.02)
            for m in range(10):
                s2 = 0.03 ** 2 * np.exp(rng.normal(0, 0.8))
                y, rv = mkt + rng.normal(0, 0.03), s2 * rng.chisquare(18) / 18
                sig = skill * y + rng.normal(0, 0.01)
                kr = s2 * np.exp(rng.normal(0, 0.1)) if vol_skill else 0.03 ** 2 * np.exp(rng.normal(0, 0.8))
                rows.append(dict(t0=t, market=f"M{m}", y=y, raw=sig, anchored=sig, path_mae_raw=abs(sig - y),
                                 path_mae_anchored=abs(sig - y), path_mae_naive=abs(y), reversion=rng.normal(),
                                 trade_ret=y, rv2=rv, rv2_kronos=kr, rv2_garch=0.03 ** 2 * 1.38,
                                 rv2_ewma=0.03 ** 2, rv2_hist=0.03 ** 2, garch_fallback=False))
        return pd.DataFrame(rows)

    noise = verdicts({n: evaluate(fake(0, False), 0.002) for n in ("a", "b", "c")})
    skill = verdicts({n: evaluate(fake(0.3, True), 0.002) for n in ("a", "b", "c")})
    keys = ("price", "trade", "vol")
    print("noise :", {n: [v[k] for k in keys] for n, v in noise.items()})
    print("signal:", {n: [v[k] for k in keys] for n, v in skill.items()})
    assert not any(v[k] for v in noise.values() for k in keys), "noise passed the tests"
    assert all(v[k] for v in skill.values() for k in keys), "planted signal was missed"
    print("selftest OK")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    c = argparse.ArgumentParser(add_help=False)
    c.add_argument("--markets", default=MARKETS)
    c.add_argument("--intervals", default="15m,4h,1d")
    c.add_argument("--data", default="upbit_data")
    c.add_argument("--start", default=PRETRAIN_END, help="test start, UTC")
    f = sub.add_parser("fetch", parents=[c])
    f.add_argument("--end", default=None, help="UTC; default now")
    f.add_argument("--pause", type=float, default=0.13, help="seconds between calls (limit: 10/s)")
    f.add_argument("--api", default=API)
    f.add_argument("--refresh", action="store_true")
    r = sub.add_parser("run", parents=[c])
    r.add_argument("--kronos", required=True, help="path to the Kronos checkout")
    r.add_argument("--model", default="NeoQuasar/Kronos-small")
    r.add_argument("--tokenizer", default="NeoQuasar/Kronos-Tokenizer-base")
    r.add_argument("--device", default="auto")
    r.add_argument("--out", default="results")
    r.add_argument("--samples", type=int, default=10)
    r.add_argument("--batch", type=int, default=8)
    r.add_argument("--max-origins", type=int, default=250)
    r.add_argument("--max-fill", type=float, default=0.05, help="skip windows with more filled candles")
    r.add_argument("--cost", type=float, default=0.002, help="round trip: fee 0.05%% x2 + slippage 0.05%% x2")
    r.add_argument("--volume", action="store_true", help="feed volume/amount (the paper's crypto tests did not)")
    r.add_argument("--s2-pos", choices=("auto", "aligned", "library"), default="auto")
    r.add_argument("--seed", type=int, default=0)
    s = sub.add_parser("selftest")
    s.add_argument("--kronos", required=True)
    a = p.parse_args()
    for name in getattr(a, "intervals", "").split(","):
        if name and name not in INTERVALS:
            p.error(f"unknown interval {name}; choose from {','.join(INTERVALS)}")
    {"fetch": cmd_fetch, "run": cmd_run, "selftest": cmd_selftest}[a.cmd](a)


if __name__ == "__main__":
    main()
