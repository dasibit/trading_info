# Kronos × 업비트 벤치마크

15분·4시간·일봉에서 Kronos가 단순 기준선보다 나은지 확인합니다. 시세 조회만 하며 API 키와 주문 기능은 없습니다.

## 실행 (macOS, Python 3.10 이상)

파일을 모두 한 폴더에 두고 그 폴더에서 실행합니다.

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install torch numpy pandas scipy arch requests einops huggingface_hub safetensors tqdm

git clone https://github.com/shiyu-coder/Kronos
git -C Kronos checkout 67b630e
git -C Kronos apply ../kronos_fixes.patch

python kronos_upbit_bench.py selftest --kronos ./Kronos   # 다운로드 없이 점검
python kronos_upbit_bench.py fetch                        # 업비트 캔들 저장
python kronos_upbit_bench.py run --kronos ./Kronos --max-origins 20 --out results_quick
python kronos_upbit_bench.py run --kronos ./Kronos        # 본 실행
```

첫 `run`에서 HuggingFace의 Kronos-small과 토크나이저(합계 약 115MB)를 내려받습니다.
MPS에서 오류가 나면 `--device cpu`를 붙이세요. 결과는 `results/report.md`에 저장됩니다.

## 다종목 포트폴리오 백테스트

`kronos_upbit_backtest.py`를 `kronos_upbit_bench.py`와 같은 폴더에 둡니다. `matplotlib`이 추가로 필요합니다.

```bash
pip install matplotlib
python kronos_upbit_backtest.py selftest
python kronos_upbit_backtest.py fetch                                   # KRW 마켓 전체 수집
python kronos_upbit_backtest.py run --kronos ./Kronos --intervals 1d,4h
python kronos_upbit_backtest.py run --kronos ./Kronos --intervals 15m --out backtest_15m
```

- 매 시점 직전 30일 거래대금 상위 20개 코인을 다시 뽑습니다(스테이블코인 제외). 미래의 순위는 쓰지 않습니다.
- 예측 수익률이 왕복 비용 0.20%보다 큰 코인 중 상위 5개를 20%씩 사고, 빈자리는 현금으로 둡니다.
- 신호는 직전 봉 종가까지로 만들고, 체결은 다음 봉 시가로 계산합니다.
- 기본 구간은 1d·4h가 2024-07-01부터, 15m은 최근 180일입니다. `--start`로 바꿀 수 있습니다.
- 중간에 멈춰도 같은 명령을 다시 실행하면 이어서 계산합니다.
- 통과 기준: 총수익이 양수, 샤프가 균등 보유와 BTC 보유보다 높음, 무작위 포트폴리오 2,000개 대비 보정 p < 0.05, 리밸런싱 60회 이상.
- 결과: `report.md`, `equity_*.png`, `coins_*.csv`(코인별), `summary.json`.

상장폐지된 코인은 조회되지 않아 결과가 실제보다 좋게 나올 수 있습니다. 호가 공백과 대량 주문의 가격 충격은 반영하지 않습니다.

## 벤치마크 설정

| 봉 | 입력 | 예측 구간 |
|---|---|---|
| 15m | 160봉 | 32봉 (8시간) |
| 4h | 90봉 | 18봉 (3일) |
| 1d | 40봉 | 12봉 (12일) |

- 입력과 예측 길이, 온도, top-p는 Kronos 논문의 평가 설정입니다. 변동성 샘플 수만 1개에서 10개로 늘렸습니다.
- 테스트 구간은 사전학습 데이터가 끝난 뒤인 2024-07-01부터입니다.
- 예측 구간끼리 겹치지 않습니다. 시점은 봉마다 최대 250개, 마켓은 10개입니다.
- 체결이 없어 빠진 봉은 직전 종가와 거래량 0으로 채우고, 채운 봉이 5%를 넘는 구간은 제외합니다.
- 왕복 비용은 0.20%입니다(수수료 0.05% × 2, 슬리피지 가정 0.05% × 2). `--cost`로 바꿀 수 있습니다.

## 통과 기준 (결과를 보기 전에 고정)

| 항목 | 기준 |
|---|---|
| 가격 | 마지막 가격 유지(naive)보다 MAE가 낮고 보정 p < 0.05 |
| 매매 | 비용을 뺀 거래당 수익이 양수이고, 진입 시점을 섞은 결과보다 나으며 보정 p < 0.05 |
| 변동성 | GARCH(1,1)보다 QLIKE가 낮고 보정 p < 0.05 |

## 해석할 때 주의

- 마켓 10개는 지금도 상장된 주요 코인이라 생존 편향이 있습니다. 항상 매수 수치와 함께 보세요.
- 일봉은 시점이 약 75개라 작은 차이는 잡아내지 못합니다.
- 매매 결과는 표본 시점별 거래 평균이며, 연속 운용한 수익률이 아닙니다.
- 불통과한 뒤 설정을 바꿔 여러 번 돌리면 우연히 통과할 수 있습니다. 설정은 2024년 7월 이전 구간에서만 고르세요.

## 패치 내용

1. 추론 때 s2 토큰의 RoPE 위치를 학습 때와 맞춤 (`model/module.py`)
2. 검증 손실 계산에서 미래 토큰이 보이던 문제 수정 (`model/module.py`)
3. CSV 파인튜닝 정규화에 미래 구간이 들어가던 문제 수정 (`finetune_csv/finetune_base_model.py`)

1번은 모델 출력을 바꾸므로 저장소의 회귀 테스트 기대값과 달라질 수 있습니다.
벤치마크는 두 위치 방식을 2024년 7월 이전 데이터로 비교해 맞는 쪽을 자동으로 씁니다.
