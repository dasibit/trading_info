import random

def simulate(informed, n=1_000_000, seed=7):
    if not 0 <= informed <= 1:
        raise ValueError("informed: 0~1")
    rng, pnl = random.Random(seed), 0
    for _ in range(n):
        a, b = rng.randint(1, 6), rng.randint(1, 6)
        if rng.random() < informed:   # 주사위 a를 봄
            est = a + 3.5
            side = "buy" if est > 8 else "sell" if est < 6 else None
        else:                         # 무작위 거래
            side = rng.choice(("buy", "sell"))
        if side == "buy":
            pnl += 8 - (a + b)
        elif side == "sell":
            pnl += (a + b) - 6
    return pnl / n

for s in (0, 0.25, 0.5, 0.6, 1):
    print(f"{s:>4.0%} {simulate(s):+.3f}")
