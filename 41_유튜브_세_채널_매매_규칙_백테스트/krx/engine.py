"""매매 시뮬레이터 (numba)

공통 약속
- 신호는 그날 종가로 확정하고 다음 날 시가에 산다. in_close=True면 신호일 종가에 산다.
- 전날 종가보다 29% 이상 오른 값(상한가)으로는 사지 못한다고 본다.
- 하한가에 잠긴 날(고가=저가, -29% 이하)과 거래정지일에는 팔지 못한다.
- 한 종목을 들고 있는 동안에는 같은 종목의 새 신호를 무시한다.
- 상장폐지되면 마지막 거래일 종가(대개 정리매매)로 끝난다.

돌려주는 표의 열: 0 종목, 1 신호일, 2 진입일, 3 청산일, 4 진입가, 5 청산가, 6 이유, 7 손절가 또는 보유일
이유: 1 손절·추적손절, 2 목표가, 3 조건, 4 기간, 5 상장폐지·자료 끝
"""
import numpy as np
from numba import njit

LIMIT = 0.29


@njit(cache=True)
def _locked(H, L, C, u, j):
    """하한가에 잠겨 팔 수 없는 날"""
    return H[u, j] == L[u, j] and C[u - 1, j] > 0 and C[u, j] / C[u - 1, j] - 1 <= -0.29


@njit(cache=True)
def simulate(O, H, L, C, trad, last, entry, exit_c, exit_p, stop0, tgt0, stop_pct, tgt_pct, tgt_R, maxhold,
             in_close, out_close, stop_close, t0, t1, cap, lim=0.29):
    """기본 시뮬레이터

    exit_c     조건 청산, exit_p 수익 중일 때만 쓰는 조건 청산
    stop0,tgt0 손절가·목표가 행렬(없으면 nan), stop_pct·tgt_pct 비율, tgt_R 손절폭의 몇 배
    stop_close True=종가가 손절가 아래면 매도, False=장중에 닿으면 바로 매도
    out_close  True=조건이 뜬 날 종가 매도, False=다음 날 시가 매도
    lim        9를 주면 상한가 매수 제한을 끈다 (채널 방식 재현용)
    """
    T, N = C.shape
    out = np.empty((cap, 8))
    k = 0
    for j in range(N):
        t = t0
        lt = last[j]
        while t < t1 and t < lt:
            if not entry[t, j]:
                t += 1
                continue
            if in_close:
                ti = t
                pi = C[t, j]
                if (not trad[t, j]) or (t > 0 and C[t - 1, j] > 0 and C[t, j] / C[t - 1, j] - 1 >= lim):
                    t += 1
                    continue
            else:
                ti = t + 1
                if ti >= T or not trad[ti, j]:
                    t += 1
                    continue
                pi = O[ti, j]
                if C[t, j] > 0 and pi / C[t, j] - 1 >= lim:
                    t += 1
                    continue
            if not (pi > 0):
                t += 1
                continue
            st = stop0[t, j]
            if stop_pct > 0:
                s2 = pi * (1 - stop_pct)
                st = s2 if not (st == st) else max(st, s2)
            if st == st and st >= pi:                      # 시가가 이미 손절가 아래면 사지 않음
                t += 1
                continue
            tg = tgt0[t, j]
            if tgt_pct > 0:
                tg = pi * (1 + tgt_pct)
            if tgt_R > 0 and st == st:
                tg = pi + tgt_R * (pi - st)
            if tg == tg and tg <= pi:
                t += 1
                continue
            u = ti if not in_close else ti + 1
            held = 0
            to = -1
            po = 0.0
            why = 0
            pend = 0
            while True:
                if u > lt or u >= T:
                    to = min(lt, T - 1)
                    po = C[to, j]
                    why = 5
                    break
                if not trad[u, j]:
                    u += 1
                    continue
                lock = _locked(H, L, C, u, j)
                if pend > 0 and not lock:
                    to = u
                    po = O[u, j]
                    why = pend
                    break
                if lock:
                    held += 1
                    u += 1
                    continue
                if (not stop_close) and st == st and L[u, j] <= st:
                    to = u
                    po = min(O[u, j], st) if u > ti or in_close else st
                    why = 1
                    break
                if tg == tg and H[u, j] >= tg:
                    to = u
                    po = max(O[u, j], tg) if u > ti or in_close else tg
                    why = 2
                    break
                held += 1
                w = 0
                if stop_close and st == st and C[u, j] < st:
                    w = 1
                elif exit_c[u, j]:
                    w = 3
                elif exit_p[u, j] and C[u, j] > pi:
                    w = 3
                elif held >= maxhold:
                    w = 4
                if w > 0:
                    if out_close:
                        to = u
                        po = C[u, j]
                        why = w
                        break
                    pend = w
                u += 1
            if k < cap:
                out[k, 0] = j; out[k, 1] = t; out[k, 2] = ti; out[k, 3] = to
                out[k, 4] = pi; out[k, 5] = po; out[k, 6] = why; out[k, 7] = st
                k += 1
            t = max(to, t + 1)
    return out[:k]


