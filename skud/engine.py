"""Turns target weights into daily profit after costs, and measures it."""
import numpy as np

COST = 0.0005            # 5 basis points per side: half the spread plus slippage. Every strategy is also run at double.
DELAY = 2                # decided at close t, traded at close t+1, first return is day t+2
YEAR = 252


def daily(W, returns, cost=COST):
    """Daily net return. Weights are treated as reset to target each day; only target changes pay costs."""
    held = np.zeros_like(W)
    held[DELAY:] = W[:-DELAY]
    turn = np.abs(np.diff(held, axis=0, prepend=np.zeros((1, W.shape[1])))).sum(1)
    return (held * returns).sum(1) - turn * cost, held, turn


def idle(held, cash):
    """Interest on the money that isn't in anything that day."""
    return np.maximum(1 - held.sum(1), 0) * cash


def sharpe(x, axis=-1):
    sd = x.std(axis)
    return np.where(sd > 0, x.mean(axis) / np.where(sd > 0, sd, 1) * np.sqrt(YEAR), 0.0)


def stats(x):
    eq = np.cumprod(1 + x)
    top = np.maximum.accumulate(np.concatenate([[1.0], eq]))[1:]
    return {"yearly": float(eq[-1] ** (YEAR / len(x)) - 1), "sharpe": float(sharpe(x)), "worst_drop": float((eq / top - 1).min())}


def orders(held):
    """Buy and sell orders placed each day."""
    d = np.diff(held, axis=0, prepend=np.zeros((1, held.shape[1])))
    return (d > 1e-6).sum(1), (d < -1e-6).sum(1)


# Account size matters because of pennies. On every sale two US regulators charge a tiny fee that brokers round up to a cent each,
# and an audit fee can add one to a buy. That is nothing on $10,000 and a lot on $10. Alpaca also refuses orders under $1.
SELL_FEE, BUY_FEE, SMALL = 0.02, 0.01, 300
SIZES = [10, 50, 100, 300, 1000, 10000]


def with_fees(x, buys, sells, account):
    return x - (buys * BUY_FEE + sells * SELL_FEE) / account


def smallest(yearly, buys, sells, top):
    """The smallest account that keeps at least three quarters of the return. None if no size on the list does."""
    for a in SIZES:
        if a / top >= 2 and yearly > 0 and (buys * BUY_FEE + sells * SELL_FEE) / a <= yearly / 4:
            return a
    return None


def shuffled(held, turn, returns, draws, seed, cost=COST, groups=None):
    """The random control. Keeps the strategy's own pattern of positions, position sizes, trading and costs, but slides it to a
    random stretch of history and hands it random names of the same type. What is left is what luck and a rising market pay."""
    g = np.random.default_rng(seed)
    T, N = held.shape
    out, mean = np.empty(draws), np.empty(draws)
    H = held.astype(np.float32)
    R = returns.astype(np.float32)
    HH, CC = np.concatenate([H, H]), np.concatenate([turn, turn]) * cost
    lo = min(60, T // 4)
    sets = [np.arange(N)] if groups is None else [np.flatnonzero(groups == q) for q in np.unique(groups)]
    few = np.nonzero(H) if N > 300 else None                 # among 1,000 names nearly every weight is zero, so only the others are added up
    for i in range(draws):
        k = int(g.integers(lo, T - lo))
        perm = np.empty(N, int)
        for q in sets:
            perm[q] = g.permutation(q)
        if few is None:
            x = np.einsum("ij,ij->i", HH[k:k + T], R[:, perm]) - CC[k:k + T]
        else:
            day = (few[0] - k) % T
            x = np.bincount(day, H[few] * R[day, perm[few[1]]], T) - CC[k:k + T]
        out[i], mean[i] = sharpe(x), x.mean()
    return out, float(mean.mean())


def names_only(W, returns, groups, draws, seed, bar=None):
    """How often random names of the same types, on the same days, would have done at least this well. For paper results. Well means the lead over the
    average of the same types, for how much that lead swings: counting the gain alone, a blind taste for jumpy names passed 7 times too often (31 December 2026).
    What the lead owes to moving more or less with all names together is taken out too: in a rising year a blind taste for names that move twice as much passed at 1% in 5% of cases, 1% now (evening of 31 December 2026).
    With a bar, it stops as soon as the answer is certain to be above it, so only the few that pass cost all the draws."""
    g = np.random.default_rng(seed)
    x, held, turn = daily(W, returns)
    beat, sets = 0, [np.flatnonzero(groups == q) for q in np.unique(groups)]
    usual = sum(held[:, q].sum(1) * returns[:, q].mean(1) for q in sets)
    whole = returns.mean(1) - returns.mean()
    size = max(float(whole @ whole), 1e-30)

    def score(y):
        lead = y - usual
        return float(sharpe(lead - float(whole @ lead) / size * returns.mean(1)))
    real = score(x)
    for _ in range(draws):
        perm = np.empty(W.shape[1], int)
        for q in sets:
            perm[q] = g.permutation(q)
        beat += score((held * returns[:, perm]).sum(1) - turn * COST) >= real
        if bar and 1 + beat > bar * (1 + draws):
            break
    return (1 + beat) / (1 + draws)
