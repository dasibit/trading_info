import numpy as np
import pandas as pd

def zscore_ok(x):
    """날짜 t의 횡단면만 사용"""
    return x.sub(x.mean(axis=1), axis=0).div(x.std(axis=1), axis=0)

def zscore_leaky(x):
    """전체 기간 평균과 표준편차 사용: 미래가 섞임"""
    return (x - x.mean()) / x.std()

def is_point_in_time(func, x, t):
    """t 이후를 망가뜨려도 t까지의 값이 그대로인지 확인"""
    if not 0 <= t < len(x) - 1:
        raise ValueError("t 뒤에 최소 한 행이 있어야 합니다")
    mutated = x.copy()
    mutated.iloc[t + 1:] = 1e6 * np.random.default_rng(1).normal(size=mutated.iloc[t + 1:].shape)
    return np.allclose(func(x).iloc[:t + 1], func(mutated).iloc[:t + 1], equal_nan=True)

x = pd.DataFrame(np.random.default_rng(0).normal(size=(250, 50)))
print("횡단면 z점수:", is_point_in_time(zscore_ok, x, 200))        # True
print("전체 기간 z점수:", is_point_in_time(zscore_leaky, x, 200))  # False