@njit(cache=True)
def trail_sim(O, H, L, C, trad, last, entry, tr_pct, maxhold, t0, t1, nlow, band, cap):
    """추세추종 청산. 종가로 확인하고 다음 날 시가에 판다.

    tr_pct 최고 종가에서 이만큼 내려오면, nlow 종가가 앞선 n일 저가 아래면, band 행렬 값이 0보다 작으면 매도
    """
    T, N = C.shape
    out = np.empty((cap, 8))
    k = 0
    for j in range(N):
        t = t0
        lt = last[j]
        while t < t1 and t < lt:
            if not entry[t, j]:
                t += 1
                continue
            ti = t + 1
            if ti >= T or not trad[ti, j]:
                t += 1
                continue
            pi = O[ti, j]
            if pi / C[t, j] - 1 >= 0.29:
                t += 1
                continue
            pk = max(pi, C[ti, j])
            u = ti
            held = 0
            pend = 0
            to = -1
            po = 0.0
            why = 0
            while True:
                if u > lt or u >= T:
                    to = min(lt, T - 1)
                    po = C[to, j]
                    why = 5
                    break
                if not trad[u, j]:
                    u += 1
                    continue
                lock = _locked(H, L, C, u, j)
                if pend > 0 and not lock:
                    to = u
                    po = O[u, j]
                    why = pend
                    break
                if lock:
                    held += 1
                    u += 1
                    continue
                held += 1
                pk = max(pk, C[u, j])
                w = 0
                if tr_pct > 0 and C[u, j] <= pk * (1 - tr_pct):
                    w = 1
                if nlow > 0 and w == 0:
                    m = 1e30
                    for s in range(max(0, u - nlow), u):
                        if L[s, j] < m:
                            m = L[s, j]
                    if C[u, j] < m:
                        w = 3
                if w == 0 and band[u, j] < 0:
                    w = 3
                if w == 0 and held >= maxhold:
                    w = 4
                if w > 0:
                    pend = w
                u += 1
            if k < cap:
                out[k, 0] = j; out[k, 1] = t; out[k, 2] = ti; out[k, 3] = to
                out[k, 4] = pi; out[k, 5] = po; out[k, 6] = why; out[k, 7] = held
                k += 1
            t = max(to, t + 1)
    return out[:k]


