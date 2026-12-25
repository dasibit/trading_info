"""Python 3.10+ / 표준 라이브러리만 사용"""
from dataclasses import dataclass
from math import floor


@dataclass
class RiskManager:
    equity: float
    risk_pct: float = 0.01   # 1건당 손실 한도
    cap_pct: float = 0.05    # 동시 위험 합계 한도
    kill_pct: float = 0.10   # 고점 대비 중단선
    peak: float = 0.0
    open_risk: float = 0.0
    halted: bool = False

    def mark(self, equity: float) -> None:
        self.equity = equity
        self.peak = max(self.peak, equity)
        if equity <= self.peak * (1 - self.kill_pct):
            self.halted = True   # 재개는 사람이 결정

    def size(self, entry: float, stop: float) -> int:
        if entry <= 0 or stop <= 0 or entry == stop:
            raise ValueError("진입가와 손절가를 확인하세요")
        if self.halted:
            return 0
        risk = self.equity * self.risk_pct
        if self.open_risk + risk > self.equity * self.cap_pct + 1e-9:
            return 0
        qty = floor(risk / abs(entry - stop))
        qty = min(qty, floor(self.equity / entry))  # 레버리지 금지
        self.open_risk += qty * abs(entry - stop)
        return qty
