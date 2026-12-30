#!/usr/bin/env python3
"""내 규칙 시험하기: 아래 entry와 exit만 바꾸면 됩니다. (먼저 python run.py all 또는 build를 한 번 실행)"""
import sys
from pathlib import Path

import numpy as np

from krx.data import DataError
from krx.market import Market

try:
    m = Market(Path(__file__).resolve().parent / "panel")
except DataError as e:
    sys.exit(f"오류: {e}")

with np.errstate(all="ignore"):
    # 사는 조건: 시가총액 300위 안, 정배열, 종가가 20일 고가를 처음 넘음 → 다음 날 시가 매수
    aligned = (m.sma("C", 5) > m.sma("C", 20)) & (m.sma("C", 20) > m.sma("C", 60))
    entry = (m.rank < 300) & m.liquid & aligned & m.crossed(20)

    # 파는 조건: 종가가 앞선 5일 저가 아래로 내려가면 다음 날 시가 매도 (최대 250거래일)
    trades = m.trail(entry, nlow=5, hold=250)

if len(trades) == 0:
    sys.exit("조건에 맞는 거래가 없습니다.")
for k, v in m.stat(m.net(trades)).items():
    print(f"{k:>12}  {v:10,.2f}")
d = m.draws(trades, 100)
print(f"\n10종목 계좌, 추첨 100번: 연수익 중간 {d['계좌연수익_중간']:+.1f}% "
      f"(하위 10% {d['계좌연수익_하위10%']:+.1f}%, 상위 10% {d['계좌연수익_상위10%']:+.1f}%), 최대 낙폭 {d['계좌최대낙폭_중간']:.0f}%")
ks = m.index(1)
base = np.ones(m.T)
base[m.t0 - 1:] = ks[m.t0 - 1:] / ks[m.t0 - 1]
print(f"같은 기간 코스피: 연 {m.perf(base)['연수익']:+.1f}%, 최대 낙폭 {m.perf(base)['최대낙폭']:.0f}%")
