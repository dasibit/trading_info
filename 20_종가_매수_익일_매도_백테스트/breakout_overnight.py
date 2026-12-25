"""지수 상황 + 종목 상황을 함께 보는 전고점 돌파 백테스트 (종가 매수, 다음 거래일 9시 시가 매도)

검증 결과(499종목, 2020-03 ~ 2026-12)
  유지: 코스피·코스닥 모두 20일선 위, 60일 고가 돌파, 거래량 5배 이상, 금요일·연휴 전날 매수
  탈락: 강한 양봉(시가 대비 5% 이상 + 고저폭 상위 30% 마감) - 새 종목 시험에서 효과가 사라짐

Python 3.10+, pandas, numpy
시세 CSV 열: date,code,name,open,high,low,close,chg,volume[,sample]  (.csv.gz 가능)
지수 CSV 열: index,date,close  (index 는 KOSPI / KOSDAQ)
  chg 는 전일 KRX 종가 대비 등락률(%). KRX 기준과 KRX+NXT 통합 기준 시세를 모두 받으며,
  통합 기준이면 NXT 08:00 첫 체결가가 시가로 들어오므로 자동 감지해 제외한다.
  sample 열이 있으면 A·B(규칙을 고른 종목)와 C(처음 보는 종목)의 성적을 나눠 보여준다.
사용법: python breakout_overnight.py prices.csv.gz index.csv
"""
from __future__ import annotations

import sys
from dataclasses import dataclass

import numpy as np
import pandas as pd

NXT_START = pd.Timestamp("2025-03-04")      # 넥스트레이드 개장
KRX_AFTER_START = pd.Timestamp("2026-09-14")  # KRX 애프터마켓 개장
SPLIT = pd.Timestamp("2025-07-01")          # 첫 검증에서 쓴 앞/뒤 기간 경계
COST = 0.0020 + 0.00015 * 2                 # 매도세 0.20% + 수수료 0.015% x 2
ETFS = {"A069500", "A229200"}


@dataclass(frozen=True)
class Rule:
    lookback: int = 60        # 전고점 기간(거래일)
    vol_mult: float = 2.0     # 직전 20일 평균 거래량 대비 배수
    min_value: float = 50e8   # 당일 거래대금 하한(원)
    max_day: float = 0.29     # 상한가 부근은 종가에 살 수 없으므로 제외
    min_day: float = -1.0
    near_high: float = 0.0    # 종가/당일고가 하한
    krx_open_only: bool = False  # True면 9시 KRX 시가로 확인되는 매도만 사용(NXT 8시 가격 제외)


VOL_BURST = 5.0     # 유지된 종목 조건: 직전 20일 평균 거래량 대비 배수
STRONG_BODY = 0.05  # 탈락한 조건(재현용): 종가/시가 - 1
STRONG_CLV = 0.7    # 탈락한 조건(재현용): 당일 고저폭에서 종가 위치(0=저가, 1=고가)


def prepare(df: pd.DataFrame) -> pd.DataFrame:
    need = {"date", "code", "name", "open", "high", "low", "close", "chg", "volume"}
    if missing := need - set(df.columns):
        raise ValueError(f"CSV에 없는 열: {sorted(missing)}")
    df = df.copy()
    df["date"] = pd.to_datetime(df["date"])
    out = [_prepare_one(g) for _, g in df.sort_values("date").groupby("code", sort=False)]
    return pd.concat(out, ignore_index=True)


