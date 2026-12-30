#!/usr/bin/env python3
"""국내 주식 전 종목 백테스트 실행기 (Python 3.10 이상)

  python run.py all                     내려받기 → 패널 → 점검 → 전체 시험
  python run.py run --only ch3          채널③만
  python run.py run --draws 30          계좌 추첨 횟수를 줄여 빠르게
  python run.py all --end 2026-12-28    함께 드린 결과표와 같은 기간으로
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

if sys.version_info < (3, 10):
    sys.exit("Python 3.10 이상이 필요합니다. 지금 버전: " + sys.version.split()[0])
try:
    import numba  # noqa: F401
    import numpy as np
    import pandas as pd
    import pyarrow  # noqa: F401
except ImportError as e:
    sys.exit(f"필요한 패키지가 없습니다: {e.name}\n먼저 설치하세요: python -m pip install -r requirements.txt")

from krx import ch1, ch2, ch3, data
from krx.data import DataError
from krx.market import Market

HERE = Path(__file__).resolve().parent
# 한국거래소가 발표한 코스피 연말 종가
KOSPI = {2015: 1961.31, 2016: 2026.46, 2017: 2467.49, 2018: 2041.04, 2019: 2197.67, 2020: 2873.47, 2021: 2977.65,
         2022: 2236.40, 2023: 2655.28, 2024: 2399.49, 2025: 4214.17}


def check(m: Market) -> bool:
    """1) 만든 지수가 실제 코스피와 맞는가  2) 매매 엔진이 따로 짠 순수 파이썬 계산과 같은가"""
    ok = True
    idx = m.index(1)
    print("  [1] 코스피 연수익: 계산 / 발표")
    for y in range(2016, 2026):
        a, b = np.where(m.year == y - 1)[0], np.where(m.year == y)[0]
        if len(a) == 0 or len(b) == 0 or (y == m.year[-1] and m.dates[-1] < np.datetime64(f"{y}-12-27")):
            continue
        got, real = (idx[b[-1]] / idx[a[-1]] - 1) * 100, (KOSPI[y] / KOSPI[y - 1] - 1) * 100
        bad = abs(got - real) > 0.6
        ok &= not bad
        print(f"      {y}  {got:+6.1f}% / {real:+6.1f}%{'   ← 차이가 큽니다' if bad else ''}")

    from krx.indicators import rsi
    r14 = rsi(m.C, 14)
    entry = (r14 < 30) & m.liquid
    fast = m.sim(entry, sp=.04, tp=.08, hold=40, stop_close=False)
    pick = np.random.default_rng(1).choice(np.unique(fast[:, 0].astype(int)), 40, replace=False)
    slow = [x for j in pick for x in _plain(m, entry, int(j))]
    fast = fast[np.isin(fast[:, 0].astype(int), pick)]
    a = sorted((int(x[0]), int(x[2]), int(x[3]), round(float(x[5] / x[4]), 5)) for x in fast)
    same = a == sorted(slow)
    ok &= same
    print(f"  [2] 엔진 대조: 40종목 {len(a):,}개 거래가 순수 파이썬 계산과 {'모두 같습니다' if same else '다릅니다'}")
    return ok


def _plain(m: Market, entry, j: int) -> list[tuple]:
    """RSI(14) 규칙을 numba 없이 다시 계산 (손절 4%, 익절 8%, 40거래일)"""
    out, t = [], m.t0
    O, H, L, C = (getattr(m, k)[:, j].astype(float) for k in "OHLC")
    trad, last = m.trad[:, j], int(m.last[j])
    while t < last:
        ti = t + 1
        if not entry[t, j] or not trad[ti] or O[ti] / C[t] - 1 >= .29:
            t += 1
            continue
        buy = O[ti]
        stop, goal, held, u, sell, due = buy * .96, buy * 1.08, 0, ti, None, False
        while u <= last:
            if trad[u]:
                locked = H[u] == L[u] and C[u] / C[u - 1] - 1 <= -.29
                if locked:
                    held += 1
                elif due:
                    sell = O[u]
                elif L[u] <= stop:
                    sell = min(O[u], stop) if u > ti else stop
                elif H[u] >= goal:
                    sell = max(O[u], goal) if u > ti else goal
                else:
                    held += 1
                    due = held >= 40
                if sell is not None:
                    break
            u += 1
        if sell is None:
            u, sell = last, C[last]
        out.append((j, ti, u, round(sell / buy, 5)))
        t = max(u, t + 1)
    return out


def save(tables: dict[str, pd.DataFrame], out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    for name, df in tables.items():
        path = out / f"{name}.csv"
        try:
            df.to_csv(path, index=False, encoding="utf-8-sig", float_format="%.3f")     # 엑셀에서 한글이 깨지지 않게
        except PermissionError:
            raise DataError(f"{path.name}이 다른 프로그램에서 열려 있습니다. 닫고 다시 실행하세요.") from None
        print(f"      {path.name}  ({len(df)}줄)")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("step", choices=["all", "download", "build", "check", "run"], help="실행할 단계")
    ap.add_argument("--only", nargs="+", choices=["ch1", "ch2", "ch3"], default=["ch1", "ch2", "ch3"], help="시험할 채널")
    ap.add_argument("--draws", type=int, default=200, help="계좌 추첨 횟수 (기본 200)")
    ap.add_argument("--end", help="이 날까지만 사용, 예: 2026-12-28")
    ap.add_argument("--no-refresh", action="store_true", help="올해 자료를 다시 받지 않음")
    ap.add_argument("--data", type=Path, default=HERE / "data", help="내려받은 자료 폴더")
    ap.add_argument("--panel", type=Path, default=HERE / "panel", help="패널 폴더")
    ap.add_argument("--out", type=Path, default=HERE / "results", help="결과 폴더")
    a = ap.parse_args()
    if a.draws < 1:
        ap.error("--draws는 1 이상이어야 합니다")
    try:
        if a.end:
            np.datetime64(a.end, "D")
        if a.step in ("all", "download"):
            print("[1/4] 자료 내려받기")
            data.download(a.data, refresh=not a.no_refresh)
        if a.step in ("all", "build"):
            print("[2/4] 수정주가 패널 만들기")
            data.build(a.data, a.panel, end=a.end)
        if a.step in ("all", "check", "run"):
            m = Market(a.panel)
            print(f"자료 {m.dates[0]} ~ {m.dates[-1]}, 매매 {m.dates[m.t0]}부터, 종목 {m.N:,}개 (사라진 종목 {(~m.alive).sum():,}개)")
        if a.step in ("all", "check"):
            print("[3/4] 점검")
            if not check(m):
                print("점검에서 차이가 나왔습니다. 결과를 쓰기 전에 자료를 확인하세요.")
                return 1
        if a.step in ("all", "run"):
            print("[4/4] 시험")
            for name, mod in (("ch1", ch1), ("ch2", ch2), ("ch3", ch3)):
                if name in a.only:
                    s = time.time()
                    print(f"  {name} 계산 중…")
                    save(mod.run(m, a.draws), a.out)
                    m.clear()
                    print(f"      {time.time() - s:.0f}초")
            print(f"결과: {a.out}")
    except (DataError, ValueError) as e:
        print(f"오류: {e}", file=sys.stderr)
        return 1
    except MemoryError:
        print("오류: 메모리가 부족합니다. 8GB 이상에서 --only로 채널을 나눠 실행해 보세요.", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\n중단했습니다.", file=sys.stderr)
        return 130
    return 0


if __name__ == "__main__":
    sys.exit(main())
