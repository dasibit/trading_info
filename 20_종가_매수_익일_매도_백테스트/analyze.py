import itertools
import sys

import numpy as np
import pandas as pd

from breakout_overnight import COST, ETFS, SPLIT, Rule, mdd, portfolio, prepare, signals, summary

raw = pd.read_csv(sys.argv[1], dtype={"code": str})
p_all = prepare(raw)
p = p_all[~p_all["code"].isin(ETFS)].copy()
cal = pd.DatetimeIndex(sorted(p_all.loc[p_all["code"] == "A069500", "date"]))
etf = p_all[p_all["code"] == "A069500"].set_index("date")
print("종목", p["code"].nunique(), "행", len(p), p["date"].min().date(), p["date"].max().date())
print("NXT 비율(개장 후)", round(p.loc[p["date"] >= "2025-03-04", "nxt"].mean(), 3), "bad", int(p["bad"].sum()))


def show(title, rows):
    print("\n##", title)
    print(pd.DataFrame(rows).to_string(index=False))


def split(s, label):
    a, b = s[s["date"] < SPLIT], s[s["date"] >= SPLIT]
    return [{"조건": label, "기간": "앞", **summary(a)}, {"조건": label, "기간": "뒤", **summary(b)}]


base = Rule()
S = signals(p, base)
show("기본 규칙: 60일 전고점, 거래량 2배, 거래대금 50억", split(S, "기본"))

# 요소 분해
allv = p[(p["value"] >= 50e8) & p["gross"].notna() & (p["day"] < 0.29) & p["ph60"].notna() & p["vr"].notna()]
allv = allv[~(allv["exit_nxt"] & (allv["gross"].abs() >= 0.15))]
brk = allv["kc"] > allv["ph60"]
vol = allv["vr"] >= 2
rows = []
for lab, m in {"전체(거래대금50억)": brk | True, "돌파+거래량": brk & vol, "돌파만": brk & ~vol, "거래량만": ~brk & vol, "둘다아님": ~brk & ~vol}.items():
    rows += split(allv[m], lab)
show("요소 분해", rows)

# 시가 기준별: 9시 KRX 시가(깨끗) vs 8시 NXT 첫 체결
rows = []
for lab, m in {"매도=KRX 9시 시가": ~S["exit_nxt"], "매도=NXT 8시 첫체결": S["exit_nxt"]}.items():
    rows += split(S[m], lab)
show("매도 가격 종류", rows)

# 당일 상승률
rows = []
for lo, hi in [(-1, 0.05), (0.05, 0.10), (0.10, 0.15), (0.15, 0.20), (0.20, 0.29)]:
    rows += split(S[(S["day"] >= lo) & (S["day"] < hi)], f"당일 {lo:.0%}~{hi:.0%}")
show("당일 상승률별", rows)
rows = []
for lo, hi in [(2, 3), (3, 5), (5, 10), (10, 1e9)]:
    rows += split(S[(S["vr"] >= lo) & (S["vr"] < hi)], f"거래량 {lo}~{hi:g}배")
show("거래량 배수별", rows)
rows = []
for lo, hi in [(0, .9), (.9, .95), (.95, .98), (.98, 1.01)]:
    q = S["kc"] / S["hi"]
    rows += split(S[(q >= lo) & (q < hi)], f"종가/고가 {lo}~{hi}")
show("고가 대비 마감 위치", rows)
rows = []
for lo, hi in [(50e8, 200e8), (200e8, 1000e8), (1000e8, 1e18)]:
    rows += split(S[(S["value"] >= lo) & (S["value"] < hi)], f"거래대금 {lo/1e8:.0f}억~")
show("거래대금별", rows)
up = etf["kc"] > etf["ma20"]
S["mkt_up"] = S["date"].map(up)
rows = []
for lab, m in {"시장 20일선 위": S["mkt_up"] == True, "시장 20일선 아래": S["mkt_up"] == False}.items():
    rows += split(S[m], lab)
show("시장 상태", rows)

