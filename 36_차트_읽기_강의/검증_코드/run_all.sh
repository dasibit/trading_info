#!/usr/bin/env bash
# 시세 정리 → 신호 계산 → 시험 → 검산 → 슬라이드 그림까지 한 번에 돌린다. 메모리 8GB 컴퓨터에서 3분쯤 걸린다.
set -euo pipefail
cd "$(dirname "$0")"
export KRX="${KRX:-krx}"
for f in prep signals evalsig cond level more robust check; do echo "== $f"; python3 "src/$f.py" | tee "out/$f.log"; done
for i in 0 1 2 3 4 5 6 7; do python3 "src/s$i.py" > /dev/null; done
echo "끝"