@njit(cache=True)
def pyramid_sim(O, H, L, C, trad, last, entry, tr_pct, band, t0, t1, wait, maxhold, cap):
    """기본 거래 + 1회 추가 매수

    추가: 직전 최고 종가를 wait일 넘게 못 넘다가 다시 넘으면 다음 날 시가에 한 번. 청산은 처음 산 것과 함께.
    추가 열: 8 추가 매수일(-1이면 없음), 9 추가 매수가, 10 추가 신호일
    """
    T, N = C.shape
    out = np.empty((cap, 11))
    k = 0
    for j in range(N):
        t = t0
        lt = last[j]
        while t < t1 and t < lt:
            if not entry[t, j]:
                t += 1
                continue
            ti = t + 1
            if ti >= T or not trad[ti, j]:
                t += 1
                continue
            pi = O[ti, j]
            if pi / C[t, j] - 1 >= 0.29:
                t += 1
                continue
            pk = max(pi, C[ti, j])
            pkt = ti
            u = ti
            held = 0
            pend = 0
            to = -1
            po = 0.0
            why = 0
            add = -1
            ap = np.nan
            want = False
            sig = -1
            while True:
                if u > lt or u >= T:
                    to = min(lt, T - 1)
                    po = C[to, j]
                    why = 5
                    break
                if not trad[u, j]:
                    u += 1
                    continue
                lock = _locked(H, L, C, u, j)
                if pend > 0 and not lock:
                    to = u
                    po = O[u, j]
                    why = pend
                    break
                if want:
                    want = False
                    if O[u, j] / C[u - 1, j] - 1 < 0.29:
                        add = u
                        ap = O[u, j]
                if lock:
                    held += 1
                    u += 1
                    continue
                held += 1
                w = 0
                if C[u, j] > pk:
                    if add < 0 and sig < 0 and u - pkt > wait:
                        want = True
                        sig = u
                    pk = C[u, j]
                    pkt = u
                if tr_pct > 0 and C[u, j] <= pk * (1 - tr_pct):
                    w = 1
                if w == 0 and band[u, j] < 0:
                    w = 3
                if w == 0 and held >= maxhold:
                    w = 4
                if w > 0:
                    pend = w
                    want = False
                u += 1
            if k < cap:
                out[k, 0] = j; out[k, 1] = t; out[k, 2] = ti; out[k, 3] = to; out[k, 4] = pi; out[k, 5] = po
                out[k, 6] = why; out[k, 7] = held; out[k, 8] = add; out[k, 9] = ap; out[k, 10] = sig
                k += 1
            t = max(to, t + 1)
    return out[:k]


@njit(cache=True)
def trendline_sim(O, H, L, C, trad, last, liq, PH, PL, k, need3, tol, t0, t1, maxhold, safety, cap):
    """내려오는 고점 두 개를 이은 선을 종가로 넘으면 매수 (채널① 액션라인·세이프티라인)

    need3  세 번째 고점이 선에 닿은 뒤(tol 이내)에만 인정
    safety 높아지는 저점 두 개를 이은 선을 손절선으로 쓰고, 올리기만 한다. False면 처음 저점에 고정
    """
    T, N = C.shape
    out = np.empty((cap, 8))
    n = 0
    for j in range(N):
        h1 = -1
        h2 = -1
        touched = False
        t = max(t0 - 250, k + 1)
        lt = last[j]
        while t < t1 and t < lt:
            if PH[t - k, j]:
                p = t - k
                if h2 >= 0 and H[p, j] < H[h2, j] and p - h2 >= 5:
                    h1 = h2
                    h2 = p
                    touched = False
                elif h2 < 0 or H[p, j] >= H[h2, j] or p - h2 >= 5:
                    h1 = -1
                    h2 = p
                    touched = False
            if h1 >= 0 and h2 >= 0 and t > h2 + k:
                sl = (H[h2, j] - H[h1, j]) / (h2 - h1)
                ln = H[h2, j] + sl * (t - h2)
                if t - h2 > 90 or ln <= 0:
                    h1 = -1
                    t += 1
                    continue
                if C[t, j] > ln:
                    fire = (touched or not need3) and C[t - 1, j] <= ln - sl and liq[t, j] and t >= t0
                    h1 = -1
                    if fire and t + 1 < T and trad[t + 1, j] and O[t + 1, j] / C[t, j] - 1 < 0.29:
                        q = -1
                        m = -1
                        for s in range(t - k, max(t - 120, k), -1):      # 최근에 확정된 저점 두 개
                            if PL[s, j]:
                                if q < 0:
                                    q = s
                                else:
                                    m = s
                                    break
                        if q >= 0:
                            stop = L[q, j]
                            ti = t + 1
                            pi = O[ti, j]
                            if stop < pi:
                                a1, a2 = (m, q) if m >= 0 and L[m, j] < L[q, j] else (-1, q)
                                s0 = stop
                                u = ti
                                held = 0
                                pend = 0
                                to = -1
                                po = 0.0
                                why = 0
                                while True:
                                    if u > lt or u >= T:
                                        to = min(lt, T - 1)
                                        po = C[to, j]
                                        why = 5
                                        break
                                    if not trad[u, j]:
                                        u += 1
                                        continue
                                    lock = _locked(H, L, C, u, j)
                                    if pend > 0 and not lock:
                                        to = u
                                        po = O[u, j]
                                        why = pend
                                        break
                                    held += 1
                                    if safety and u - k > q and PL[u - k, j] and L[u - k, j] > L[a2, j]:
                                        a1 = a2
                                        a2 = u - k
                                    if safety and a1 >= 0:
                                        v = L[a2, j] + (L[a2, j] - L[a1, j]) / (a2 - a1) * (u - a2)
                                        if v > stop:
                                            stop = v
                                    if C[u, j] < stop:
                                        pend = 1
                                    elif held >= maxhold:
                                        pend = 4
                                    u += 1
                                if n < cap:
                                    out[n, 0] = j; out[n, 1] = t; out[n, 2] = ti; out[n, 3] = to
                                    out[n, 4] = pi; out[n, 5] = po; out[n, 6] = why; out[n, 7] = s0
                                    n += 1
                                t = max(to, t + 1)
                                h2 = -1
                                continue
                elif t > h2 + 3 and H[t, j] >= ln * (1 - tol):
                    touched = True
            t += 1
    return out[:n]


