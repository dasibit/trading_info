"""채널③ 로디의 투자TV가 공개한 규칙과 숫자 재현"""
import numpy as np
import pandas as pd

from . import engine as eng
from .indicators import lag, roll_mean
from .market import CAP, FEE, SLIP, Market


def signals(m: Market) -> dict[str, np.ndarray]:
    C, O, H, L, A, V = m.C, m.O, m.H, m.L, m.A, m.V
    s5, s10, s20, s40 = (m.sma("C", n) for n in (5, 10, 20, 40))
    body = C / O - 1
    big = (A / lag(m.sma("A", 20), 1) >= 3) & (body >= .03) & (C > lag(m.hi(120), 1)) & (A >= 5e10)
    aligned = (s5 > s20) & (s20 > s40)
    # 눌림목 세 조건: 정배열과 상승 / 고점·저점 상승 / 20일선 근처까지 쉬었다가 종가가 전날 고가를 처음 넘음
    near = np.zeros((m.T, m.N), bool)
    for k in range(5):
        near |= np.nan_to_num(lag(L, k) / lag(s20, k), nan=9) <= 1.02
    pull = (lag((s10 > s20) & (s20 > s40), 5) & (s20 > lag(s20, 5)) & (s40 > lag(s40, 5)) & (m.hi(20) > lag(m.hi(20), 20))
            & (m.lo(20) > lag(m.lo(20), 20)) & near & (C > lag(H, 1)) & ~(lag(C, 1) > lag(H, 2)) & m.liquid)
    one = (aligned & (V / lag(m.sma("V", 20), 1) >= 4) & (C > lag(m.hi(60), 1)) & (body >= .03) & ((C - L) / (H - L) >= .6) & (A >= 3e10))
    return {"장대양봉": big, "눌림목": pull, "하루": one, "돌파60": m.crossed(60), "정배열": aligned, "시총300": m.rank < 300}


def big_candle(m: Market, S: dict) -> pd.DataFrame:
    """300종목을 언제 기준으로 고르느냐에 따라 (2015~2024년, 고점 대비 20%, 최대 100거래일)"""
    t = m.ix("2025-03-12")
    now = np.zeros(m.N, bool)
    now[np.argsort(-np.where(np.isfinite(m.M[t - 1]), m.M[t - 1], -1))[:300]] = True
    a, b = m.ix("2015-01-02"), m.ix("2024-12-30")
    rows = [{"대상": "채널이 공개한 표", "거래": 790, "승률": 47, "한번평균": 7.9, "2015년": 1.4, "2016년": -5.0, "2017년": 19.1, "2018년": -5.0,
             "2019년": -3.4, "2020년": 16.6, "2021년": 10.3, "2022년": -5.2, "2023년": 11.9, "2024년": 4.4}]
    for name, u in (("2025년 3월의 시총 300위로 과거를 계산", now[None, :]), ("사는 날의 시총 300위", S["시총300"]), ("모든 종목", True)):
        tr = m.trail(S["장대양봉"] & u, .20, hold=100, t0=a, t1=b)
        r = m.net(tr)
        y = m.year[tr[:, 2].astype(int)]
        rows.append({"대상": name, **m.stat(r), **{f"{q}년": r[y == q].mean() * 100 for q in range(2015, 2025)}})
    return pd.DataFrame(rows)


def exits(m: Market, S: dict, draws: int) -> pd.DataFrame:
    """같은 신호(시총 300위 안 장대양봉)를 파는 기준만 바꿔 굴린 계좌. 최대 250거래일"""
    e = S["장대양봉"] & S["시총300"]
    plan = [(f"고점에서 {p:.0%} 하락", dict(pct=p)) for p in (.05, .07, .10, .12, .15, .20, .25, .30, .40)]
    plan += [(f"{n}일 저가 이탈", dict(nlow=n)) for n in (3, 5, 10, 20, 40)]
    plan += [(f"볼린저 밴드 {b:.0%} 아래", dict(band=m.band(b))) for b in (.7, .5, .3, .1, 0)]
    rows = []
    for name, k in plan:
        tr = m.trail(e, **k)
        rows.append({"매도 기준": name, **m.stat(m.net(tr)), "평균보유일": tr[:, 7].mean(), **m.draws(tr, draws)})
    # 가장 좋았던 기준에서 가장 많이 번 열 종목을 빼거나 대상을 500위까지 넓히면
    tr = m.trail(e, band=m.band(.3))
    r = m.net(tr)
    gain = np.bincount(tr[:, 0].astype(int), r, minlength=m.N)
    keep = ~np.isin(tr[:, 0].astype(int), np.argsort(-gain)[:10])
    rows.append({"매도 기준": "볼린저 밴드 30% 아래, 많이 번 10종목 제외", **m.stat(r[keep]), "평균보유일": tr[keep, 7].mean(), **m.draws(tr[keep], draws)})
    tr = m.trail(S["장대양봉"] & (m.rank < 500), band=m.band(.3))
    rows.append({"매도 기준": "볼린저 밴드 30% 아래, 시총 500위까지", **m.stat(m.net(tr)), "평균보유일": tr[:, 7].mean(), **m.draws(tr, draws)})
    return pd.DataFrame(rows)


