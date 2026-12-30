"""패널을 불러와 지표·비용·통계·계좌 계산을 한곳에 모은 클래스"""
from __future__ import annotations

from pathlib import Path

import numpy as np

from . import engine as eng
from . import indicators as ind
from .data import DataError

FEE = 0.00015                                  # 증권사 수수료(한쪽)
SLIP = 0.001                                   # 호가 차이·미끄러짐(한쪽) 가정
# 매도할 때 내는 세금(증권거래세+농어촌특별세, %). 코스피와 코스닥 합계가 같다.
TAX = {2014: .30, 2015: .30, 2016: .30, 2017: .30, 2018: .30, 2019: .25, 2020: .25, 2021: .23, 2022: .23,
       2023: .20, 2024: .18, 2025: .15, 2026: .20}
CHANNEL_COST = 0.0023                          # 채널② 영상이 쓰는 왕복 비용
CAP = 3_000_000


class Market:
    def __init__(self, panel_dir: Path, start: str = "2016-01-04"):
        meta = panel_dir / "meta.npz"
        if not meta.exists():
            raise DataError(f"{panel_dir}에 패널이 없습니다. 먼저 build를 실행하세요.")
        m = np.load(meta)
        self.dates, self.codes, self.names, self.last = m["dates"], m["codes"], m["names"], m["last"].astype(np.int64)
        for k in ("O", "H", "L", "C", "V", "A", "M", "rawC", "trad", "ret", "mk"):
            setattr(self, k, np.load(panel_dir / f"{k}.npy"))
        self.T, self.N = self.C.shape
        self.year = self.dates.astype("datetime64[Y]").astype(int) + 1970
        self.nan = np.full((self.T, self.N), np.nan, np.float32)
        self.no = np.zeros((self.T, self.N), bool)
        self.one = np.ones((self.T, self.N), np.float32)
        self.every = np.ones(self.N, bool)
        self.alive = self.last == self.T - 1                     # 지금도 상장된 종목
        self.t0 = self.ix(start)
        if self.t0 < 260:
            raise DataError("매매 시작일 앞에 적어도 1년 치 자료가 필요합니다.")
        self.tax = self._tax()
        self._cache: dict = {}
        self.liquid = (self.sma("A", 20) >= 1e9) & (self.rawC >= 1000)   # 20일 평균 거래대금 10억, 주가 1,000원
        order = np.argsort(-np.where(np.isfinite(self.M), self.M, -1), axis=1)
        self.rank = np.argsort(order, axis=1)                    # 그날의 시가총액 순위(0부터)

    # ---------- 도우미 ----------
    def ix(self, day: str) -> int:
        return int(np.searchsorted(self.dates, np.datetime64(day)))

    def _tax(self) -> np.ndarray:
        latest = max(TAX)
        t = np.array([TAX.get(int(y), TAX[latest]) for y in self.year]) / 100
        t[self.dates < np.datetime64("2019-06-03")] = 0.30 / 100          # 2019년 5월 30일 인하는 6월 3일 결제분부터
        return t

    def _get(self, key, fn):
        if key not in self._cache:
            with np.errstate(all="ignore"):
                self._cache[key] = fn()
        return self._cache[key]

    def clear(self) -> None:
        self._cache.clear()

    def sma(self, name: str, n: int):
        return self._get((name, "sma", n), lambda: ind.roll_mean(getattr(self, name), n))

    def hi(self, n: int, name: str = "H"):
        return self._get((name, "max", n), lambda: ind.roll_max(getattr(self, name), n))

    def lo(self, n: int, name: str = "L"):
        return self._get((name, "min", n), lambda: ind.roll_min(getattr(self, name), n))

    def pct_b(self):
        """볼린저 밴드(20일, 2배) 안의 위치. 0이면 아래선, 1이면 위선"""
        def f():
            m = self.sma("C", 20)
            sd = np.sqrt(np.maximum(ind.roll_mean(self.C ** 2, 20) - m ** 2, 0))
            return (self.C - (m - 2 * sd)) / (4 * sd)
        return self._get("pct_b", f)

    def band(self, level: float) -> np.ndarray:
        return np.nan_to_num(self.pct_b() - level, nan=1).astype(np.float32)

    def crossed(self, n: int) -> np.ndarray:
        """종가가 앞선 n일 고가를 처음 넘은 날"""
        h = self.hi(n)
        return (self.C > ind.lag(h, 1)) & ~(ind.lag(self.C, 1) > ind.lag(h, 2))

    # ---------- 매매 ----------
    def sim(self, entry, exit_c=None, stop=None, target=None, sp=0.0, tp=0.0, tr=0.0, hold=20, in_close=False,
            out_close=False, stop_close=True, exit_p=None, t0=None, t1=None, lim=eng.LIMIT):
        return eng.simulate(self.O, self.H, self.L, self.C, self.trad, self.last, entry,
                            self.no if exit_c is None else exit_c, self.no if exit_p is None else exit_p,
                            self.nan if stop is None else stop.astype(np.float32),
                            self.nan if target is None else target.astype(np.float32),
                            sp, tp, tr, hold, in_close, out_close, stop_close,
                            self.t0 if t0 is None else t0, self.T if t1 is None else t1, CAP, lim)

    def trail(self, entry, pct=0.0, nlow=0, band=None, hold=250, t0=None, t1=None):
        return eng.trail_sim(self.O, self.H, self.L, self.C, self.trad, self.last, entry, pct, hold,
                             self.t0 if t0 is None else t0, self.T if t1 is None else t1, nlow,
                             self.one if band is None else band, CAP)

    # ---------- 비용과 통계 ----------
    def net(self, tr: np.ndarray, flat: float | None = None) -> np.ndarray:
        """거래별 순수익률. flat을 주면 왕복 비용을 그 값으로 고정"""
        g = tr[:, 5] / tr[:, 4]
        if flat is not None:
            return g - 1 - flat
        return g * (1 - self.tax[tr[:, 3].astype(int)] - FEE - SLIP) / (1 + FEE + SLIP) - 1

    @staticmethod
    def stat(r: np.ndarray) -> dict:
        """거래 통계(%). 상위 5%를 뺀 평균은 큰 이익 몇 번에 기대는지 보는 값"""
        n = len(r)
        if n == 0:
            return {"거래": 0}
        w = r > 0
        s = np.sort(r)
        aw = r[w].mean() * 100 if w.any() else 0.0
        al = r[~w].mean() * 100 if (~w).any() else 0.0
        return {"거래": n, "승률": w.mean() * 100, "평균이익": aw, "평균손실": al, "한번평균": r.mean() * 100,
                "중간값": np.median(r) * 100, "상위5%제외평균": s[: n - int(n * .05)].mean() * 100,
                "최저": s[0] * 100, "최고": s[-1] * 100}

    def row(self, tr: np.ndarray, r: np.ndarray | None = None) -> dict:
        """한 전략의 결과표 한 줄: 전체, 규모·시장별, 보유일, 연도별"""
        r = self.net(tr) if r is None else r
        out = self.stat(r)
        if len(r) == 0:
            return out
        t, j = tr[:, 1].astype(int), tr[:, 0].astype(int)
        big, ks = self.rank[t, j] < 300, self.mk[t, j] == 1
        for name, m in (("시총300안", big), ("시총300밖", ~big), ("코스피", ks), ("코스닥", ~ks)):
            out[f"한번평균_{name}"] = r[m].mean() * 100 if m.any() else np.nan
        out["보유거래일"] = float((tr[:, 3] - tr[:, 2]).mean())
        for y in np.unique(self.year[self.t0:]):
            m = self.year[t] == y
            out[f"{y}년"] = r[m].mean() * 100 if m.any() else np.nan
        return out

    # ---------- 계좌 ----------
    def account(self, tr: np.ndarray, slots: int = 10, seed: int = 0, at_open: bool = True):
        """같은 날 신호가 자리보다 많으면 추첨. at_open=False면 청산이 장중 가격(손절·목표)"""
        ti, to, j = (tr[:, c].astype(np.int64) for c in (2, 3, 0))
        order = np.lexsort((-np.random.default_rng(seed).random(len(tr)), ti)).astype(np.int64)
        opened = np.full(len(tr), at_open) & (tr[:, 6] != 5)
        return eng.run_port(self.C, ti, to, j, tr[:, 4], tr[:, 5], opened, FEE + SLIP,
                            self.tax[to] + FEE + SLIP, order, self.t0, slots)

    def perf(self, eq: np.ndarray) -> dict:
        e = eq[self.t0 - 1:].copy()
        e[0] = 1.0
        years = (self.dates[-1] - self.dates[self.t0]).astype(int) / 365.25
        dd = e / np.maximum.accumulate(e) - 1
        r = np.diff(e) / e[:-1]
        y = self.year[self.t0:]
        return {"연수익": (e[-1] ** (1 / years) - 1) * 100, "최대낙폭": dd.min() * 100, "누적": (e[-1] - 1) * 100,
                "연도별": {int(k): float((np.prod(1 + r[y == k]) - 1) * 100) for k in np.unique(y)}}

    def draws(self, tr: np.ndarray, n: int, slots: int = 10, at_open: bool = True) -> dict:
        """추첨을 n번 되풀이한 계좌 성적의 10%·50%·90% 값"""
        R, Y = [], []
        for s in range(n):
            eq, taken, inv = self.account(tr, slots, s, at_open)
            p = self.perf(eq)
            R.append((p["연수익"], p["최대낙폭"], p["누적"], inv[self.t0:].mean() * 100, taken.sum()))
            Y.append(list(p["연도별"].values()))
        q = np.percentile(np.array(R), [10, 50, 90], axis=0)
        med = np.median(np.array(Y), axis=0)
        out = {"계좌연수익_하위10%": q[0, 0], "계좌연수익_중간": q[1, 0], "계좌연수익_상위10%": q[2, 0],
               "계좌최대낙폭_중간": q[1, 1], "평균투자비중": q[1, 3], "산거래수_중간": q[1, 4]}
        out.update({f"계좌_{y}년": v for y, v in zip(p["연도별"], med)})
        return out

    def index(self, market: int) -> np.ndarray:
        """시가총액 가중 지수(1 코스피, 2 코스닥). 우선주 제외, 배당 미포함"""
        M = self.M
        w = np.where((self.mk[:-1] == market) & np.isfinite(M[:-1]), M[:-1], 0)
        r = np.where(np.isfinite(self.ret[1:]), self.ret[1:], 0)
        return np.cumprod(np.r_[1.0, 1 + (w * r).sum(1) / w.sum(1)])
