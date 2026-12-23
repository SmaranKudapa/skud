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


def sharpe(x, axis=-1):
    sd = x.std(axis)
    return np.where(sd > 0, x.mean(axis) / np.where(sd > 0, sd, 1) * np.sqrt(YEAR), 0.0)


def stats(x):
    eq = np.cumprod(1 + x)
    top = np.maximum.accumulate(np.concatenate([[1.0], eq]))[1:]
    return {"yearly": float(eq[-1] ** (YEAR / len(x)) - 1), "sharpe": float(sharpe(x)), "worst_drop": float((eq / top - 1).min())}


def entries(held):
    return int(((held[1:] > 0) & (held[:-1] == 0)).sum() + (held[0] > 0).sum())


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
    for i in range(draws):
        k = int(g.integers(lo, T - lo))
        perm = np.empty(N, int)
        for q in sets:
            perm[q] = g.permutation(q)
        x = np.einsum("ij,ij->i", HH[k:k + T], R[:, perm]) - CC[k:k + T]
        out[i], mean[i] = sharpe(x), x.mean()
    return out, float(mean.mean())