def entries(m: Market, S: dict, draws: int) -> pd.DataFrame:
    top, liq = S["시총300"], m.liquid
    plan = [("눌림목 세 조건, 전 종목, 10% 하락 매도", S["눌림목"], .10), ("눌림목 세 조건, 시총 300위, 10% 하락 매도", S["눌림목"] & top, .10),
            ("눌림목 세 조건, 시총 300위, 20% 하락 매도", S["눌림목"] & top, .20), ("60일 고점 돌파, 시총 300위, 20% 하락 매도", S["돌파60"] & top & liq, .20),
            ("60일 고점 돌파 + 정배열, 시총 300위, 20% 하락 매도", S["돌파60"] & top & liq & S["정배열"], .20),
            ("거래증가 장대양봉, 시총 300위, 20% 하락 매도", S["장대양봉"] & top, .20), ("거래증가 장대양봉, 전 종목, 20% 하락 매도", S["장대양봉"], .20)]
    rows = []
    for name, e, p in plan:
        tr = m.trail(e, p)
        rows.append({"규칙": name, **m.row(tr), **m.draws(tr, draws)})
    for name, lim in (("하루만: 종가 매수, 다음 날 종가 매도", .29), ("하루만: 상한가 마감도 샀다고 치면 (현실에서는 불가)", 9.)):
        tr = m.sim(S["하루"], hold=1, in_close=True, out_close=True, lim=lim)
        rows.append({"규칙": name, **m.row(tr)})
    return pd.DataFrame(rows)


def weekly_aligned(m: Market) -> np.ndarray:
    """지난주까지의 주봉 5·20·40주 평균이 정배열인가"""
    week = pd.Series(pd.to_datetime(m.dates)).dt.to_period("W-SUN").astype(str).values
    _, wi = np.unique(week, return_inverse=True)
    W = m.C[np.r_[np.where(np.diff(wi) != 0)[0], m.T - 1]]
    a = (roll_mean(W, 5) > roll_mean(W, 20)) & (roll_mean(W, 20) > roll_mean(W, 40))
    out = np.zeros((m.T, m.N), bool)
    out[wi > 0] = a[wi[wi > 0] - 1]
    return out


def comparisons(m: Market, S: dict) -> pd.DataFrame:
    """채널의 조언을 하나씩 떼어 비교"""
    C, H, liq, top = m.C, m.H, m.liquid, S["시총300"]
    rows = []

    def add(q, name, tr):
        rows.append({"질문": q, "묶음": name, **m.stat(m.net(tr))})

    near = lambda c, h: (c <= h) & (c >= h * .98)
    h60 = lag(m.hi(60), 1)
    before = near(C, h60) & liq & ~lag(near(C, h60), 1)
    h20 = lag(m.hi(20), 1)
    hit = (H > h20) & ~(lag(H, 1) > lag(m.hi(20), 2)) & liq
    wk = weekly_aligned(m)
    for scope, u in (("시총 300위", top), ("전 종목", np.ones_like(top))):
        add("저항을 넘은 뒤에 사면 나은가 (20% 하락 매도)", f"{scope}: 60일 고가의 2% 아래", m.trail(before & u, .20))
        add("저항을 넘은 뒤에 사면 나은가 (20% 하락 매도)", f"{scope}: 종가로 넘은 다음 날", m.trail(S["돌파60"] & liq & u, .20))
        add("종가로 넘어야 하는가 (20일 보유)", f"{scope}: 종가도 20일 고가 위", m.sim(hit & (C > h20) & u, hold=20, out_close=True))
        add("종가로 넘어야 하는가 (20일 보유)", f"{scope}: 장중에만 위", m.sim(hit & (C <= h20) & u, hold=20, out_close=True))
        add("주봉도 봐야 하는가 (눌림목, 10% 하락 매도)", f"{scope}: 주봉 정배열", m.trail(S["눌림목"] & wk & u, .10))
        add("주봉도 봐야 하는가 (눌림목, 10% 하락 매도)", f"{scope}: 주봉 정배열 아님", m.trail(S["눌림목"] & ~wk & u, .10))
    return pd.DataFrame(rows)


