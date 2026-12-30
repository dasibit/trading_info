"""채널② 퀀트 박대리가 공개한 매매법 재현

steps(): 채널과 같은 조건에서 출발해 현실 조건을 하나씩 더한다.
long_run(): 2016년부터 11년, 실제 비용, 상장폐지 포함, 다음 날 시가.
"""
import numpy as np
import pandas as pd

from . import engine as eng
from .indicators import ema, lag, rsi
from .market import CHANNEL_COST, FEE, SLIP, Market

CHANNEL_END = "2026-12-19"


def weekly_rsi(m: Market, n: int = 14) -> np.ndarray:
    """주봉 RSI. 끝나지 않은 이번 주는 그날 종가로 계산한다."""
    C, T, N = m.C, m.T, m.N
    week = pd.Series(pd.to_datetime(m.dates)).dt.to_period("W-SUN").astype(str).values
    _, wi = np.unique(week, return_inverse=True)
    W = C[np.r_[np.where(np.diff(wi) != 0)[0], T - 1]]
    G = np.full(W.shape, np.nan)
    B = np.full(W.shape, np.nan)
    g, l, c = np.zeros(N), np.zeros(N), np.zeros(N, int)
    for w in range(1, len(W)):
        d = W[w] - W[w - 1]
        ok = np.isfinite(d)
        u, z = np.where(d > 0, d, 0), np.where(d < 0, -d, 0)
        c = np.where(ok, c + 1, 0)
        g = np.where(~ok, 0, np.where(c <= n, g + u / n, (g * (n - 1) + u) / n))
        l = np.where(~ok, 0, np.where(c <= n, l + z / n, (l * (n - 1) + z) / n))
        G[w], B[w] = np.where(c >= n, g, np.nan), np.where(c >= n, l, np.nan)
    out = np.full((T, N), np.nan, np.float32)
    for t in range(T):
        w = wi[t]
        if w < 1:
            continue
        d = C[t] - W[w - 1]
        gg = (G[w - 1] * (n - 1) + np.where(d > 0, d, 0)) / n
        ll = (B[w - 1] * (n - 1) + np.where(d < 0, -d, 0)) / n
        out[t] = np.where(ll == 0, 100, 100 - 100 / (1 + gg / ll))
    return out