@njit(cache=True)
def fvg_sim(O, H, L, C, trad, last, liq, PH, k, t0, t1, R, maxhold, wait, cap):
    """직전 고점 돌파(BOS) → 그 상승에 생긴 빈칸(FVG)까지 되돌림 → 양봉 반응 → 다음 날 시가 매수

    손절은 빈칸 아래, 목표는 손절폭의 R배 (둘 다 장중에 닿으면 체결)
    """
    T, N = C.shape
    out = np.empty((cap, 8))
    n = 0
    for j in range(N):
        S = np.nan
        lt = last[j]
        t = max(t0 - 250, k + 3)
        zt = np.nan
        zb = np.nan
        zend = -1
        zs = -1
        while t < t1 and t < lt:
            if PH[t - k, j]:
                S = H[t - k, j]
            if S == S and C[t, j] > S and C[t - 1, j] <= S:
                S = np.nan
                zt = np.nan
                for i in range(t, t - 6, -1):
                    if L[i, j] > H[i - 2, j]:
                        zt = L[i, j]
                        zb = H[i - 2, j]
                        zend = t + wait
                        zs = t
                        break
            elif zt == zt:
                if t > zend or C[t, j] < zb:
                    zt = np.nan
                elif L[t, j] <= zt and t > zs and C[t, j] > O[t, j] and C[t, j] >= zb and liq[t, j] and t >= t0:
                    zb0 = zb
                    zt = np.nan
                    if t + 1 < T and trad[t + 1, j] and O[t + 1, j] / C[t, j] - 1 < 0.29:
                        ti = t + 1
                        pi = O[ti, j]
                        st = min(zb0, L[t, j]) * 0.995
                        if st < pi:
                            tg = pi + R * (pi - st)
                            u = ti
                            held = 0
                            to = -1
                            po = 0.0
                            why = 0
                            pend = 0
                            while True:
                                if u > lt or u >= T:
                                    to = min(lt, T - 1)
                                    po = C[to, j]
                                    why = 5
                                    break
                                if not trad[u, j]:
                                    u += 1
                                    continue
                                lock = _locked(H, L, C, u, j)
                                if pend > 0 and not lock:
                                    to = u
                                    po = O[u, j]
                                    why = pend
                                    break
                                if not lock and L[u, j] <= st:
                                    to = u
                                    po = min(O[u, j], st) if u > ti else st
                                    why = 1
                                    break
                                if H[u, j] >= tg:
                                    to = u
                                    po = max(O[u, j], tg) if u > ti else tg
                                    why = 2
                                    break
                                held += 1
                                if held >= maxhold:
                                    pend = 4
                                u += 1
                            if n < cap:
                                out[n, 0] = j; out[n, 1] = t; out[n, 2] = ti; out[n, 3] = to
                                out[n, 4] = pi; out[n, 5] = po; out[n, 6] = why; out[n, 7] = st
                                n += 1
                            t = max(to, t + 1)
                            continue
            t += 1
    return out[:n]