# 규칙 탐색: 앞 기간만 보고 고른 뒤 뒤 기간에서 시험
grid = []
for n, k, v, (lo, hi), nh in itertools.product((20, 60, 120, 250), (1.5, 2, 3, 5), (20e8, 50e8, 200e8), ((-1, .29), (.03, .10), (.05, .15), (.10, .29), (-1, .15)), (0, .95, .98)):
    s = signals(p, Rule(n, k, v, hi, lo, nh))
    a, b = summary(s[s["date"] < SPLIT]), summary(s[s["date"] >= SPLIT])
    if a["n"] >= 40 and b.get("n", 0) >= 20:
        grid.append({"N": n, "vol": k, "val억": v / 1e8, "day": f"{lo}~{hi}", "nh": nh, "앞n": a["n"], "앞net": a["net%"], "앞t": a["t(day)"], "뒤n": b["n"], "뒤net": b["net%"], "뒤t": b["t(day)"], "뒤win": b["win%"]})
G = pd.DataFrame(grid).sort_values("앞t", ascending=False)
print("\n## 규칙 탐색", len(G), "개. 앞 기간 상위 10개의 뒤 기간 성적")
print(G.head(10).to_string(index=False))
print("앞 net>0:", (G["앞net"] > 0).mean().round(3), "뒤 net>0:", (G["뒤net"] > 0).mean().round(3), "둘다>0:", ((G["앞net"] > 0) & (G["뒤net"] > 0)).mean().round(3), "순위상관", G["앞net"].corr(G["뒤net"], method="spearman").round(3))
print("상위10 평균 앞/뒤 net:", G.head(10)["앞net"].mean().round(3), G.head(10)["뒤net"].mean().round(3))

# 강건성
print("\n## 강건성")
for lab, s in {"앞": S[S["date"] < SPLIT], "뒤": S[S["date"] >= SPLIT], "전체": S}.items():
    net = (s["gross"] - COST).sort_values(ascending=False)
    k = max(1, int(len(net) * .02))
    print(lab, "n", len(net), "합계%", round(net.sum() * 100, 1), f"상위2%({k}건) 제외 평균%", round(net.iloc[k:].mean() * 100, 3), "비용별 평균%", {c: round((s["gross"].mean() - c) * 100, 3) for c in (0.0023, 0.0033, 0.0043, 0.0053)})

rng = np.random.default_rng(7)
days = S.groupby("date")["gross"].agg(["sum", "count"]).to_numpy()
bs = []
for _ in range(5000):
    d = days[rng.integers(0, len(days), len(days))]
    bs.append(d[:, 0].sum() / d[:, 1].sum() - COST)
print("평균 순수익 95% 구간(날짜 부트스트랩)%", np.round(np.percentile(bs, [2.5, 97.5]) * 100, 3))

# 같은 날 무작위 종목 매수와 비교
pool = {d: g["gross"].to_numpy() for d, g in allv.groupby("date")}
cnt = S.groupby("date").size()
rnd = [np.concatenate([rng.choice(pool[d], c) for d, c in cnt.items() if d in pool]).mean() for _ in range(2000)]
print("신호 평균 gross%", round(S["gross"].mean() * 100, 3), "무작위 평균%", round(np.mean(rnd) * 100, 3), "무작위가 신호 이상일 확률", round(np.mean(np.array(rnd) >= S["gross"].mean()), 4))

# 자금 운용
print("\n## 자금 운용 (5칸 분할)")
sig_cal = cal[cal >= S["date"].min()]
for lab, c in {"비용 0.23%": COST, "비용 0.43%(미끄러짐 0.2%)": COST + .002, "비용 0": 0}.items():
    eq = portfolio(S, sig_cal, cost=c)
    y = eq.groupby(eq.index.year).last()
    yr = (y / y.shift(1).fillna(1) - 1).mul(100).round(1).to_dict()
    print(lab, "누적%", round((eq.iloc[-1] - 1) * 100, 1), "MDD%", round(mdd(eq) * 100, 1), yr)
e = etf["kc"].reindex(sig_cal).dropna()
print("KODEX200 보유%", round((e.iloc[-1] / e.iloc[0] - 1) * 100, 1))
eq = portfolio(S, sig_cal)
eq0 = portfolio(S, sig_cal, cost=0)
print("월말", pd.DataFrame({"net": eq, "gross": eq0}).resample("ME").last().mul(100).round(1).to_csv())
print("매도 후 당일 추가 등락(시가→종가) 평균%", round(S["next_intraday"].mean() * 100, 3))
S.to_pickle("/home/claude/work/S.pkl")