def averaging_down(m: Market, people: int = 5000) -> pd.DataFrame:
    """물타기와 손절. 코스피 전 종목, 계좌의 30%씩 40번, 120거래일 보유, 매일 종가로 평가"""
    e = m.ix("2026-11-18")
    ks = (m.mk == 1) & m.trad
    strong = (m.C >= .9 * m.hi(250)) & ks
    rng = np.random.default_rng(7)
    rows = [{"집단": "물타기 (채널)", "이긴 매매": 53, "넣은 돈 대비 수익": 3.3, "두 번 탄 종목의 손실 비율": 75, "반토막을 겪은 사람(원금 기준)": 78, "20 이하를 겪은 사람": 14,
             "최종 20 이하": 9, "최종 20~50": 18, "최종 50~100": 23, "최종 100~200": 23, "최종 200 이상": 28},
            {"집단": "손절 (채널)", "이긴 매매": 28, "반토막을 겪은 사람(원금 기준)": 13, "20 이하를 겪은 사람": 0, "가운데 사람": 100, "원금 이상으로 끝난 사람": 50,
             "최종 20 이하": 0, "최종 20~50": 5, "최종 50~100": 45, "최종 100~200": 38, "최종 200 이상": 12}]
    for name, u, mode in (("물타기", ks, 1), ("손절", ks, 0), ("그냥 보유", ks, 2), ("52주 고가의 90% 이상만 사고 손절", strong, 0)):
        t, j = np.where(u[m.t0: e - 121])
        t = t + m.t0
        pick = rng.integers(0, len(t), (people, 40))
        fin, low, dd, g = eng.dca_sim(m.O, m.C, m.trad, m.last, m.tax, t, j, pick, mode, .3, 120, FEE + SLIP)
        rows.append({"집단": name, "이긴 매매": g[0] / g[1] * 100, "넣은 돈 대비 수익": g[2] / g[3] * 100, "두 번 탄 종목의 손실 비율": g[5] / g[4] * 100 if g[4] else np.nan,
                     "반토막을 겪은 사람(원금 기준)": (low <= 50).mean() * 100, "반토막을 겪은 사람(고점 기준)": (dd <= -.5).mean() * 100, "20 이하를 겪은 사람": (low <= 20).mean() * 100,
                     "가운데 사람": np.median(fin), "원금 이상으로 끝난 사람": (fin >= 100).mean() * 100, "최종 20 이하": (fin <= 20).mean() * 100,
                     "최종 20~50": ((fin > 20) & (fin <= 50)).mean() * 100, "최종 50~100": ((fin > 50) & (fin < 100)).mean() * 100,
                     "최종 100~200": ((fin >= 100) & (fin < 200)).mean() * 100, "최종 200 이상": (fin >= 200).mean() * 100})
    return pd.DataFrame(rows)


def pyramiding(m: Market, S: dict) -> pd.DataFrame:
    """추가로 산 물량의 성적을 최근 1년 상승률로 나눈다. 돌파 기간 3 × 매도 3 × 대상 2 = 18가지"""
    uni = (m.sma("A", 20) >= 5e9) & (m.rawC >= 1000) & np.isfinite(m.M)
    r12 = np.where(uni, m.C / lag(m.C, 250) - 1, np.nan)
    pct = np.full((m.T, m.N), np.nan)
    for t in range(m.t0 - 1, m.T):
        ok = np.isfinite(r12[t])
        if ok.sum() > 10:
            pct[t, ok] = (np.argsort(np.argsort(r12[t, ok])) + 1) / ok.sum()
    rows = [{"대상": "채널", "돌파": "비공개", "매도": "비공개", "추가 거래": 366, "추가 하위 1/3": -1.6, "추가 중위 1/3": .4, "추가 상위 1/3": 6.9}]
    for scope, u in (("거래대금 50억↑", uni), ("시총 300위", uni & S["시총300"])):
        for n in (20, 60, 120):
            e = m.crossed(n) & u & S["정배열"]
            for name, p, b in (("고점에서 15% 하락", .15, m.one), ("고점에서 20% 하락", .20, m.one), ("볼린저 밴드 30% 아래", 0., m.band(.3))):
                tr = eng.pyramid_sim(m.O, m.H, m.L, m.C, m.trad, m.last, e, p, b, m.t0, m.T, 5, 250, CAP)
                q = tr[tr[:, 8] >= 0]
                r = q[:, 5] / q[:, 9] * (1 - m.tax[q[:, 3].astype(int)] - FEE - SLIP) / (1 + FEE + SLIP) - 1
                k = pct[q[:, 10].astype(int), q[:, 0].astype(int)]
                part = [r[(k > lo) & (k <= hi)].mean() * 100 for lo, hi in ((0, 1 / 3), (1 / 3, 2 / 3), (2 / 3, 1.01))]
                rows.append({"대상": scope, "돌파": f"{n}일 고가", "매도": name, "처음 산 물량 평균": m.net(tr).mean() * 100, "추가 거래": len(r), "추가 승률": (r > 0).mean() * 100,
                             "추가 평균": r.mean() * 100, "추가 하위 1/3": part[0], "추가 중위 1/3": part[1], "추가 상위 1/3": part[2]})
    return pd.DataFrame(rows)


