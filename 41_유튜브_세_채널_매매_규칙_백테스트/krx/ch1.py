"""채널① 서태준의 매매일지에서 나온 규칙

채널은 금·나스닥을 분봉으로 매매한다. 여기서는 같은 규칙을 국내 주식 일봉으로 옮겨 시험하므로
결과로 채널의 실제 성과를 판정할 수 없다.
"""
import numpy as np
import pandas as pd

from . import engine as eng
from .indicators import atr, lag, pivots
from .market import CAP, FEE, SLIP, Market


def strategies(m: Market) -> pd.DataFrame:
    C, H, L, V = m.C, m.H, m.L, m.V
    liq = m.liquid & m.trad
    rows = []

    def add(group, name, tr):
        rows.append({"묶음": group, "규칙": name, **m.row(tr)})

    # 박스: 앞선 20일 폭이 4~15%
    top, bottom = lag(m.hi(20), 1), lag(m.lo(20), 1)
    width = top / bottom - 1
    narrow = (width <= .15) & (width >= .04)
    pos = (C - bottom) / (top - bottom)
    low = narrow & (pos >= 0) & (pos <= .25) & liq
    goal = bottom + .8 * (top - bottom)
    v5, v60 = m.sma("V", 5), m.sma("V", 60)
    for name, e in (("하단 25%에서 매수", low), ("하단 + 거래량 5일 평균 < 60일 평균", low & (v5 < v60)),
                    ("하단 + 거래량 5일 평균 ≥ 60일 평균", low & (v5 >= v60))):
        add("박스", name, m.sim(e, stop=bottom, target=goal, hold=20))

    # 수렴 뒤 돌파
    up = narrow & (C > top) & liq
    leave = (v5 < v60) | (C < lag(m.lo(10), 1))
    big = V > v60
    three = big & lag(big, 1) & lag(big, 2) & lag(narrow & (C > top), 2) & (C > lag(top, 2)) & liq
    for name, e in (("거래량 조건 없음", up), ("거래량 < 60일 평균", up & (V < v60)), ("거래량 > 60일 평균", up & big),
                    ("거래량 > 1.5배", up & (V > 1.5 * v60)), ("거래량 > 3배", up & (V > 3 * v60)), ("3일 연속 평균 이상", three)):
        add("수렴 뒤 돌파", name, m.sim(e, exit_c=leave, stop=bottom, hold=60))

    # 추세선(액션라인·세이프티라인)
    ph, pl = pivots(H, 3, True), pivots(L, 3, False)
    for name, need3, safety in (("접점 2개 돌파, 세이프티라인", False, True), ("접점 3개 돌파, 세이프티라인", True, True),
                                ("접점 3개 돌파, 고정 손절", True, False)):
        add("추세선", name, eng.trendline_sim(m.O, H, L, C, m.trad, m.last, liq, ph, pl, 3, need3, .01, m.t0, m.T, 120, safety, CAP))

    # BOS + FVG
    ph5 = pivots(H, 5, True)
    for r in (1.0, 2.0, 3.0):
        add("BOS+FVG", f"손익비 1:{int(r)}", eng.fvg_sim(m.O, H, L, C, m.trad, m.last, liq, ph5, 5, m.t0, m.T, r, 40, 10, CAP))

    # 터틀과 비교 기준
    n20 = atr(H, L, C, 20)
    add("터틀", "20일 돌파, 10일 저가 청산, 손절 2N", m.sim((C > top) & liq, exit_c=C < lag(m.lo(10), 1), stop=C - 2 * n20, hold=250))
    add("터틀", "55일 돌파, 20일 저가 청산, 손절 2N", m.sim((C > lag(m.hi(55), 1)) & liq, exit_c=C < bottom, stop=C - 2 * n20, hold=250))
    rnd = np.random.default_rng(7).random((m.T, m.N))
    add("비교 기준", "아무 날이나 사서 20거래일 보유", m.sim((rnd < .02) & liq, hold=20))
    return pd.DataFrame(rows)