@njit(cache=True)
def dca_sim(O, C, trad, last, tax, ts, js, pick, mode, size, hold, fee):
    """무작위 투자자 실험. pick[사람, 회차]가 고른 (날짜 ts, 종목 js)를 그날 종가에 산다.

    mode 0 -10%에서 손절, 1 -10%·-20%에서 같은 금액 추가(물타기), 2 아무것도 안 함. hold 거래일 뒤 매도
    반환: 최종 계좌, 가장 작았던 계좌, 고점 대비 최대 낙폭, [승, 전체, 손익합, 투입합, 두 번 탄 수, 그중 손실]
    """
    n, k = pick.shape
    fin = np.zeros(n)
    low = np.full(n, 100.0)
    dd = np.zeros(n)
    agg = np.zeros(6)
    for m in range(n):
        E = 100.0
        pk = 100.0
        for i in range(k):
            if E <= 0.5:
                break
            t, j = ts[pick[m, i]], js[pick[m, i]]
            unit = E * size
            p = C[t, j]
            end = min(last[j], t + hold)
            sh = 1 / p * (1 - fee)
            c = 1.0
            lv = 0
            z = np.nan
            for u in range(t + 1, end + 1):
                if not trad[u, j]:
                    continue
                x = C[u, j]
                if mode == 1 and lv < 2 and x <= p * (1 - 0.1 * (lv + 1)):
                    sh += 1 / x * (1 - fee)
                    c += 1
                    lv += 1
                cur = E + unit * (sh * x - c)
                low[m] = min(low[m], cur)
                pk = max(pk, cur)
                dd[m] = min(dd[m], cur / pk - 1)
                if mode == 0 and x <= p * 0.9 and u < end:
                    v = u + 1
                    while v < end and not trad[v, j]:
                        v += 1
                    z = sh * O[v, j] * (1 - tax[v] - fee)
                    break
            if not (z == z):
                z = sh * C[end, j] * (1 - tax[end] - fee)
            agg[0] += z > c
            agg[1] += 1
            agg[2] += z - c
            agg[3] += c
            if lv == 2:
                agg[4] += 1
                agg[5] += z <= c
            E = max(E + unit * (z - c), 0.0)
            low[m] = min(low[m], E)
            pk = max(pk, E)
            dd[m] = min(dd[m], E / pk - 1)
        fin[m] = E
    return fin, low, dd, agg


@njit(cache=True)
def run_port(C, ti, to, j, pi, po, at_open, cost_in, cost_out, order, t0, slots):
    """거래 목록을 자리(slots) 수만큼만 사는 계좌로 굴린다. 매일 종가로 평가

    order: 진입일 순서, 같은 날은 우선순위 순서로 정렬된 거래 번호. 한 자리 금액 = 그날 계좌 / slots
    """
    T = C.shape[0]
    n = len(order)
    eq = np.ones(T)
    cash = 1.0
    k = 0
    pj = np.full(slots, -1)
    sh = np.zeros(slots)
    tr = np.zeros(slots, np.int64)
    taken = np.zeros(n, np.bool_)
    lastp = np.zeros(slots)
    E = 1.0
    inv = np.zeros(T)
    for t in range(t0, T):
        for s in range(slots):                                   # 1) 시가 매도
            if pj[s] >= 0 and to[tr[s]] == t and at_open[tr[s]]:
                cash += sh[s] * po[tr[s]] * (1 - cost_out[tr[s]])
                pj[s] = -1
        while k < n and ti[order[k]] < t:
            k += 1
        while k < n and ti[order[k]] == t:                       # 2) 시가 매수
            q = order[k]
            k += 1
            f = -1
            dup = False
            for s in range(slots):
                if pj[s] < 0:
                    f = s if f < 0 else f
                elif pj[s] == j[q]:
                    dup = True
            if f < 0 or dup:
                continue
            amt = min(E / slots, cash)
            if amt <= E * 0.002:
                continue
            sh[f] = amt / (pi[q] * (1 + cost_in))
            cash -= amt
            pj[f] = j[q]
            tr[f] = q
            lastp[f] = pi[q]
            taken[q] = True
        for s in range(slots):                                   # 3) 장중·종가 매도
            if pj[s] >= 0 and to[tr[s]] == t and not at_open[tr[s]]:
                cash += sh[s] * po[tr[s]] * (1 - cost_out[tr[s]])
                pj[s] = -1
        v = 0.0
        for s in range(slots):
            if pj[s] >= 0:
                c = C[t, pj[s]]
                if c == c:
                    lastp[s] = c
                v += sh[s] * lastp[s]
        E = cash + v
        eq[t] = E
        inv[t] = v / E if E > 0 else 0
    return eq, taken, inv