def _prepare_one(g: pd.DataFrame) -> pd.DataFrame:
    g = g[g["volume"] > 0].drop_duplicates("date").reset_index(drop=True)
    # 다음날 등락률의 기준가 = 오늘의 KRX 15:30 종가. 통합 종가(20:00)와 구분해서 복원한다.
    g["kc"] = g["close"].shift(-1) / (1 + g["chg"].shift(-1) / 100)
    g["bad"] = (g["kc"] / g["close"] - 1).abs() > 0.12  # 권리락 등 기준가 조정일
    # 등락률이 소수 둘째 자리까지라 생기는 반올림 오차 제거(차이가 미미하면 표시 종가가 곧 KRX 종가)
    g["kc"] = g["close"].where((g["kc"] / g["close"] - 1).abs() <= 0.0006, g["kc"])
    diff = ((g["kc"] / g["close"] - 1).abs() > 0.0006).astype(float)

    # NXT 거래 종목 여부: 주변 31일 중 종가 불일치 비율로 판정
    usable = (g["date"] >= NXT_START) & (g["date"] < KRX_AFTER_START)
    ratio = diff.where(usable).rolling(31, center=True, min_periods=8).mean()
    ratio = ratio.where(g["date"] >= NXT_START).ffill()
    g["nxt"] = (ratio > 0.25) & (g["date"] >= NXT_START)

    prev = g["kc"].shift(1)
    g["day"] = g["kc"] / prev - 1
    # 프리마켓 이상 체결로 찍힌 고가 제거
    phantom = g["nxt"] & (g["high"] == g["open"]) & (g["open"] / prev > 1.12)
    g["hi"] = g["high"].where(~phantom, g[["close", "kc"]].max(axis=1))
    lo = g["low"].where(~g["nxt"], g[["low", "close", "kc"]].min(axis=1))
    rng = g["hi"] - lo
    g["clv"] = ((g["kc"] - lo) / rng).where(rng > 0, 1.0)
    g["body"] = g["kc"] / g["open"] - 1
    g["vr"] = g["volume"] / g["volume"].shift(1).rolling(20).mean()
    g["value"] = g["kc"] * g["volume"]
    g["ma20"] = g["kc"].rolling(20).mean()
    for n in (20, 60, 120, 250):
        g[f"ph{n}"] = g["hi"].shift(1).rolling(n).max()
    g["exit_date"] = g["date"].shift(-1)
    g["exit_open"] = g["open"].shift(-1)
    g["exit_nxt"] = g["nxt"].shift(-1, fill_value=False)
    g["gross"] = g["exit_open"] / g["kc"] - 1
    g["next_intraday"] = g["kc"].shift(-1) / g["exit_open"] - 1
    g["gross"] = g["gross"].where(~g["bad"] & (g["exit_open"] > 0))
    return g


def signals(p: pd.DataFrame, r: Rule) -> pd.DataFrame:
    m = (
        (p["kc"] > p[f"ph{r.lookback}"])
        & (p["vr"] >= r.vol_mult)
        & (p["value"] >= r.min_value)
        & (p["day"] < r.max_day)
        & (p["day"] >= r.min_day)
        & (p["kc"] / p["hi"] >= r.near_high)
        & p["gross"].notna()
    )
    s = p[m].copy()
    if r.krx_open_only:
        s = s[~s["exit_nxt"]]
    # 프리마켓 상·하한가 허수 체결은 실제로 팔 수 있는 가격이 아니다
    return s[~(s["exit_nxt"] & (s["gross"].abs() >= 0.15))]


def summary(s: pd.DataFrame, cost: float = COST) -> dict:
    if len(s) < 2:
        return {"n": len(s)}
    net = s["gross"] - cost
    daily = net.groupby(s["date"]).mean()  # 같은 날 신호는 서로 닮아 있어 날짜 단위로 검정
    sd = daily.std(ddof=1)
    return {
        "n": len(s),
        "days": len(daily),
        "gross%": round(s["gross"].mean() * 100, 3),
        "net%": round(net.mean() * 100, 3),
        "median_net%": round(net.median() * 100, 3),
        "win%": round((net > 0).mean() * 100, 1),
        "t(day)": round(daily.mean() / sd * np.sqrt(len(daily)), 2) if sd > 0 else np.nan,
        "worst%": round(net.min() * 100, 2),
        "best%": round(net.max() * 100, 2),
    }


def portfolio(s: pd.DataFrame, cal: pd.DatetimeIndex, slots: int = 5, cost: float = COST) -> pd.Series:
    """자금을 slots 등분, 하루 최대 slots 종목(거래량 배수 큰 순). 신호 없는 칸은 현금."""
    top = s.sort_values(["date", "vr"], ascending=[True, False]).groupby("date").head(slots)
    r = (top["gross"] - cost).groupby(top["date"]).sum() / slots
    return (1 + r.reindex(cal, fill_value=0.0)).cumprod()


def mdd(eq: pd.Series) -> float:
    return float((eq / eq.cummax().clip(lower=1.0) - 1).min())


