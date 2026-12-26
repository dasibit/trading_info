"""kjb_backtest.py 규칙 검증용 손계산 시나리오."""
import numpy as np
import pandas as pd

import kjb_backtest as kb

P0 = kb.Params(fee=0.0, slippage=0.0)  # 손계산 편의를 위해 비용 0


def make(n, o, h, l, c, qv):
    idx = pd.date_range("2024-01-01", periods=n, freq="D")
    return pd.DataFrame({"open": o, "high": h, "low": l, "close": c, "quote_volume": qv}, index=idx)


def flat(n, base, qv=1000.0):
    o = np.full(n, base); c = np.full(n, base)
    return o.copy(), o * 1.05, o * 0.95, c.copy(), np.full(n, qv)


def scenario(alt_tail, btc_break_day70=False):
    """70일 횡보 후 70일째 알트 장대양봉. alt_tail: 71일째부터의 (o,h,l,c) 리스트."""
    n = 71 + len(alt_tail)
    bo, bh, bl, bc, bq = flat(n, 100.0)
    if btc_break_day70:
        bc[70] = 110.0; bh[70] = 111.0
    ao, ah, al, ac, aq = flat(n, 10.0)
    ao[70], ah[70], al[70], ac[70], aq[70] = 10.4, 11.6, 10.35, 11.5, 5000.0
    for k, (o, h, l, c) in enumerate(alt_tail):
        ao[71 + k], ah[71 + k], al[71 + k], ac[71 + k] = o, h, l, c
    raw = {"BTCUSDT": make(n, bo, bh, bl, bc, bq), "XUSDT": make(n, ao, ah, al, ac, aq)}
    return raw


def trades_for(raw, p=P0):
    btc, alts = kb.build_panel(raw, "BTCUSDT", p)
    idx = btc.index
    return btc, alts, kb.candidate_trades(btc, alts, p, idx[0], idx[-1])


def test_signal_and_tp1_then_rs_exit():
    # 71일: 고가 12.8 -> TP1(11.5+1.1=12.6) 절반 / 72~: 상승 유지 / 이후 10.6으로 하락 -> 비율 < 30MA
    tail = [(11.5, 12.8, 11.4, 12.7)] + [(12.7, 13.0, 12.5, 12.9)] * 5 + [(11.0, 11.0, 10.5, 10.6)]
    _, alts, tr = trades_for(scenario(tail))
    assert alts["XUSDT"]["signal"].sum() == 1, "신호 1개여야 함"
    t = tr[0]
    assert abs(t["stop"] - 10.4) < 1e-9 and abs(t["tp1"] - 12.6) < 1e-9
    reasons = [e[3] for e in t["events"]]
    assert reasons == ["tp1", "rs_exit"], reasons
    # 손계산: 진입 11.5, 위험 1.1. 절반 12.6(+1.1), 절반 10.6(-0.9) -> (0.55 - 0.45)/1.1 = 0.0909R
    assert abs(t["R"] - (0.5 * 1.1 + 0.5 * (10.6 - 11.5)) / 1.1) < 1e-9, t["R"]
    print("OK tp1 -> rs_exit, R =", round(t["R"], 4))


def test_stop():
    tail = [(11.4, 11.5, 10.3, 10.5)]  # 저가 10.3 < 시가 10.4 -> 손절
    _, _, tr = trades_for(scenario(tail))
    t = tr[0]
    assert t["reason"] == "stop" and abs(t["R"] + 1) < 1e-9, (t["reason"], t["R"])
    print("OK stop, R =", t["R"])


def test_gap_down_stop():
    tail = [(10.0, 10.1, 9.8, 9.9)]  # 시가부터 손절선 아래 -> 시가 체결, -1R보다 나쁨
    _, _, tr = trades_for(scenario(tail))
    t = tr[0]
    assert abs(t["R"] - (10.0 - 11.5) / 1.1) < 1e-9, t["R"]
    print("OK gap stop, R =", round(t["R"], 4))


def test_same_day_stop_and_tp_is_stop():
    tail = [(11.5, 12.9, 10.3, 12.0)]
    _, _, tr = trades_for(scenario(tail))
    assert tr[0]["reason"] == "stop"
    print("OK same-bar stop+tp -> stop (보수적)")


def test_btc_also_breaks_no_signal():
    _, alts, tr = trades_for(scenario([(11.5, 11.6, 11.4, 11.5)], btc_break_day70=True))
    a = alts["XUSDT"]
    assert a["signal"].sum() == 0 and a["wait_btc"].sum() == 1 and not tr
    print("OK BTC 동반 돌파 -> 신호 없음, 주황 점 1개")


def test_volume_and_overextended_filters():
    raw = scenario([(11.5, 11.6, 11.4, 11.5)])
    raw["XUSDT"].iloc[70, raw["XUSDT"].columns.get_loc("quote_volume")] = 3900.0  # 3.9배
    _, alts, _ = trades_for(raw)
    assert alts["XUSDT"]["signal"].sum() == 0
    raw = scenario([(11.5, 11.6, 11.4, 11.5)])
    df = raw["XUSDT"]
    df.loc[df.index[:70], "low"] = 5.0  # 60일 최저 5 -> 2배 = 10 < 종가 11.5 -> 과열
    _, alts, _ = trades_for(raw)
    assert alts["XUSDT"]["signal"].sum() == 0
    print("OK 거래대금 3.9배 / 2배 과열 -> 신호 없음")


def test_full_tp_variant_and_position_sizing():
    tail = [(11.5, 12.8, 11.4, 12.7)] + [(12.7, 13.0, 12.5, 12.9)] * 3
    raw = scenario(tail)
    p = kb.Params(fee=0.0, slippage=0.0, full_tp_at_tp1=True)
    btc, alts, tr = trades_for(raw, p)
    assert abs(tr[0]["R"] - 1.0) < 1e-9
    # 포지션: 1천만 원, 2% = 20만 원 / 단위위험 1.1 -> 181,818주, 금액 2,090,909원
    eq, ex = kb.run_portfolio(btc, alts, tr, p, btc.index[0], btc.index[-1], 10_000_000)
    assert abs(ex[0]["risk_amt"] - 200_000) < 1e-6
    assert abs(eq["equity"].iloc[-1] - 10_200_000) < 1e-3, eq["equity"].iloc[-1]
    print("OK 1R 전량 익절 +20만 원, 포지션", round(ex[0]["notional"]), "원")


def test_fees_make_stop_loss_exactly_2pct():
    tail = [(11.4, 11.5, 10.3, 10.5)]
    p = kb.Params()  # 수수료/슬리피지 포함
    btc, alts, tr = trades_for(scenario(tail), p)
    eq, ex = kb.run_portfolio(btc, alts, tr, p, btc.index[0], btc.index[-1], 10_000_000)
    assert abs(eq["equity"].iloc[-1] - 9_800_000) < 1e-3, eq["equity"].iloc[-1]
    print("OK 비용 포함 손절 시 정확히 -2%")


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
    print("ALL PASSED")