def rules(m: Market) -> dict[str, dict]:
    """이름 → 매수 조건과 매도 방법. since는 채널 영상이 시험을 시작한 날"""
    C, H, L, A, T, N = m.C, m.H, m.L, m.A, m.T, m.N
    up200 = C > m.sma("C", 200)
    r2, r14, w14 = rsi(C, 2), rsi(C, 14), weekly_rsi(m)
    wr = -100 * (m.hi(10) - C) / (m.hi(10) - m.lo(10))
    macd = ema(C, 12) - ema(C, 26)
    sig = ema(macd, 9)
    hist = macd - sig
    down = C < lag(C, 4)                                           # TD9: 4일 전보다 낮은 종가가 9번 연속
    cnt = np.zeros((T, N), np.int16)
    for t in range(1, T):
        cnt[t] = np.where(down[t], cnt[t - 1] + 1, 0)
    td9 = (cnt == 9) & (C / lag(C, 9) - 1 <= -.10)
    low9 = m.lo(9)
    bar = np.full((T, N), np.nan, np.float32)                      # 아홉 봉 중 최저 봉의 길이
    for k in range(9):
        lk, hk = lag(L, k), lag(H, k)
        bar = np.where((lk == low9) & ~np.isfinite(bar), hk - lk, bar)
    conv, base = (m.hi(9) + m.lo(9)) / 2, (m.hi(26) + m.lo(26)) / 2
    a, b = lag((conv + base) / 2, 26), lag((m.hi(52) + m.lo(52)) / 2, 26)
    cloud_top, cloud_low = np.fmax(a, b), np.fmin(a, b)
    year_high = np.zeros((T, N), bool)
    year_high[1:] = C[1:] >= m.hi(250)[:-1]
    high20 = np.zeros((T, N), bool)
    high20[1:] = C[1:] > m.hi(20)[:-1]
    # 시장 조건: 전 종목 단순 평균선이 20일 평균 위이고 20일 평균이 오르는 중
    r = np.where(np.isfinite(m.ret) & (m.mk > 0), m.ret, np.nan)
    avg = np.cumprod(1 + np.nan_to_num(np.nanmean(np.clip(r, -.3, .3), axis=1)))
    m20 = np.convolve(avg, np.ones(20) / 20)[:T]
    good = (avg > m20) & (m20 > np.r_[np.full(5, np.nan), m20[:-5]])
    anyday = np.zeros((T, N), bool)
    anyday[1:] = np.random.default_rng(5).random((T - 1, N)) < .01
    oneil = year_high & (A >= 5e9)
    pct = dict(stop_close=False)
    return {
        "RSI(2) 코너스": dict(entry=up200 & (r2 < 5), exit_c=(C > m.sma("C", 5)) | (C < m.sma("C", 200)), hold=10, since="2022-09-01"),
        "RSI(14) 일봉": dict(entry=r14 < 30, sp=.04, tp=.08, hold=40, since="2022-09-01", **pct),
        "RSI(14) 일봉+주봉": dict(entry=(r14 < 30) & (w14 < 30), sp=.04, tp=.08, hold=40, since="2022-09-01", **pct),
        "윌리엄스 %R": dict(entry=up200 & (wr < -95), exit_c=(wr >= -50) | (C < m.sma("C", 200)), hold=20, since="2022-09-01"),
        "MACD 막대": dict(entry=up200 & (hist < 0) & (lag(hist, 1) < 0) & (hist > lag(hist, 1)) & (lag(hist, 1) <= lag(hist, 2)),
                       exit_c=((macd > sig) & (lag(macd, 1) <= lag(sig, 1))) | (C < m.sma("C", 200)), hold=20, since="2022-09-01"),
        "TD9": dict(entry=td9, exit_c=C > m.sma("C", 10), stop=low9 - bar, hold=10, since="2021-11-29"),
        "일목 기준선": dict(entry=(C > cloud_top) & (L <= base) & (C > base), exit_c=C < cloud_low, exit_p=C < conv, hold=20, since="2022-09-01"),
        "1년 신고가 (오닐)": dict(entry=oneil, sp=.08, tp=.20, hold=60, since="2022-11-01", **pct),
        "1년 신고가 + 시장 조건": dict(entry=oneil & good[:, None], sp=.08, tp=.20, hold=60, since="2022-11-01", **pct),
        "20일 신고가 (시스)": dict(entry=high20, exit_c=np.nan_to_num(m.ret) <= -.03, hold=20, since="2021-11-29"),
        "아무 날 20일 보유": dict(entry=anyday, hold=20, since="2022-09-01"),
    }


def _trade(m: Market, rule: dict, mask, close: bool, lim: float, t0=None, t1=None) -> np.ndarray:
    k = {x: v for x, v in rule.items() if x not in ("entry", "since")}
    return m.sim(rule["entry"] & mask, in_close=close, out_close=close, t0=t0, t1=t1, lim=lim, **k)


def steps(m: Market, R: dict) -> pd.DataFrame:
    end = m.ix(CHANNEL_END)
    rows = []
    for name, rule in R.items():
        t0 = m.ix(rule["since"])
        for step, close, mask, lim, liquid in (("1 채널과 같은 조건", True, m.alive, 9., False), ("2 상한가 마감은 못 삼", True, m.alive, .29, False),
                                               ("3 상장폐지 종목 포함", True, m.every, .29, False), ("4 다음 날 시가에 체결", False, m.every, .29, False),
                                               ("5 거래대금 10억↑, 실제 비용", False, m.every, .29, True)):
            ok = (m.liquid & mask) if liquid else np.broadcast_to(mask, (m.T, m.N))
            tr = _trade(m, rule, ok, close, lim, t0, end)
            rows.append({"매매법": name, "조건": step, "시작": rule["since"], **m.stat(m.net(tr, None if liquid else CHANNEL_COST))})
    return pd.DataFrame(rows)