def rotate(m: Market, score, ok, top: int, step: int, market=None) -> np.ndarray:
    """step거래일마다 점수 상위 top 종목을 같은 금액으로. 신호는 전날 종가, 체결은 당일 시가. market이 거짓이면 현금"""
    O, C, T = m.O, m.C, m.T
    eq = np.ones(T)
    cash, hold, px = 1.0, {}, {}
    for t in range(m.t0, T):
        off = market is not None and not market[t - 1]
        for j in list(hold):
            o = O[t, j] if m.trad[t, j] else (C[t, j] if np.isfinite(C[t, j]) else px[j])
            hold[j] *= o / px[j]
            px[j] = o
        E = sum(hold.values()) + cash
        if (t - m.t0) % step == 0 or (off and hold):
            pick = []
            if not off:
                s = np.where(ok[t - 1] & np.isfinite(score[t - 1]) & m.trad[t], score[t - 1], -np.inf)
                pick = [int(i) for i in np.argsort(-s)[:top] if s[i] > -np.inf]
            new, left = {}, E
            for j in set(hold) | set(pick):
                cur = hold.get(j, 0.0)
                want = E / top if j in pick else 0.0
                if not m.trad[t, j]:
                    want = cur
                d = want - cur
                left -= want + abs(d) * (FEE + SLIP) + (m.tax[t] * -d if d < 0 else 0)
                if want > 0:
                    new[j] = want
                    px[j] = O[t, j] if m.trad[t, j] else px.get(j, C[t, j])
            hold, cash = new, left
        for j in list(hold):
            c = C[t, j]
            if np.isfinite(c):
                hold[j] *= c / px[j]
                px[j] = c
            elif t > m.last[j]:
                cash += hold.pop(j)
        eq[t] = sum(hold.values()) + cash
    return eq


def leaders(m: Market, S: dict) -> pd.DataFrame:
    """12개월 수익률이 플러스인 종목 가운데 강한 순서로 담고 바꿔 탄다"""
    C, top = m.C, S["시총300"]
    uni = (m.sma("A", 20) >= 5e9) & (m.rawC >= 1000) & np.isfinite(m.M)
    mom = {n: C / lag(C, n) - 1 for n in (20, 60, 120, 250)}

    def pct(x):
        y = np.where(uni & top & np.isfinite(x), x, np.nan)
        o = np.full_like(y, np.nan)
        for t in range(m.t0 - 1, m.T):
            q = np.isfinite(y[t])
            if q.any():
                o[t, q] = (np.argsort(np.argsort(y[t, q])) + 1) / q.sum()
        return o

    score = sum(pct(x) for x in mom.values()) / 4
    ks = np.where(m.mk == 1, m.M, np.nan)
    k200 = np.argsort(np.argsort(-np.where(np.isfinite(ks), ks, -1), axis=1), axis=1) < 200
    idx = m.index(1)
    above = idx > np.convolve(idx, np.ones(120) / 120)[: m.T]
    rows = []

    def add(name, eq):
        p = m.perf(eq)
        rows.append({"방법": name, "연수익": p["연수익"], "최대낙폭": p["최대낙폭"], **{f"{y}년": v for y, v in p["연도별"].items()}})

    for name, x in (("코스피 그냥 보유", idx), ("코스닥 그냥 보유", m.index(2))):
        base = np.ones(m.T)
        base[m.t0 - 1:] = x[m.t0 - 1:] / x[m.t0 - 1]
        add(name, base)
    add("시총 300위 같은 금액, 4주마다", equal_weight(m))
    up = mom[250] > 0
    add("강한 20종목, 4주마다", rotate(m, score, top & uni & up, 20, 20))
    add("강한 20종목, 2주마다", rotate(m, score, top & uni & up, 20, 10))
    add("강한 20종목, 4주마다, 코스피가 120일 평균 위일 때만", rotate(m, score, top & uni & up, 20, 20, above))
    add("코스피 시총 200위, 1개월 강한 3종목, 4주마다", rotate(m, mom[20], k200 & up, 3, 20))
    add("코스피 시총 200위, 1개월 강한 10종목, 4주마다", rotate(m, mom[20], k200 & up, 10, 20))
    add("약한 20종목(반대로), 4주마다", rotate(m, -score, top & uni, 20, 20))
    return pd.DataFrame(rows)


