"""최종 시험(결과를 보기 전에 작성, 2026-12-25)

발견용 표본 A: 149종목, 2023-12-18 이후. 여기서 '두 지수 모두 20일선 위' 조건을 찾았다.
시험용 표본 B: 겹치지 않는 새 150종목, 2019-12 이후.

주 가설 : 60일 고가 돌파 + 거래량 2배 + 거래대금 50억 + 코스피·코스닥 모두 20일선 위
          -> 비용 0.23% 차감 후 1회 평균 > 0
부 가설 : 위 조건의 성적이 '하나라도 아래'보다 좋다
판정    : B의 2023-12-15 이전(보지 않은 기간)에서 날짜 단위 t > 1.65 이면 통과
"""
import numpy as np
import pandas as pd

from breakout_overnight import COST, ETFS, Rule, mdd, portfolio, prepare, signals, summary
from index_analysis import cluster_ols, index_features

pd.set_option("display.width", 220)
CUT = pd.Timestamp("2023-12-16")
COLS = ["ret", "ma20", "ma60", "hi20", "on"]


def build(price_csv):
    p = prepare(pd.read_csv(price_csv, dtype={"code": str}))
    p = p[~p["code"].isin(ETFS)].copy()
    mk = pd.read_csv("market_all.csv", dtype={"code": str}).set_index("code")["market"]
    p["market"] = p["code"].map(mk)
    F = index_features("index_long.csv")
    for c in COLS:
        a, b = p["date"].map(F["KOSPI"][c]), p["date"].map(F["KOSDAQ"][c])
        p["K_" + c], p["Q_" + c] = a, b
        p["X_" + c] = a.where(p["market"] == "KOSPI", b)
    return p, F


def both(d):
    return (d["K_ma20"] > 0) & (d["Q_ma20"] > 0)


CONDS = {
    "필터 없음": lambda d: d["date"].notna(),
    "둘 다 20일선 위": both,
    "하나라도 아래": lambda d: ~both(d),
    "소속지수 20일선 위": lambda d: d["X_ma20"] > 0,
    "소속지수 20일선 아래": lambda d: d["X_ma20"] <= 0,
    "소속지수 20일 신고가": lambda d: d["X_hi20"] == True,  # noqa: E712
    "코스피 종목": lambda d: d["market"] == "KOSPI",
    "코스닥 종목": lambda d: d["market"] == "KOSDAQ",
}


def pooled_net(s):
    """매매 1회당 순수익 평균과 날짜 군집 t"""
    y = (s["gross"] - COST).to_numpy() * 100
    b, t, _ = cluster_ols(y, np.zeros((len(y), 0)), s["date"])
    return b[0], t[0]


def table(s, title):
    print("\n##", title, f"({s['date'].min().date()} ~ {s['date'].max().date()})")
    rows = []
    for k, f in CONDS.items():
        x = s[f(s)]
        if len(x) < 5:
            continue
        q = summary(x)
        m, t = pooled_net(x)
        rows.append({"조건": k, "n": q["n"], "일수": q["days"], "비용전%": q["gross%"], "비용후%": q["net%"], "승률%": q["win%"], "t(매매군집)": round(t, 2), "t(일평균)": q["t(day)"], "최악%": q["worst%"]})
    print(pd.DataFrame(rows).to_string(index=False))
    b, t, _ = cluster_ols(s["gross"].to_numpy() * 100, both(s).astype(float).to_numpy()[:, None], s["date"])
    print(f"국면 차이(둘 다 위 - 하나라도 아래): {b[1]:+.3f}%p, t={t[1]:.2f}")


if __name__ == "__main__":
    pB, F = build("prices_b.csv")
    pA, _ = build("prices.csv")
    SB, SA = signals(pB, Rule()), signals(pA, Rule())
    print("표본 B", pB.code.nunique(), "종목", pB.date.min().date(), "~", pB.date.max().date(), "NXT감지", round(pB.nxt.mean(), 4), "기준가조정", int(pB.bad.sum()))
    print("겹치는 종목", len(set(pA.code) & set(pB.code)))
    old, new = SB[SB.date < CUT], SB[SB.date >= CUT]
    table(SA, "발견용 A")
    table(old, "시험 1: 새 종목 + 보지 않은 기간")
    table(new, "시험 2: 새 종목 + 같은 기간")
    print("\n연도별(B, 둘 다 20일선 위 / 하나라도 아래) 비용후%")
    z = SB.assign(net=(SB.gross - COST) * 100, reg=np.where(both(SB), "둘다위", "아래"))
    print(z.pivot_table(index=z.date.dt.year, columns="reg", values="net", aggfunc=["count", "mean"]).round(2).to_string())
    allS = pd.concat([SA.assign(src="A"), SB.assign(src="B")])
    table(allS, "A+B 전체")
    allS.to_pickle("allS.pkl")
    pd.concat([pA, pB]).to_pickle("allp.pkl")
    cal = pd.DatetimeIndex(sorted(pB.date.unique()))
    for lab, s in {"B 필터 없음": SB, "B 둘 다 위": SB[both(SB)], "B 하나라도 아래": SB[~both(SB)]}.items():
        c = cal[cal >= SB.date.min()]
        eq = portfolio(s, c)
        eo = eq[eq.index < CUT]
        en = eq[eq.index >= CUT] / eo.iloc[-1]
        print(lab, f"전체 {eq.iloc[-1]-1:+.1%} MDD {mdd(eq):.1%} | 2023년까지 {eo.iloc[-1]-1:+.1%} | 이후 {en.iloc[-1]-1:+.1%}")
