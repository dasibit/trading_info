import numpy as np
from scipy.stats import norm, skew, kurtosis

def expected_max_sr(n_trials, sr_std):
    """우연만으로 N번 중 최고가 도달하는 샤프의 기댓값(일 단위)"""
    if n_trials < 2:
        return 0.0
    g = 0.5772156649
    return sr_std * ((1 - g) * norm.ppf(1 - 1 / n_trials)
                     + g * norm.ppf(1 - 1 / (n_trials * np.e)))

def deflated_sharpe(r, n_trials, sr_std):
    """DSR: 진짜 샤프가 '우연의 최고치'보다 클 확률(0~1)"""
    r = np.asarray(r, dtype=float)
    if r.size < 30 or r.std(ddof=1) == 0:
        raise ValueError("수익률이 너무 짧거나 변동이 없습니다")
    sr = r.mean() / r.std(ddof=1)
    sr0 = expected_max_sr(n_trials, sr_std)
    adj = 1 - skew(r) * sr + (kurtosis(r, fisher=False) - 1) / 4 * sr**2
    return norm.cdf((sr - sr0) * np.sqrt(r.size - 1) / np.sqrt(adj))

rng = np.random.default_rng(42)
trials = rng.normal(0, 0.01, size=(100, 252))      # 무작위 전략 100개, 1년
sr = trials.mean(1) / trials.std(1, ddof=1)
best = sr.argmax()
print("최고 연율 샤프:", round(sr[best] * 252**0.5, 2))                                   # 2.47
print("1번만 시도했다고 볼 때:", round(deflated_sharpe(trials[best], 1, sr.std(ddof=1)), 3))   # 0.993
print("100번 시도를 반영하면:", round(deflated_sharpe(trials[best], 100, sr.std(ddof=1)), 3))  # 0.334
