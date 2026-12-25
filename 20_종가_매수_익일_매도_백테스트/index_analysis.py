"""돌파 전략을 코스피·코스닥 움직임과 함께 분석.

미리 정한 가설(결과를 보기 전에 고정):
 H1 소속 시장 지수가 20일선 위일 때 더 낫다
 H2 매수일 지수가 오른 날 더 낫다
 H3 코스피·코스닥이 둘 다 20일선 위일 때 더 낫다
 H4 지수도 20일 신고가(종가)일 때 더 낫다
 H5 지수가 내린 날에도 돌파한 종목(상대 강도)이 더 낫다
 H6 지수 변동성이 낮을 때 더 낫다
"""
import sys

import numpy as np
import pandas as pd

from breakout_overnight import COST, ETFS, SPLIT, Rule, mdd, portfolio, prepare, signals, summary

pd.set_option("display.width", 220)
PRICES = sys.argv[1] if len(sys.argv) > 1 else "prices.csv"


def index_features(path="index.csv"):
    ix = pd.read_csv(path, parse_dates=["date"])
    out = {}
    for n, d in ix.groupby("index"):
        d = d.sort_values("date").set_index("date")
        f = pd.DataFrame(index=d.index)
        c = d["close"]
        f["ret"] = c.pct_change()
        f["ma20"] = c / c.rolling(20).mean() - 1
        f["ma60"] = c / c.rolling(60).mean() - 1
        f["r5"] = c.pct_change(5)
        f["hi20"] = c >= c.rolling(20).max()
        f["vol20"] = f["ret"].rolling(20).std() * np.sqrt(252)
        f["on"] = d["open"].shift(-1) / c - 1      # 밤사이 지수 변동(매수 시점에는 모름)
        f["id"] = c.shift(-1) / d["open"].shift(-1) - 1
        f["close"] = c
        out[n] = f
    return out


def load():
    p = prepare(pd.read_csv(PRICES, dtype={"code": str}))
    etf = {c: p[p["code"] == c].set_index("date") for c in ETFS}
    p = p[~p["code"].isin(ETFS)].copy()
    mk = pd.read_csv("market.csv", dtype={"code": str}).set_index("code")["market"]
    p["market"] = p["code"].map(mk)
    F = index_features()
    for col in ["ret", "ma20", "ma60", "r5", "hi20", "vol20", "on", "id"]:
        a = p["date"].map(F["KOSPI"][col])
        b = p["date"].map(F["KOSDAQ"][col])
        p["K_" + col], p["Q_" + col] = a, b
        p["X_" + col] = a.where(p["market"] == "KOSPI", b)  # 소속 시장
    return p, F, etf


def two(s, label):
    r = []
    for per, x in (("앞", s[s["date"] < SPLIT]), ("뒤", s[s["date"] >= SPLIT]), ("전체", s)):
        q = summary(x)
        r.append({"조건": label, "기간": per, "n": q["n"], "일수": q.get("days"), "비용전%": q.get("gross%"), "비용후%": q.get("net%"), "승률%": q.get("win%"), "t": q.get("t(day)")})
    return r


def show(title, rows):
    print("\n##", title)
    print(pd.DataFrame(rows).to_string(index=False))


def cluster_ols(y, X, g):
    """날짜 군집 표준오차 OLS"""
    X = np.column_stack([np.ones(len(y)), X])
    XtX = np.linalg.inv(X.T @ X)
    b = XtX @ X.T @ y
    e = y - X @ b
    df = pd.DataFrame(X * e[:, None]).groupby(np.asarray(g)).sum().to_numpy()
    n, k, G = len(y), X.shape[1], len(df)
    V = XtX @ (df.T @ df) @ XtX * G / (G - 1) * (n - 1) / (n - k)
    r2 = 1 - (e @ e) / ((y - y.mean()) @ (y - y.mean()))
    return b, b / np.sqrt(np.diag(V)), r2


