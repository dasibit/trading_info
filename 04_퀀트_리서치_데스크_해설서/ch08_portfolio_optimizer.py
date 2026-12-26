import cvxpy as cp
import numpy as np
from sklearn.covariance import LedoitWolf

def solve_book(alpha, returns, beta, sector, w_prev, lam=5.0, gamma=0.001,
               name_cap=0.03, sector_cap=0.15, gross_cap=1.0, vol_target=0.10):
    n = len(alpha)
    sigma = LedoitWolf().fit(returns).covariance_ * 252          # 연율 공분산
    root = np.linalg.cholesky(sigma + 1e-10 * np.eye(n))
    w = cp.Variable(n)
    risk = cp.sum_squares(root.T @ w)
    goal = cp.Maximize(alpha @ w - lam * risk - gamma * cp.norm1(w - w_prev))
    cons = [cp.sum(w) == 0, cp.abs(beta @ w) <= 0.02,            # 달러·베타 중립
            cp.abs(w) <= name_cap, cp.norm1(w) <= gross_cap,
            cp.norm(root.T @ w) <= vol_target]                   # 변동성도 제약으로
    for s in np.unique(sector):
        cons.append(cp.norm1(w[sector == s]) <= sector_cap)
    prob = cp.Problem(goal, cons)
    prob.solve()
    if prob.status != cp.OPTIMAL:
        raise RuntimeError(f"해를 구하지 못했습니다: {prob.status}")
    return w.value, float(np.sqrt(w.value @ sigma @ w.value))

rng = np.random.default_rng(7)
n, days = 100, 500
beta, sector = rng.normal(1, 0.2, n), np.arange(n) % 10
returns = rng.normal(0, 0.01, (days, 1)) * beta + rng.normal(0, 0.015, (days, n))
alpha = rng.normal(0, 0.05, n)                                   # 연율 기대수익 예시
w, vol = solve_book(alpha, returns, beta, sector, np.zeros(n))
print(f"최대 비중 {np.abs(w).max():.3f}, 변동성 {vol:.3f}")        # 0.030, 0.037
print(f"10%로 확대하면 최대 비중 {np.abs(w).max() * 0.10 / vol:.3f}")  # 0.082
