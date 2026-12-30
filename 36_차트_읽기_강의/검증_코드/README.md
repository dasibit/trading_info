# 검증 코드

차트 신호 38개를 코스피와 코스닥 전 종목에서 세고, 그 결과와 실제 시세로 슬라이드 그림까지 그리는 코드입니다. Python 3.13, NumPy 2.5, pandas 3.0, Numba 0.68에서 돌렸습니다. 메모리 8GB 컴퓨터에서 3분쯤 걸리고, 계산하면서 `data/`에 850MB가 생깁니다.

## 준비

```bash
pip install -r requirements.txt
git clone --depth 1 https://github.com/FinanceData/marcap krx/marcap
git clone --depth 1 https://github.com/FinanceData/fdr_krx_data_cache krx/fdr_krx_data_cache
```

두 저장소는 날마다 바뀝니다. 새로 받으면 마지막 날짜가 달라져 숫자도 조금 달라집니다. 슬라이드 그림을 그리는 `s0.py`와 `s6.py`는 2026년 12월 29일 시세에 맞춰 두어서, 날짜가 다르면 멈춥니다.

## 실행

```bash
KRX=krx ./run_all.sh
```

| 순서 | 파일 | 하는 일 | 결과 |
|---|---|---|---|
| 1 | `src/prep.py` | 시세를 종목별로 정리하고 수정주가를 만듦 | `data/panel.parquet` |
| 2 | `src/signals.py` | 신호 38개와 보조지표, 이후 수익률 | `data/sig.npz` |
| 3 | `src/evalsig.py` | 신호별 성적과 t값 | `out/signals.csv` |
| 4 | `src/cond.py` | 자리, 시장, 회사 크기로 나눈 성적 | `out/cond.json` |
| 5 | `src/level.py` | 지지와 저항의 거리별 시험, 모양의 목표가 | `out/level.json` |
| 6 | `src/more.py` | 변동폭의 지속, 되돌림, 갭, 손절 폭, 당일 종가 기준 | `out/more.json` |
| 7 | `src/robust.py` | 조건을 바꾼 지지선 시험, 코스피 200일선 | `out/robust.json` |
| 8 | `src/check.py` | 원자료에서 다른 방식으로 다시 세어 비교 | 화면 출력 |
| 9 | `src/s0.py`~`s7.py` | 슬라이드 50장을 `../슬라이드_원본/`에 씀 | HTML |

## `out/signals.csv`의 열

- `20일차이`: 다음 날 시가에 사서 20거래일 뒤 종가까지의 수익률에서 같은 날 대상 종목 평균을 뺀 값(%포인트)
- `t20`: 월별 평균으로 구한 t값(뉴이-웨스트, 시차 1)
- `오른비율`, `같은날`: 신호 종목과 같은 날 전체 종목이 오른 비율(%)
- `이긴비율`, `이긴기준`: 같은 날 평균을 이긴 비율(%)
- `15~20`, `21~26`: 2015~2020년과 2021~2026년으로 나눈 `20일차이`
- `원수익`: 평균을 빼지 않은 수익률(%)