def entry_timing(m: Market) -> pd.DataFrame:
    """60일 고가를 처음 넘은 날을 네 가지 시점에 사 본다. 20거래일 보유, 종가가 고가의 95% 아래면 다음 날 시가 매도"""
    O, H, L, C = m.O, m.H, m.L, m.C
    T = m.T
    level = lag(m.hi(60), 1)
    ev = (H > level) & ~(lag(C, 1) > lag(m.hi(60), 2)) & m.liquid & m.trad & (level > 0)
    ev[: m.t0] = False
    ev[T - 25:] = False
    ti, jj = np.where(ev)
    keep = O[ti, jj] / C[ti - 1, jj] - 1 < .29
    ti, jj = ti[keep], jj[keep]
    R, op, cl = level[ti, jj], O[ti, jj], C[ti, jj]

    def forward(te, je, pe, stop, hold=20):
        out = np.empty(len(te))
        for n in range(len(te)):
            t, j = te[n], je[n]
            end = min(m.last[j], T - 1)
            q = min(t + hold, end)
            x = C[q, j]
            for s in range(t, min(t + hold, end)):
                if C[s, j] < stop[n]:
                    q = min(s + 1, end)
                    x = O[q, j] if m.trad[q, j] else C[q, j]
                    break
            out[n] = x * (1 - m.tax[q] - FEE - SLIP) / (pe[n] * (1 + FEE + SLIP)) - 1
        return out

    st = R * .95
    above = cl > R
    touch = np.maximum(op, R)
    can = above & (cl / C[ti - 1, jj] - 1 < .29) & m.trad[ti + 1, jj] & (O[ti + 1, jj] / cl - 1 < .29)
    two = can & (C[ti + 1, jj] > R) & m.trad[ti + 2, jj]
    pull = []
    for n in np.where(can)[0]:                                   # 열흘 안에 돌파값까지 내려왔다가 버틴 날
        t, j = ti[n], jj[n]
        for s in range(t + 1, min(t + 11, T - 2)):
            if C[s, j] < R[n]:
                break
            if L[s, j] <= R[n] * 1.01:
                if m.trad[s + 1, j]:
                    pull.append((s + 1, j, O[s + 1, j], st[n]))
                break
    p = np.array(pull)
    rows = [("1. 넘자마자 장중에", forward(ti, jj, touch, st)),
            ("   그중 종가도 위였던 날만 (결과를 알고 고름)", forward(ti[above], jj[above], touch[above], st[above])),
            ("   그중 종가가 다시 아래였던 날만", forward(ti[~above], jj[~above], touch[~above], st[~above])),
            ("2. 종가 확인 뒤 다음 날 시가", forward(ti[can] + 1, jj[can], O[ti[can] + 1, jj[can]], st[can])),
            ("3. 다음 날 종가도 위면 그다음 날 시가", forward(ti[two] + 2, jj[two], O[ti[two] + 2, jj[two]], st[two])),
            ("4. 되돌림이 버틴 다음 날 시가", forward(p[:, 0].astype(int), p[:, 1].astype(int), p[:, 2], p[:, 3]))]
    return pd.DataFrame([{"사는 시점": n, **m.stat(r)} for n, r in rows])


def stops(m: Market) -> tuple[pd.DataFrame, pd.DataFrame]:
    """손절 5%를 두 가지 방법으로 지켰을 때 실제 손실, 그리고 손익비별 본전 승률"""
    e = m.crossed(60) & m.liquid & m.trad
    rows = []
    for name, at_close in (("장중에 닿으면 바로 (예약 손절)", False), ("종가를 보고 다음 날 시가", True)):
        tr = m.sim(e, sp=.05, tp=.15, hold=60, stop_close=at_close)
        hit = tr[:, 6] == 1
        g = (tr[hit, 5] / tr[hit, 4] - 1) * 100
        q = np.percentile(g, [50, 10, 5, 1])
        rows.append({"손절 방법": name, "손절 횟수": int(hit.sum()), "실제 손실 중간값": q[0], "나쁜 10%": q[1], "나쁜 5%": q[2],
                     "나쁜 1%": q[3], "최악": g.min(), "계획의 1.5배 넘게 잃은 비율": (g < -7.5).mean() * 100, "계획의 2배 넘게 잃은 비율": (g < -10).mean() * 100})
    rnd = np.random.default_rng(7).random((m.T, m.N))
    rr = []
    for tp in (.05, .10, .15, .20):
        s = m.stat(m.net(m.sim(e, sp=.05, tp=tp, hold=60, stop_close=False)))
        b = m.stat(m.net(m.sim((rnd < .01) & m.liquid & m.trad, sp=.05, tp=tp, hold=60, stop_close=False)))
        rr.append({"손절": "5%", "익절": f"{tp:.0%}", "계산상 본전 승률": 5 / (5 + tp * 100) * 100,
                   "실제 본전 승률": -s["평균손실"] / (s["평균이익"] - s["평균손실"]) * 100, **s, "아무 날 승률": b["승률"], "아무 날 한번평균": b["한번평균"]})
    return pd.DataFrame(rows), pd.DataFrame(rr)


def run(m: Market, draws: int) -> dict[str, pd.DataFrame]:
    with np.errstate(all="ignore"):
        stop, rr = stops(m)
        return {"ch1_전략": strategies(m), "ch1_돌파_진입시점": entry_timing(m), "ch1_손절방법": stop, "ch1_손익비": rr}