def equal_weight(m: Market, n: int = 300, step: int = 20) -> np.ndarray:
    """시가총액 상위 n종목을 같은 금액으로 담고 step거래일마다 맞춘다(비용 포함)"""
    eq = np.ones(m.T)
    E, w = 1.0, None
    for t in range(m.t0, m.T):
        if w is not None:
            w = w * (1 + np.where(np.isfinite(m.ret[t]), m.ret[t], 0))
            E = w.sum()
        if (t - m.t0) % step == 0:
            pick = (m.rank[t] < n) & np.isfinite(m.C[t])
            new = np.where(pick, E / pick.sum(), 0)
            move = np.abs(new - (w if w is not None else 0)).sum()
            E -= move * (FEE + SLIP) + move / 2 * m.tax[t]
            w = new / new.sum() * E
        eq[t] = E
    return eq


def spread_risk(m: Market, draws: int = 400) -> pd.DataFrame:
    """시총 300위 안에서 n종목을 같은 금액으로 담았을 때 하루 손실"""
    r = np.where(np.isfinite(m.ret), m.ret, 0.0)
    rng = np.random.default_rng(3)
    rows = []
    for n in (1, 3, 5, 10, 20, 30, 50):
        x = np.empty((m.T - m.t0, draws), np.float32)
        for q, t in enumerate(range(m.t0, m.T)):
            pool = np.where((m.rank[t - 1] < 300) & np.isfinite(m.ret[t]))[0]
            x[q] = r[t][pool[rng.integers(0, len(pool), (draws, n))]].mean(1)
        rows.append({"종목 수": n, "100일에 하루": np.percentile(x, 1) * 100, "1000일에 하루": np.percentile(x, .1) * 100, "가장 나쁜 날(중간값)": np.median(x.min(0)) * 100})
    return pd.DataFrame(rows)


def breadth(m: Market, S: dict) -> pd.DataFrame:
    """달마다 정배열 종목 비율, 정배열 종목이 60일 고점을 새로 넘은 횟수, 코스피 시총 200위 중 12개월 수익률이 플러스인 종목 수"""
    s20 = m.sma("C", 20)
    al = S["정배열"] & (s20 > lag(s20, 5))
    ok = m.liquid & np.isfinite(m.sma("C", 40))
    ks = np.where((m.mk == 1) & m.trad & np.isfinite(m.M), m.M, -1)
    up12 = np.full(m.T, np.nan)
    for t in range(m.t0, m.T):
        u = np.argsort(-ks[t])[:200]
        up12[t] = (m.C[t, u] / m.C[t - 250, u] - 1 > 0).sum()
    d = pd.DataFrame({"정배열 비율": (al & ok).sum(1) / ok.sum(1) * 100, "정배열 돌파 신호 수": (S["돌파60"] & al & m.liquid).sum(1), "12개월 수익률이 플러스인 종목 수": up12},
                     index=pd.to_datetime(m.dates)).loc[str(m.dates[m.t0]):]
    g = d.groupby(d.index.strftime("%Y-%m"))
    return pd.DataFrame({"정배열 비율(평균)": g["정배열 비율"].mean(), "정배열 돌파 신호 수(합)": g["정배열 돌파 신호 수"].sum(),
                         "12개월 수익률 플러스(월말, 200개 중)": g["12개월 수익률이 플러스인 종목 수"].last()}).rename_axis("월").reset_index()


def run(m: Market, draws: int) -> dict[str, pd.DataFrame]:
    with np.errstate(all="ignore"):
        S = signals(m)
        return {"ch3_장대양봉_종목기준": big_candle(m, S), "ch3_파는기준_비교": exits(m, S, draws), "ch3_사는규칙": entries(m, S, draws), "ch3_조언별_비교": comparisons(m, S),
                "ch3_물타기_실험": averaging_down(m), "ch3_피라미딩": pyramiding(m, S), "ch3_주도주_교체": leaders(m, S), "ch3_분산과_하루손실": spread_risk(m), "ch3_월별_시장상태": breadth(m, S)}
