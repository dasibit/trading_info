#!/usr/bin/env python3
"""
김종봉 '선행 돌파' 전략 백테스트 (유튜브 '지표 바이블' 영상 규칙 기반)

환경: Python 3.10+, pandas >= 2.0, numpy, requests
데이터: 바이낸스 현물 USDT 일봉 (UTC 00:00 마감 = 한국시간 오전 9시 마감)

사용법
  # 1) 바이낸스 공개 API에서 받아서 바로 실행 (네트워크 필요)
  python kjb_backtest.py --download --data-dir data --out out

  # 2) 이미 받아둔 CSV로 실행 (data/BTCUSDT.csv, data/ETHUSDT.csv ...)
  python kjb_backtest.py --data-dir data --out out

  CSV 형식: date,open,high,low,close,volume,quote_volume (date = YYYY-MM-DD)

규칙 (영상 기준, 같은 날 일봉 마감 기준)
  진입: (1) 알트 종가 > 직전 60일 최고가(오늘 제외)  그리고  BTC 종가 < BTC 직전 60일 최고가
        (2) 거래대금 > 직전 20일 평균 x 4  그리고  양봉 몸통 > 캔들 전체 길이 x 0.5
        (3) 종가 <= 직전 60일 최저가 x 2
        -> 신호일 종가에 매수
  손절: 신호 양봉의 시가 이탈 (전량)
  1차 익절: 종가 + (종가 - 시가) 도달 시 절반
  2차 익절: 알트/BTC 비율 종가 < 비율 30일 이동평균 이면 그날 종가에 나머지
  자금: 손절 시 계좌의 2% 손실이 되도록 수량 결정 (현물이므로 현금 한도 내)
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from dataclasses import asdict, dataclass, replace
from pathlib import Path

import numpy as np
import pandas as pd

BINANCE_KLINES = "https://data-api.binance.vision/api/v3/klines"

# 2023-09 이전에 상장돼 3년 구간 전체(+60일 준비 기간)를 커버하는 주요 USDT 페어.
# 주의: '지금까지 살아남은 대형 코인'이라 생존 편향이 있음.
DEFAULT_ALTS = [
    "ETHUSDT", "BNBUSDT", "XRPUSDT", "ADAUSDT", "SOLUSDT", "DOGEUSDT", "TRXUSDT",
    "DOTUSDT", "LINKUSDT", "LTCUSDT", "BCHUSDT", "AVAXUSDT", "XLMUSDT", "ATOMUSDT",
    "ETCUSDT", "FILUSDT", "NEARUSDT", "VETUSDT", "FETUSDT", "HBARUSDT", "ALGOUSDT",
    "AAVEUSDT", "UNIUSDT", "ICPUSDT", "INJUSDT",
]


@dataclass(frozen=True)
class Params:
    lookback: int = 60           # 직전 고점/저점 기간 (돈치안 60, 오프셋 1)
    vol_window: int = 20         # 거래대금 평균 기간
    vol_mult: float = 4.0        # 거래대금 배수
    vol_include_today: bool = False  # True면 오늘 포함 20일 평균 (트레이딩뷰 거래량 MA 방식)
    body_ratio: float = 0.5      # 몸통 / 캔들 길이
    max_from_low: float = 2.0    # 종가 <= 60일 최저가 x 2
    use_btc_filter: bool = True  # False면 BTC 조건 무시 (비교용)
    rs_ma: int = 30              # 알트/BTC 비율 이동평균
    tp1_frac: float = 0.5        # 1차 익절 비율
    full_tp_at_tp1: bool = False # True면 1R에서 전량 익절 (영상의 비교 규칙)
    rs_exit_before_tp1: bool = False  # True면 1차 익절 전에도 상대강도 약화 시 청산
    risk_pct: float = 0.02       # 1회 허용 손실 (계좌 대비)
    fee: float = 0.001           # 바이낸스 현물 기본 수수료 0.1% (편도)
    slippage: float = 0.0005     # 체결 미끄러짐 0.05% (편도)
    min_order_frac: float = 0.01 # 계좌의 1% 미만으로만 살 수 있으면 진입 생략


# ----------------------------------------------------------------------------- data
def download_klines(symbol: str, start: pd.Timestamp, end: pd.Timestamp) -> pd.DataFrame:
    import requests

    start_ms = int(start.timestamp() * 1000)
    end_ms = int(end.timestamp() * 1000)
    rows: list[list] = []
    t = start_ms
    with requests.Session() as s:
        while t < end_ms:
            for attempt in range(4):
                try:
                    r = s.get(BINANCE_KLINES, params={
                        "symbol": symbol, "interval": "1d",
                        "startTime": t, "endTime": end_ms, "limit": 1000,
                    }, timeout=20)
                    r.raise_for_status()
                    batch = r.json()
                    break
                except Exception as e:  # 네트워크 오류 재시도
                    if attempt == 3:
                        raise RuntimeError(f"{symbol} 다운로드 실패: {e}") from e
                    time.sleep(1.5 * (attempt + 1))
            if not batch:
                break
            rows.extend(batch)
            t = batch[-1][0] + 86_400_000
            if len(batch) < 1000:
                break
    if not rows:
        raise RuntimeError(f"{symbol}: 데이터 없음 (상장 전이거나 심볼 오류)")
    cols = ["open_time", "open", "high", "low", "close", "volume", "close_time",
            "quote_volume", "trades", "tb_base", "tb_quote", "ignore"]
    df = pd.DataFrame(rows, columns=cols)
    now_ms = int(pd.Timestamp.now(tz="UTC").timestamp() * 1000)
    df = df[df["close_time"] < now_ms]  # 아직 마감 안 된 오늘 캔들 제외
    df["date"] = pd.to_datetime(df["open_time"], unit="ms").dt.normalize()
    df = df.drop_duplicates("date").set_index("date")
    return df[["open", "high", "low", "close", "volume", "quote_volume"]].astype(float)


BITHUMB_DAYS = "https://api.bithumb.com/v1/candles/days"


def download_bithumb(market: str, start: pd.Timestamp, end: pd.Timestamp) -> pd.DataFrame:
    """빗썸 공개 API(v1) 일봉. market 예: 'KRW-BTC'. 한 번에 최대 200개라 'to'로 과거로 넘겨가며 받음.
    거래대금 = candle_acc_trade_price (KRW)."""
    import requests

    rows: list[dict] = []
    to = (end + pd.Timedelta(days=1)).strftime("%Y-%m-%d %H:%M:%S")
    with requests.Session() as s:
        while True:
            for attempt in range(4):
                try:
                    r = s.get(BITHUMB_DAYS, params={"market": market, "count": 200, "to": to},
                              headers={"accept": "application/json"}, timeout=20)
                    r.raise_for_status()
                    batch = r.json()
                    break
                except Exception as e:
                    if attempt == 3:
                        raise RuntimeError(f"{market} 다운로드 실패: {e}") from e
                    time.sleep(1.5 * (attempt + 1))
            if not isinstance(batch, list) or not batch:
                break
            rows.extend(batch)
            oldest = min(b["candle_date_time_utc"] for b in batch)
            if pd.Timestamp(oldest) <= start or len(batch) < 200:
                break
            to = pd.Timestamp(oldest).strftime("%Y-%m-%d %H:%M:%S")
            time.sleep(0.15)  # 요청 속도 제한 여유
    if not rows:
        raise RuntimeError(f"{market}: 데이터 없음 (빗썸 미상장이거나 심볼 오류)")
    df = pd.DataFrame(rows)
    # 빗썸 일봉 날짜는 KST 기준. 마감 시각은 API 문서로 확인 필요 (아래 출력으로 확인 가능)
    df["date"] = pd.to_datetime(df["candle_date_time_kst"]).dt.normalize()
    df = df.rename(columns={"opening_price": "open", "high_price": "high", "low_price": "low",
                            "trade_price": "close", "candle_acc_trade_volume": "volume",
                            "candle_acc_trade_price": "quote_volume"})
    df = df.drop_duplicates("date").set_index("date").sort_index()
    today_kst = pd.Timestamp.now(tz="Asia/Seoul").tz_localize(None).normalize()
    df = df[df.index < today_kst]  # 진행 중인 오늘 캔들 제외
    return df[["open", "high", "low", "close", "volume", "quote_volume"]].astype(float)


def load_data(data_dir: Path, symbols: list[str]) -> dict[str, pd.DataFrame]:
    out = {}
    for sym in symbols:
        f = data_dir / f"{sym}.csv"
        if not f.exists():
            print(f"[경고] {f} 없음 - 건너뜀", file=sys.stderr)
            continue
        df = pd.read_csv(f, parse_dates=["date"]).set_index("date").sort_index()
        need = {"open", "high", "low", "close", "quote_volume"}
        if not need <= set(df.columns):
            raise ValueError(f"{f}: 필요한 열 {need - set(df.columns)} 없음")
        out[sym] = df.astype(float)
    return out


# ----------------------------------------------------------------------- indicators
def indicators(df: pd.DataFrame, p: Params) -> pd.DataFrame:
    d = df.copy()
    d["prior_high"] = d["high"].rolling(p.lookback).max().shift(1)
    d["prior_low"] = d["low"].rolling(p.lookback).min().shift(1)
    qv_ma = d["quote_volume"].rolling(p.vol_window).mean()
    d["qv_avg"] = qv_ma if p.vol_include_today else qv_ma.shift(1)
    d["qv_mult"] = d["quote_volume"] / d["qv_avg"]
    rng = d["high"] - d["low"]
    d["body_ok"] = (d["close"] > d["open"]) & ((d["close"] - d["open"]) > p.body_ratio * rng)
    return d


def build_panel(raw: dict[str, pd.DataFrame], btc_sym: str, p: Params) -> tuple[pd.DataFrame, dict]:
    btc = indicators(raw[btc_sym], p)
    idx = btc.index
    alts = {}
    for sym, df in raw.items():
        if sym == btc_sym:
            continue
        a = indicators(df, p).reindex(idx)
        a["ratio"] = a["close"] / btc["close"]
        a["ratio_ma"] = a["ratio"].rolling(p.rs_ma).mean()
        alt_break = a["close"] > a["prior_high"]
        btc_below = btc["close"] < btc["prior_high"]
        vol_ok = a["qv_mult"] > p.vol_mult
        early = a["close"] <= p.max_from_low * a["prior_low"]
        base = alt_break & vol_ok & a["body_ok"].fillna(False).astype(bool) & early
        a["signal"] = (base & btc_below) if p.use_btc_filter else base
        a["signal"] = a["signal"].fillna(False).astype(bool)
        # 영상의 '주황 점': 다른 조건은 맞지만 BTC도 같이 고점 돌파한 날
        a["wait_btc"] = (base & ~btc_below).fillna(False).astype(bool)
        alts[sym] = a
    return btc, alts


# --------------------------------------------------------------------- trade logic
def trade_path(a: pd.DataFrame, i: int, p: Params) -> dict:
    """신호일 i 종가 진입 후 청산 경로. 자본과 무관하게 '1단위 수량' 기준으로 계산."""
    o, h, l, c = (a[k].to_numpy() for k in ("open", "high", "low", "close"))
    ratio, ratio_ma = a["ratio"].to_numpy(), a["ratio_ma"].to_numpy()
    n = len(a)

    entry = c[i] * (1 + p.slippage)
    stop = o[i]
    tp1 = c[i] + (c[i] - o[i])  # 종가에서 손절폭(시가~종가)만큼 위
    cost = entry * (1 + p.fee)
    risk_unit = cost - stop * (1 - p.slippage) * (1 - p.fee)  # 손절 시 1단위당 손실(수수료 포함)

    rem, tp1_done, events = 1.0, False, []
    for j in range(i + 1, n):
        if np.isnan(c[j]):
            continue
        # 같은 날 손절선과 익절선을 모두 건드리면 손절이 먼저라고 가정 (보수적)
        if l[j] <= stop:
            px = min(o[j], stop) * (1 - p.slippage)  # 갭하락이면 시가 체결
            events.append((j, rem, px, "stop_after_tp1" if tp1_done else "stop"))
            rem = 0.0
            break
        if not tp1_done and h[j] >= tp1:
            px = max(o[j], tp1) * (1 - p.slippage)  # 갭상승이면 시가 체결
            frac = rem if p.full_tp_at_tp1 else p.tp1_frac
            events.append((j, frac, px, "tp1"))
            rem -= frac
            tp1_done = True
            if rem <= 1e-12:
                break
        if (tp1_done or p.rs_exit_before_tp1) and ratio[j] < ratio_ma[j]:
            events.append((j, rem, c[j] * (1 - p.slippage), "rs_exit"))
            rem = 0.0
            break
    if rem > 1e-12:  # 데이터 끝까지 보유 중 -> 마지막 종가로 평가
        last = int(np.where(~np.isnan(c))[0][-1])
        events.append((last, rem, c[last], "open_end"))

    proceeds = sum(f * px * (1 - p.fee) for _, f, px, _ in events)
    pnl_unit = proceeds - cost
    return {
        "i": i, "entry": entry, "stop": stop, "tp1": tp1,
        "stop_pct": (entry - stop) / entry, "cost_unit": cost, "risk_unit": risk_unit,
        "events": events, "exit_i": events[-1][0], "R": pnl_unit / risk_unit,
        "tp1_hit": any(e[3] == "tp1" for e in events), "reason": events[-1][3],
    }


def candidate_trades(btc: pd.DataFrame, alts: dict, p: Params,
                     start: pd.Timestamp, end: pd.Timestamp) -> list[dict]:
    """종목별로 겹치지 않게(보유 중 신호는 무시) 모든 후보 거래 생성."""
    idx = btc.index
    trades = []
    for sym, a in alts.items():
        sig_i = np.where(a["signal"].to_numpy() & (idx >= start) & (idx <= end))[0]
        busy_until = -1
        for i in sig_i:
            if i <= busy_until:
                continue
            t = trade_path(a, int(i), p)
            t.update(symbol=sym, signal_date=idx[i], exit_date=idx[t["exit_i"]],
                     qv_mult=float(a["qv_mult"].iloc[i]),
                     btc_gap=float(btc["close"].iloc[i] / btc["prior_high"].iloc[i] - 1),
                     hold_days=int(t["exit_i"] - i))
            trades.append(t)
            busy_until = t["exit_i"]
    trades.sort(key=lambda t: (t["i"], -t["qv_mult"]))
    return trades


# ------------------------------------------------------------------------ portfolio
def run_portfolio(btc: pd.DataFrame, alts: dict, trades: list[dict], p: Params,
                  start: pd.Timestamp, end: pd.Timestamp, capital: float) -> tuple[pd.DataFrame, list[dict]]:
    idx = btc.index
    closes = {s: a["close"].to_numpy() for s, a in alts.items()}
    by_entry: dict[int, list[dict]] = {}
    for t in trades:
        by_entry.setdefault(t["i"], []).append(t)

    cash = capital
    open_pos: list[dict] = []
    executed: list[dict] = []
    curve = []
    days = np.where((idx >= start) & (idx <= end))[0]
    for d in days:
        # 1) 오늘 발생한 청산 처리
        for pos in open_pos:
            for (j, frac, px, why) in pos["t"]["events"]:
                if j == d:
                    q = pos["qty0"] * frac
                    cash += q * px * (1 - p.fee)
                    pos["qty"] -= q
        open_pos = [x for x in open_pos if x["qty"] > 1e-12]

        def mtm() -> float:
            v = cash
            for x in open_pos:
                px = closes[x["t"]["symbol"]][d]
                v += x["qty"] * (px if not np.isnan(px) else x["t"]["entry"])
            return v

        # 2) 오늘 종가 신호 진입 (같은 날 여러 개면 거래대금 배수 큰 순)
        for t in by_entry.get(d, []):
            eq = mtm()
            qty = eq * p.risk_pct / t["risk_unit"]
            capped = False
            if qty * t["cost_unit"] > cash:
                qty = cash / t["cost_unit"]
                capped = True
            if qty * t["cost_unit"] < eq * p.min_order_frac:
                executed.append({**_row(t), "taken": False, "qty": 0.0, "pnl": 0.0, "capped": capped})
                continue
            cash -= qty * t["cost_unit"]
            pos = {"t": t, "qty0": qty, "qty": qty}
            open_pos.append(pos)
            pnl = qty * t["risk_unit"] * t["R"]
            executed.append({**_row(t), "taken": True, "qty": qty,
                             "notional": qty * t["entry"], "risk_amt": qty * t["risk_unit"],
                             "pnl": pnl, "capped": capped, "equity_at_entry": eq})
        curve.append((idx[d], mtm(), cash, len(open_pos)))

    eq_df = pd.DataFrame(curve, columns=["date", "equity", "cash", "n_open"]).set_index("date")
    return eq_df, executed


def _row(t: dict) -> dict:
    return {
        "symbol": t["symbol"], "signal_date": t["signal_date"].date(), "exit_date": t["exit_date"].date(),
        "entry": t["entry"], "stop": t["stop"], "tp1": t["tp1"], "stop_pct": t["stop_pct"],
        "qv_mult": t["qv_mult"], "btc_gap": t["btc_gap"], "tp1_hit": t["tp1_hit"],
        "exit_reason": t["reason"], "hold_days": t["hold_days"], "R": t["R"],
    }


# -------------------------------------------------------------------------- metrics
def r_stats(trades: list[dict]) -> dict:
    closed = [t for t in trades if t["reason"] != "open_end"]
    R = np.array([t["R"] for t in closed])
    if len(R) == 0:
        return {"n": 0}
    wins, losses = R[R > 0], R[R <= 0]
    return {
        "n": int(len(R)),
        "still_open": len(trades) - len(closed),
        "win_rate": float((R > 0).mean()),
        "avg_R": float(R.mean()),
        "total_R": float(R.sum()),
        "profit_factor": float(wins.sum() / -losses.sum()) if losses.sum() < 0 else float("inf"),
        "avg_win_R": float(wins.mean()) if len(wins) else 0.0,
        "avg_loss_R": float(losses.mean()) if len(losses) else 0.0,
        "best_R": float(R.max()), "worst_R": float(R.min()),
        "tp1_hit_rate": float(np.mean([t["tp1_hit"] for t in closed])),
        "median_hold_days": float(np.median([t["hold_days"] for t in closed])),
        "exit_reasons": pd.Series([t["reason"] for t in closed]).value_counts().to_dict(),
    }


def curve_stats(eq: pd.Series) -> dict:
    eq = eq.dropna()
    years = (eq.index[-1] - eq.index[0]).days / 365.25
    total = eq.iloc[-1] / eq.iloc[0] - 1
    dd = eq / eq.cummax() - 1
    return {
        "total_return": float(total),
        "cagr": float((1 + total) ** (1 / years) - 1) if years > 0 else float("nan"),
        "max_drawdown": float(dd.min()),
    }


def dip_buy_study(btc: pd.DataFrame, alts: dict, p: Params, start, end,
                  dip: float = 0.40, horizon: int = 60) -> dict:
    """영상 주장 검증: 60일 고점 대비 40% 넘게 빠진 날 산 경우 vs 아무 날이나 산 경우."""
    idx = btc.index
    res = {"dip": [], "any": []}
    btc_c = btc["close"].to_numpy()
    for a in alts.values():
        c, lo = a["close"].to_numpy(), a["low"].to_numpy()
        hi60 = a["high"].rolling(p.lookback).max().to_numpy()
        for i in np.where((idx >= start) & (idx <= end))[0]:
            if i + horizon >= len(idx) or np.isnan(c[i]) or np.isnan(hi60[i]):
                continue
            fut_lo = np.nanmin(lo[i + 1:i + 1 + horizon])
            fell20 = fut_lo < c[i] * 0.8
            alt_ret = c[i + horizon] / c[i] - 1
            btc_ret = btc_c[i + horizon] / btc_c[i] - 1
            row = (fell20, alt_ret < btc_ret, alt_ret)
            res["any"].append(row)
            if c[i] <= hi60[i] * (1 - dip):
                res["dip"].append(row)
    out = {}
    for k, rows in res.items():
        if rows:
            arr = np.array(rows, dtype=float)
            out[k] = {"n_days": len(rows), "fell_20pct_more": float(arr[:, 0].mean()),
                      "lagged_btc_60d": float(arr[:, 1].mean()),
                      "median_60d_return": float(np.median(arr[:, 2]))}
    return out


# ----------------------------------------------------------------------------- main
def run_all(raw: dict, btc_sym: str, start, end, capital: float, out: Path | None) -> dict:
    variants = {
        "base": Params(),
        "full_tp_at_1R": Params(full_tp_at_tp1=True),
        "no_btc_filter": Params(use_btc_filter=False),
        "no_fees": Params(fee=0.0, slippage=0.0),
        "vol_ma_incl_today": Params(vol_include_today=True),
    }
    report = {"period": [str(start.date()), str(end.date())],
              "universe": sorted(s for s in raw if s != btc_sym), "variants": {}}
    for name, p in variants.items():
        btc, alts = build_panel(raw, btc_sym, p)
        trades = candidate_trades(btc, alts, p, start, end)
        eq, executed = run_portfolio(btc, alts, trades, p, start, end, capital)
        taken = [e for e in executed if e["taken"]]
        n_wait = int(sum(a["wait_btc"][(a.index >= start) & (a.index <= end)].sum() for a in alts.values()))
        v = {
            "params": asdict(p),
            "R_stats_all_signals": r_stats(trades),
            "portfolio": {**curve_stats(eq["equity"]), "final_equity": float(eq["equity"].iloc[-1]),
                          "trades_taken": len(taken),
                          "trades_skipped_no_cash": sum(1 for e in executed if not e["taken"]),
                          "trades_size_capped_by_cash": sum(1 for e in taken if e["capped"]),
                          "avg_positions_open": float(eq["n_open"].mean()),
                          "avg_cash_ratio": float((eq["cash"] / eq["equity"]).mean())},
            "btc_also_broke_days": n_wait,
        }
        if name == "base":
            btc_eq = btc["close"][(btc.index >= start) & (btc.index <= end)]
            v["benchmark_btc_hold"] = curve_stats(btc_eq)
            alt_rets = []
            for a in alts.values():
                s = a["close"][(a.index >= start) & (a.index <= end)].dropna()
                if len(s):
                    alt_rets.append(s / s.iloc[0])
            ew = pd.concat(alt_rets, axis=1).mean(axis=1)
            v["benchmark_alt_equal_weight_hold"] = curve_stats(ew)
            df_tr = pd.DataFrame([_row(t) for t in trades])
            if len(df_tr):
                df_tr["year"] = pd.to_datetime(df_tr["signal_date"]).dt.year
                closed = df_tr[df_tr["exit_reason"] != "open_end"]
                v["by_year"] = closed.groupby("year")["R"].agg(["count", "sum", "mean"]).round(3).to_dict("index")
                v["by_symbol"] = closed.groupby("symbol")["R"].agg(["count", "sum"]).round(3).to_dict("index")
            v["dip_buy_study"] = dip_buy_study(btc, alts, p, start, end)
            if out:
                out.mkdir(parents=True, exist_ok=True)
                pd.DataFrame(executed).to_csv(out / "trades_portfolio.csv", index=False)
                df_tr.to_csv(out / "trades_all_signals.csv", index=False)
                eq.to_csv(out / "equity_curve.csv")
        report["variants"][name] = v
    if out:
        (out / "summary.json").write_text(json.dumps(report, ensure_ascii=False, indent=2, default=str))
    return report


def main() -> None:
    ap = argparse.ArgumentParser(description="김종봉 선행 돌파 백테스트")
    ap.add_argument("--data-dir", type=Path, default=Path("data"))
    ap.add_argument("--out", type=Path, default=Path("out"))
    ap.add_argument("--download", action="store_true", help="공개 API에서 일봉 다운로드")
    ap.add_argument("--source", choices=["binance", "bithumb"], default="binance",
                    help="binance: USDT 마켓(UTC 0시 마감) / bithumb: KRW 마켓")
    ap.add_argument("--years", type=float, default=3.0)
    ap.add_argument("--end", default=None, help="종료일 YYYY-MM-DD (기본: 어제)")
    ap.add_argument("--capital", type=float, default=10_000_000)
    ap.add_argument("--symbols", nargs="*", default=DEFAULT_ALTS)
    args = ap.parse_args()

    end = pd.Timestamp(args.end) if args.end else pd.Timestamp.now(tz="UTC").tz_localize(None).normalize() - pd.Timedelta(days=1)
    start = end - pd.Timedelta(days=int(round(365.25 * args.years)))
    warmup = start - pd.Timedelta(days=120)  # 60일 고점 + 30일 비율 MA 준비 기간
    if args.source == "bithumb":  # ETHUSDT -> KRW-ETH 로 변환
        to_mkt = lambda s: s if s.startswith("KRW-") else "KRW-" + s.removesuffix("USDT")
        btc_sym = "KRW-BTC"
        symbols = [btc_sym] + [m for m in dict.fromkeys(to_mkt(s) for s in args.symbols) if m != btc_sym]
    else:
        btc_sym = "BTCUSDT"
        symbols = [btc_sym] + [s for s in args.symbols if s != btc_sym]

    if args.download:
        args.data_dir.mkdir(parents=True, exist_ok=True)
        for s in symbols:
            try:
                if args.source == "bithumb":
                    df = download_bithumb(s, warmup, end)
                else:
                    df = download_klines(s, warmup, end + pd.Timedelta(days=1))
                if df.index[0] > warmup:
                    print(f"[경고] {s}: {df.index[0].date()}부터만 있음 (준비 기간 부족 구간은 신호 없음)", file=sys.stderr)
                df.reset_index().to_csv(args.data_dir / f"{s}.csv", index=False, date_format="%Y-%m-%d")
                print(f"{s}: {len(df)}봉 {df.index[0].date()} ~ {df.index[-1].date()}")
            except Exception as e:
                print(f"[경고] {e}", file=sys.stderr)

    raw = load_data(args.data_dir, symbols)
    if btc_sym not in raw:
        sys.exit(f"{btc_sym} 데이터가 필요합니다.")
    report = run_all(raw, btc_sym, start, end, args.capital, args.out)
    b = report["variants"]["base"]
    print(json.dumps({"period": report["period"], "R": b["R_stats_all_signals"],
                      "portfolio": b["portfolio"], "btc_hold": b["benchmark_btc_hold"]},
                     ensure_ascii=False, indent=2, default=str))


if __name__ == "__main__":
    main()