def long_run(m: Market, R: dict, draws: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    """11년 성적과 계좌, 그리고 하루에 신호가 뜬 종목 수별 성적"""
    rows, crowd = [], []
    for name, rule in R.items():
        tr = _trade(m, rule, m.liquid, False, .29)
        r = m.net(tr)
        row = {"매매법": name, **m.row(tr, r), **m.draws(tr, draws, at_open="sp" not in rule)}
        row["잃은 해 수"] = sum(row[f"{y}년"] < 0 for y in np.unique(m.year[m.t0:]))
        rows.append(row)
        t = tr[:, 1].astype(int)
        n = np.bincount(t, minlength=m.T)[t]
        for lo, hi in ((1, 3), (4, 10), (11, 30), (31, 100), (101, 9999)):
            q = (n >= lo) & (n <= hi)
            if q.any():
                crowd.append({"매매법": name, "하루 신호 수": f"{lo}~{hi}" if hi < 9999 else "101 이상", "날 수": len(np.unique(t[q])), **m.stat(r[q])})
    return pd.DataFrame(rows), pd.DataFrame(crowd)


def extras(m: Market) -> pd.DataFrame:
    """상한가 다음 날, 변동성 돌파, 거래대금 새 얼굴"""
    O, H, L, C, A, T, N = m.O, m.H, m.L, m.C, m.A, m.T, m.N
    ret = np.nan_to_num(m.ret)
    rows = []

    def intraday(buy, sell, t_sell):
        return sell * (1 - m.tax[t_sell] - FEE - SLIP) / (buy * (1 + FEE + SLIP)) - 1

    # 상한가로 끝난 다음 날 시가에 사서 종가에 판다
    up = (ret >= .295) & m.trad & (m.rawC >= 1000)
    up[: m.t0] = False
    t, j = np.where(up[: T - 1])
    first = np.isfinite(C).argmax(0)
    ok = m.trad[t + 1, j] & (t > first[j] + 1)
    t, j = t[ok], j[ok]
    ok = O[t + 1, j] / C[t, j] - 1 < .29
    t, j = t[ok], j[ok]
    rows.append({"규칙": "상한가 다음 날 시가 매수, 종가 매도", **m.stat(intraday(O[t + 1, j], C[t + 1, j], t + 1)),
                 "비용 전 평균": (C[t + 1, j] / O[t + 1, j] - 1).mean() * 100, "시가 갭 평균": (O[t + 1, j] / C[t, j] - 1).mean() * 100})
    # 변동성 돌파: 시가 + 전날 움직인 폭의 절반을 넘으면 사고 다음 날 시가에 판다
    span = lag(H - L, 1)
    trig = O + .5 * span
    hit = (H >= trig) & m.trad & m.liquid & (span > 0) & lag(m.trad, 1)
    hit[: m.t0] = False
    t, j = np.where(hit[: T - 1])
    ok = m.trad[t + 1, j] & (trig[t, j] / C[t - 1, j] - 1 < .29)
    t, j = t[ok], j[ok]
    rows.append({"규칙": "변동성 돌파 0.5, 다음 날 시가 매도", **m.stat(intraday(trig[t, j], O[t + 1, j], t + 1)),
                 "비용 전 평균": (O[t + 1, j] / trig[t, j] - 1).mean() * 100})
    # 새 얼굴: 거래대금 30위 안인데 앞선 20일 순위의 가운데 값이 200위 밖
    rk = np.argsort(np.argsort(-np.where(np.isfinite(A), A, -1), axis=1), axis=1) + 1
    med = np.full((T, N), np.nan, np.float32)
    for x in range(m.t0 - 1, T):
        med[x] = np.median(rk[x - 20: x], axis=0)
    new = (rk <= 30) & (med > 200) & (ret > 0) & m.trad
    for name, close, mask, ex in (("거래대금 새 얼굴, 채널 조건", True, m.alive, None), ("거래대금 새 얼굴, 채널 조건, −3% 첫날 매도", True, m.alive, ret <= -.03),
                                  ("거래대금 새 얼굴, 11년 다음 날 시가", False, m.every, None), ("거래대금 새 얼굴, 11년, −3% 첫날 매도", False, m.every, ret <= -.03)):
        tr = m.sim(new & mask, exit_c=ex, in_close=close, out_close=close, t0=m.ix("2022-03-01") if close else None,
                   t1=m.ix(CHANNEL_END) if close else None, lim=9. if close else .29)
        rows.append({"규칙": name, **m.stat(m.net(tr, CHANNEL_COST if close else None))})
    return pd.DataFrame(rows)


def random_rules(m: Market, count: int = 1000) -> pd.DataFrame:
    """과최적화 실험: 조건 2~4개를 무작위로 묶은 규칙을 앞 5년 반에서 고르고 뒤 5년 반에서 다시 잰다"""
    C, H, L, O, V, T, N = m.C, m.H, m.L, m.O, m.V, m.T, m.N
    liq = m.liquid & m.trad
    a, mid = m.t0, m.ix("2021-07-01")
    fwd = {}
    for h in (3, 5, 10, 20):
        n = T - 1 - h
        ok = m.trad[1: T - h] & (O[1: T - h] / C[:n] - 1 < .29)
        x = O[1 + h:]
        f = np.full((T, N), np.nan, np.float32)
        f[:n] = np.where(ok & np.isfinite(x), x / O[1: T - h] * (1 - .0032) / (1 + FEE + SLIP) - 1, np.nan)
        fwd[h] = f
    F = []
    for n in (5, 10, 20, 40, 60, 120, 200):
        q = C / m.sma("C", n) - 1
        F += [(f"{n}일선 위", q > 0), (f"{n}일선 아래", q < 0), (f"{n}일선보다 10% 위", q > .1), (f"{n}일선보다 10% 아래", q < -.1)]
    for n in (2, 5, 14):
        r = rsi(C, n)
        F += [(f"RSI{n}<{x}", r < x) for x in (10, 20, 30, 40)] + [(f"RSI{n}>{x}", r > x) for x in (60, 70, 80, 90)]
    vr = V / lag(m.sma("V", 20), 1)
    F += [(f"거래량 {x}배 이상", vr > x) for x in (1.5, 2, 3, 5)] + [(f"거래량 {x}배 이하", vr < x) for x in (.5, .7, 1)]
    for n in (5, 10, 20, 60, 120):
        F += [(f"{n}일 신고가", C > lag(m.hi(n), 1)), (f"{n}일 신저가", C < lag(m.lo(n), 1))]
    body = C / O - 1
    F += [("양봉", body > 0), ("음봉", body < 0), ("5% 양봉", body > .05), ("5% 음봉", body < -.05)]
    rng = np.random.default_rng(11)
    seen, rows = set(), []
    while len(rows) < count:
        k = int(rng.integers(2, 5))
        ids = tuple(sorted(rng.choice(len(F), k, replace=False)))
        h = int(rng.choice((3, 5, 10, 20)))
        if (ids, h) in seen:
            continue
        seen.add((ids, h))
        M = liq.copy()
        for i in ids:
            M &= F[i][1]
        x, y = fwd[h][a:mid][M[a:mid]], fwd[h][mid:][M[mid:]]
        x, y = x[np.isfinite(x)], y[np.isfinite(y)]
        if len(x) < 300 or len(y) < 300:
            continue
        rows.append({"규칙": " + ".join(F[i][0] for i in ids), "보유일": h, "앞 5년 반 평균": x.mean() * 100, "뒤 5년 반 평균": y.mean() * 100, "앞 거래": len(x), "뒤 거래": len(y)})
    return pd.DataFrame(rows).sort_values("앞 5년 반 평균", ascending=False, ignore_index=True)


def run(m: Market, draws: int) -> dict[str, pd.DataFrame]:
    with np.errstate(all="ignore"):
        R = rules(m)
        long, crowd = long_run(m, R, draws)
        return {"ch2_조건별_단계": steps(m, R), "ch2_11년_거래와_계좌": long, "ch2_하루신호수별": crowd,
                "ch2_상한가_변동성돌파_새얼굴": extras(m), "ch2_무작위규칙_1000개": random_rules(m)}