if __name__ == "__main__":
    p, F, etf = load()
    S = signals(p, Rule())
    print("신호", len(S), S["market"].value_counts().to_dict(), S["date"].min().date(), S["date"].max().date())

    show("소속 시장별", two(S[S.market == "KOSPI"], "코스피 종목") + two(S[S.market == "KOSDAQ"], "코스닥 종목"))
    show("H1 소속 지수 20일선", two(S[S.X_ma20 > 0], "위") + two(S[S.X_ma20 <= 0], "아래"))
    show("H1b 소속 지수 60일선", two(S[S.X_ma60 > 0], "위") + two(S[S.X_ma60 <= 0], "아래"))
    show("H2 매수일 소속 지수 등락", two(S[S.X_ret > 0], "상승") + two(S[S.X_ret <= 0], "하락"))
    b = [(-1, -.01), (-.01, 0), (0, .01), (.01, .02), (.02, 1)]
    show("H2b 매수일 소속 지수 등락 구간", sum((two(S[(S.X_ret > lo) & (S.X_ret <= hi)], f"{lo:.0%}~{hi:.0%}") for lo, hi in b), []))
    kk, qq = S.K_ma20 > 0, S.Q_ma20 > 0
    show("H3 두 지수 조합(20일선)", two(S[kk & qq], "둘 다 위") + two(S[kk & ~qq], "코스피만 위") + two(S[~kk & qq], "코스닥만 위") + two(S[~kk & ~qq], "둘 다 아래"))
    show("H4 소속 지수 20일 신고가", two(S[S.X_hi20 == True], "지수도 신고가") + two(S[S.X_hi20 != True], "아님"))
    med = S.X_vol20.median()
    show(f"H6 소속 지수 변동성(중앙값 {med:.1%})", two(S[S.X_vol20 <= med], "낮음") + two(S[S.X_vol20 > med], "높음"))

    # 다음날 아침 지수 갭에 따른 결과(예측이 아니라 원인 분해)
    b = [(-1, -.01), (-.01, -.003), (-.003, .003), (.003, .01), (.01, 1)]
    rows = []
    for lo, hi in b:
        x = S[(S.X_on > lo) & (S.X_on <= hi)]
        rows.append({"밤사이 지수": f"{lo:.1%}~{hi:.1%}", "n": len(x), "일수": x.date.nunique(), "종목 비용전%": round(x.gross.mean() * 100, 2), "비용후%": round((x.gross.mean() - COST) * 100, 2), "승률%": round((x.gross > COST).mean() * 100, 1)})
    show("밤사이 소속 지수 갭별 결과", rows)
    for lab, s in {"앞": S[S.date < SPLIT], "뒤": S[S.date >= SPLIT], "전체": S}.items():
        s = s.dropna(subset=["X_on"])
        bb, t, r2 = cluster_ols(s.gross.to_numpy() * 100, (s.X_on.to_numpy() * 100)[:, None], s.date)
        ex = s.gross - s.X_on
        print(f"{lab}: 종목수익 = {bb[0]:.3f}(t {t[0]:.2f}) + {bb[1]:.2f}(t {t[1]:.2f}) x 지수갭, R2 {r2:.3f}, 지수갭 평균 {s.X_on.mean()*100:.3f}%, 지수 초과수익 평균 {ex.mean()*100:.3f}%")

    # 지수 자체의 밤사이 성과(국면별) - ETF 실제 체결가 기준
    print("\n## 지수 ETF 밤사이 보유, 국면별(비용 0.03%)")
    for code, n in (("A069500", "KOSPI"), ("A229200", "KOSDAQ")):
        e = etf[code].copy()
        f = F[n].reindex(e.index)
        e["ma20"], e["ret"] = f["ma20"], f["ret"]
        e = e[(e.index >= S.date.min()) & e.gross.notna()]
        for lab, m in {"전체": e.ma20.notna(), "지수 20일선 위": e.ma20 > 0, "지수 20일선 아래": e.ma20 <= 0, "당일 상승": e.ret > 0, "당일 하락": e.ret <= 0}.items():
            o = []
            for per, z in (("앞", e[m & (e.index < SPLIT)]), ("뒤", e[m & (e.index >= SPLIT)])):
                r = z.gross - .0003
                o.append(f"{per} n{len(r)} {r.mean()*100:+.3f}% t{r.mean()/r.std()*np.sqrt(len(r)):.2f}")
            print(n, lab, " | ".join(o))

    # 자금 운용 비교
    print("\n## 자금 운용(5칸, 비용 0.23%)")
    cal = pd.DatetimeIndex(sorted(p.date.unique()))
    cal = cal[cal >= S.date.min()]
    res = {}
    for lab, m in {"필터 없음": S.date.notna(), "소속지수 20일선 위": S.X_ma20 > 0, "둘 다 20일선 위": kk & qq, "당일 지수 상승": S.X_ret > 0, "당일 지수 하락": S.X_ret <= 0}.items():
        eq = portfolio(S[m], cal)
        res[lab] = eq
        print(lab, f"누적 {eq.iloc[-1]-1:+.1%} MDD {mdd(eq):.1%} 거래 {m.sum()}")
    for n in ("KOSPI", "KOSDAQ"):
        c = F[n]["close"].reindex(cal)
        res[n] = c / c.iloc[0]
        print(n, f"누적 {res[n].iloc[-1]-1:+.1%} MDD {mdd(res[n]):.1%}")
    pd.DataFrame(res).to_pickle("curves.pkl")
    S.to_pickle("S_idx.pkl")
    p.to_pickle("p_idx.pkl")
