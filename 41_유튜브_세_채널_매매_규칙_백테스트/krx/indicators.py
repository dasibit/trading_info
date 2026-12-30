"""이동평균, RSI 같은 지표. 모두 날짜×종목 행렬을 받아 같은 크기로 돌려준다."""
import numpy as np
from numba import njit


def lag(x: np.ndarray, k: int) -> np.ndarray:
    """k일 전 값"""
    if k == 0:
        return x
    r = np.zeros_like(x) if x.dtype == bool else np.full_like(x, np.nan)
    r[k:] = x[:-k]
    return r


@njit(cache=True)
def roll_max(X, n):
    T, N = X.shape
    R = np.full((T, N), np.nan, np.float32)
    for j in range(N):
        for t in range(n - 1, T):
            m = -1e30
            ok = True
            for s in range(t - n + 1, t + 1):
                v = X[s, j]
                if not (v == v):
                    ok = False
                    break
                if v > m:
                    m = v
            if ok:
                R[t, j] = m
    return R


@njit(cache=True)
def roll_min(X, n):
    T, N = X.shape
    R = np.full((T, N), np.nan, np.float32)
    for j in range(N):
        for t in range(n - 1, T):
            m = 1e30
            ok = True
            for s in range(t - n + 1, t + 1):
                v = X[s, j]
                if not (v == v):
                    ok = False
                    break
                if v < m:
                    m = v
            if ok:
                R[t, j] = m
    return R


@njit(cache=True)
def roll_mean(X, n):
    T, N = X.shape
    R = np.full((T, N), np.nan, np.float32)
    for j in range(N):
        s = 0.0
        c = 0
        for t in range(T):
            v = X[t, j]
            if v == v:
                s += v
                c += 1
            else:
                s = 0.0
                c = 0
                continue
            if c > n:
                s -= X[t - n, j]
                c = n
            if c == n:
                R[t, j] = s / n
    return R


@njit(cache=True)
def rsi(C, n):
    """와일더 방식 RSI"""
    T, N = C.shape
    R = np.full((T, N), np.nan, np.float32)
    for j in range(N):
        g = 0.0
        l = 0.0
        c = 0
        for t in range(1, T):
            a = C[t - 1, j]
            b = C[t, j]
            if not (a == a) or not (b == b):
                c = 0
                g = 0.0
                l = 0.0
                continue
            d = b - a
            u = d if d > 0 else 0.0
            w = -d if d < 0 else 0.0
            c += 1
            if c <= n:
                g += u / n
                l += w / n
            else:
                g = (g * (n - 1) + u) / n
                l = (l * (n - 1) + w) / n
            if c >= n:
                R[t, j] = 100.0 if l == 0 else 100 - 100 / (1 + g / l)
    return R


@njit(cache=True)
def ema(X, n):
    T, N = X.shape
    R = np.full((T, N), np.nan, np.float32)
    a = 2.0 / (n + 1)
    for j in range(N):
        e = np.nan
        c = 0
        for t in range(T):
            v = X[t, j]
            if not (v == v):
                e = np.nan
                c = 0
                continue
            e = v if not (e == e) else e + a * (v - e)
            c += 1
            if c >= n:
                R[t, j] = e
    return R


@njit(cache=True)
def atr(H, L, C, n):
    """하루 평균 움직임 (와일더)"""
    T, N = C.shape
    R = np.full((T, N), np.nan, np.float32)
    for j in range(N):
        a = 0.0
        c = 0
        for t in range(1, T):
            p = C[t - 1, j]
            if not (p == p) or not (H[t, j] == H[t, j]):
                c = 0
                a = 0.0
                continue
            tr = max(H[t, j] - L[t, j], abs(H[t, j] - p), abs(L[t, j] - p))
            c += 1
            if c <= n:
                a += tr / n
            else:
                a = (a * (n - 1) + tr) / n
            if c >= n:
                R[t, j] = a
    return R


@njit(cache=True)
def pivots(X, k, high):
    """좌우 k일보다 높은(낮은) 전환점. k일이 지나야 확정되므로 쓸 때는 t-k를 본다."""
    T, N = X.shape
    P = np.zeros((T, N), np.bool_)
    for j in range(N):
        for t in range(k, T - k):
            v = X[t, j]
            if not (v == v):
                continue
            ok = True
            for s in range(1, k + 1):
                x, y = X[t - s, j], X[t + s, j]
                if not (x == x) or not (y == y):
                    ok = False
                    break
                if high and (x > v or y >= v):
                    ok = False
                    break
                if (not high) and (x < v or y <= v):
                    ok = False
                    break
            P[t, j] = ok
    return P