def both_above_ma(index_csv: str, n: int = 20) -> pd.Series:
    """코스피와 코스닥이 모두 n일 이동평균 위인 날 = True (매수일 종가 기준)"""
    ix = pd.read_csv(index_csv, parse_dates=["date"]).pivot(index="date", columns="index", values="close").sort_index()
    if missing := {"KOSPI", "KOSDAQ"} - set(ix.columns):
        raise ValueError(f"지수 CSV에 없는 지수: {sorted(missing)}")
    return (ix[["KOSPI", "KOSDAQ"]] > ix[["KOSPI", "KOSDAQ"]].rolling(n).mean()).all(axis=1)


def is_eve(dates: pd.Series, index_csv: str) -> pd.Series:
    """금요일·연휴 전날 여부. 종목이 아니라 시장 달력으로 판정한다(거래정지로 인한 착시 방지)."""
    cal = pd.DatetimeIndex(sorted(pd.read_csv(index_csv, parse_dates=["date"])["date"].unique()))
    gap = pd.Series((cal[1:] - cal[:-1]).days, index=cal[:-1])
    return dates.map(gap).ge(3)


def report(label: str, s: pd.DataFrame, cal: pd.DatetimeIndex) -> None:
    if len(s) < 2:
        print(f"\n[{label}] 신호 부족({len(s)}건)")
        return
    q = summary(s)
    net = (s["gross"] - COST) * 100
    print(f"\n[{label}] 매매 {q['n']}회, 승률 {q['win%']}%, 1회 평균 {net.mean():+.2f}% (비용 {COST:.2%} 차감), 최악 {net.min():.1f}%")
    if "sample" in s.columns:
        new = s["sample"] == "C"
        print(f"  규칙을 고른 종목 {net[~new].mean():+.2f}% ({(~new).sum()}회) / 처음 보는 종목 {net[new].mean():+.2f}% ({new.sum()}회)")
    print("  연도별 1회 평균%:", net.groupby(s["date"].dt.year).mean().round(2).to_dict())
    for extra in (0.0, 0.002):
        eq = portfolio(s, cal, cost=COST + extra)
        print(f"  5칸 분할, 추가비용 {extra:.1%}: 누적 {eq.iloc[-1] - 1:+.0%}, 최대 낙폭 {mdd(eq):.0%}")


def main(price_csv: str, index_csv: str) -> None:
    p = prepare(pd.read_csv(price_csv, dtype={"code": str}))
    p = p[~p["code"].isin(ETFS)]
    s = signals(p, Rule(krx_open_only=True))
    if s.empty:
        sys.exit("조건에 맞는 신호가 없습니다.")
    cal = pd.DatetimeIndex(sorted(p["date"].unique()))
    cal = cal[cal >= s["date"].min()]
    s["index_ok"] = s["date"].map(both_above_ma(index_csv)).fillna(False).astype(bool)
    s["burst"] = s["vr"] >= VOL_BURST
    s["eve"] = is_eve(s["date"], index_csv)
    s["strong"] = (s["body"] >= STRONG_BODY) & (s["clv"] >= STRONG_CLV)
    print(f"종목 {p['code'].nunique()}개, {s['date'].min().date()} ~ {s['date'].max().date()}, 60일 고가 돌파 + 거래량 2배 신호 {len(s)}건")
    ok = s["index_ok"] & s["burst"]
    report("지수 O + 거래량 5배", s[ok], cal)
    report("  그중 금요일·연휴 전날 매수", s[ok & s["eve"]], cal)
    report("  그중 나머지 평일 매수", s[ok & ~s["eve"]], cal)
    report("지수 X + 거래량 5배", s[~s["index_ok"] & s["burst"]], cal)
    report("탈락: 지수 O + 거래량 5배 + 강한 양봉", s[ok & s["strong"]], cal)
    cols = ["date", "code", "name", "index_ok", "burst", "eve", "strong", "day", "vr", "value", "kc", "exit_date", "exit_open", "gross"]
    cols += ["sample"] if "sample" in s.columns else []
    s[cols].assign(net=s["gross"] - COST).sort_values("date").round(
        {"day": 4, "vr": 1, "value": 0, "kc": 0, "gross": 4, "net": 4}
    ).to_csv("trades.csv", index=False, encoding="utf-8-sig")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
