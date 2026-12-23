"""The one format every strategy uses. A strategy is data, never code:

  {"signal": {"kind": "momentum", "n": 250, "skip": 21, "min": 0.0},   what to buy: highest score first
   "filter": {"kind": "market_above_average", "n": 200},               when buying is allowed
   "exit":   {"kind": "drop", "pct": 0.1},                             leave early if it falls this far from its high
   "hold": 21, "top": 5, "size": "equal"}                              days between picks, how many names, weighting

Timing: a decision made on day t's close is traded at day t+1's close, so it first earns day t+2's return.
"""
import hashlib
import json

import numpy as np
import pandas as pd

GRID = {"momentum": [20, 60, 120, 180, 250], "reversal": [2, 3, 5, 10, 20], "oversold": [2, 3, 5, 14],
        "breakout": [20, 50, 100, 250], "calm": [20, 60, 120, 250], "above_average": [20, 50, 100, 200]}
FILTERS = {"none": [0], "above_average": [50, 100, 200], "market_above_average": [50, 100, 200]}
DROPS, HOLDS, TOPS, SKIPS = [0.05, 0.1, 0.15, 0.2], [1, 3, 5, 10, 21], [1, 2, 3, 5, 8], [0, 21]

KNOWN = [
    {"name": "Long-run winners", "source": "Jegadeesh and Titman, 1993 (idea; settings adapted)",
     "spec": {"signal": {"kind": "momentum", "n": 250, "skip": 21, "min": None}, "filter": {"kind": "none", "n": 0},
              "exit": {"kind": "none", "pct": 0}, "hold": 21, "top": 5, "size": "equal"}},
    {"name": "Sharp dips in uptrends", "source": "Connors and Alvarez, 2008 (idea; settings adapted)",
     "spec": {"signal": {"kind": "oversold", "n": 2, "skip": 0, "min": -10}, "filter": {"kind": "above_average", "n": 200},
              "exit": {"kind": "none", "pct": 0}, "hold": 3, "top": 5, "size": "equal"}},
    {"name": "Ride the trend", "source": "Faber, 2007 (idea; settings adapted)",
     "spec": {"signal": {"kind": "above_average", "n": 200, "skip": 0, "min": 0.0}, "filter": {"kind": "none", "n": 0},
              "exit": {"kind": "none", "pct": 0}, "hold": 21, "top": 8, "size": "equal"}},
]


def check(s):
    """Refuse anything outside the format, so an AI-written idea can never smuggle in something else."""
    if set(s) != {"signal", "filter", "exit", "hold", "top", "size"}:
        raise ValueError("a strategy has exactly: signal, filter, exit, hold, top, size")
    sig, f, x = s["signal"], s["filter"], s["exit"]
    ok = (set(sig) == {"kind", "n", "skip", "min"} and sig["kind"] in GRID and 2 <= sig["n"] <= 300 and 0 <= sig["skip"] < sig["n"]
          and (sig["min"] is None or np.isfinite(sig["min"])) and set(f) == {"kind", "n"} and f["kind"] in FILTERS and 0 <= f["n"] <= 300
          and (f["kind"] == "none" or f["n"] >= 2) and set(x) == {"kind", "pct"} and x["kind"] in ("none", "drop") and 0 <= x["pct"] < 1
          and (x["kind"] == "none" or x["pct"] > 0) and 1 <= s["hold"] <= 63 and 1 <= s["top"] <= 20 and s["size"] in ("equal", "steady"))
    if not ok or not all(isinstance(v, int) for v in (sig["n"], sig["skip"], f["n"], s["hold"], s["top"])):
        raise ValueError(f"strategy outside the allowed ranges: {s}")
    return s


def sid(s):
    return hashlib.sha256(json.dumps(s, sort_keys=True).encode()).hexdigest()[:10]


def words(s):
    sig, f, x, n = s["signal"], s["filter"], s["exit"], s["signal"]["n"]
    what = {"momentum": f"the biggest risers over {n} days" + (f", ignoring the last {sig['skip']}" if sig["skip"] else ""),
            "reversal": f"the biggest fallers over {n} days", "oversold": f"the most oversold names ({n}-day RSI)",
            "breakout": f"names closest to their {n}-day high", "calm": f"the calmest names over {n} days",
            "above_average": f"names furthest above their {n}-day average"}[sig["kind"]]
    out = f"Buy {what}. Hold up to {s['top']} for {s['hold']} trading day{'s' if s['hold'] > 1 else ''}, then pick again."
    if sig["min"] is not None:
        out += {"oversold": f" Only when RSI is under {-sig['min']:g}.", "above_average": " Only when above it.",
                "momentum": " Only if they rose."}.get(sig["kind"], "")
    if f["kind"] != "none":
        out += (" Only names" if f["kind"] == "above_average" else " Only while the whole group is") + f" above {'their' if f['kind'] == 'above_average' else 'its'} {f['n']}-day average."
    if x["kind"] == "drop":
        out += f" Sell early after a {x['pct']:.0%} drop from the high."
    return out + (" Calmer names get more money." if s["size"] == "steady" else "")


def name(s):
    a = {"momentum": "Risers", "reversal": "Fallers", "oversold": "Oversold", "breakout": "Near highs", "calm": "Calm names",
         "above_average": "Trend"}[s["signal"]["kind"]]
    return f"{a} {s['signal']['n']}, hold {s['hold']}, pick {s['top']}"


def _memo(m, key, fn):
    if key not in m.cache:
        m.cache[key] = fn()
    return m.cache[key]


def _sma(m, n):
    return _memo(m, ("sma", n), lambda: m.prices.rolling(n).mean().to_numpy())


def _score(m, kind, n, skip):
    p = m.prices
    if kind == "momentum":
        return (p.shift(skip) / p.shift(n) - 1).to_numpy()
    if kind == "reversal":
        return (1 - p / p.shift(n)).to_numpy()
    if kind == "oversold":
        d = p.diff()
        up = d.clip(lower=0).ewm(alpha=1 / n, min_periods=n).mean()
        dn = (-d.clip(upper=0)).ewm(alpha=1 / n, min_periods=n).mean()
        return -(100 * up / (up + dn).replace(0, np.nan)).to_numpy()
    if kind == "breakout":
        return (p / p.rolling(n).max()).to_numpy()
    if kind == "calm":
        return -p.pct_change(fill_method=None).rolling(n).std().to_numpy()
    return p.to_numpy() / _sma(m, n) - 1


def weights(s, m):
    """Target share of the account per name, decided at each day's close from that close and earlier only."""
    sig, f = s["signal"], s["filter"]
    score = _memo(m, ("score", sig["kind"], sig["n"], sig["skip"]), lambda: _score(m, sig["kind"], sig["n"], sig["skip"]))
    P = m.prices.to_numpy()
    ok = np.isfinite(score) & np.isfinite(P)
    if sig["min"] is not None:
        ok &= score > sig["min"]
    if f["kind"] == "above_average":
        ok &= P > _sma(m, f["n"])
    elif f["kind"] == "market_above_average":
        def up():
            level = pd.Series(np.cumprod(1 + m.returns.mean(1)))
            return (level > level.rolling(f["n"]).mean()).to_numpy()
        ok &= _memo(m, ("mkt", f["n"]), up)[:, None]
    T, N = P.shape
    W, k = np.zeros((T, N)), min(s["top"], N)
    vol = _memo(m, "vol60", lambda: m.prices.pct_change(fill_method=None).rolling(60, min_periods=20).std().to_numpy())
    for a in range(0, T, s["hold"]):
        c = np.flatnonzero(ok[a])
        if not len(c):
            continue
        c = c[np.argsort(-score[a, c], kind="stable")[:k]]
        w = np.full(len(c), 1.0 / k)
        if s["size"] == "steady":
            inv = 1 / np.where(np.isfinite(vol[a, c]) & (vol[a, c] > 0), vol[a, c], np.inf)
            w = inv / inv.sum() * len(c) / k if inv.sum() > 0 else w
        b = min(a + s["hold"], T)
        block = np.repeat(w[None], b - a, 0)
        if s["exit"]["kind"] == "drop":
            q = P[a:b, c]
            block[np.maximum.accumulate(q < np.maximum.accumulate(q, 0) * (1 - s["exit"]["pct"]), 0)] = 0
        W[a:b, c] = block
    return W


def random_spec(g, kind=None):
    pick = lambda xs: xs[int(g.integers(len(xs)))]
    kind, fk = kind or pick(list(GRID)), pick(list(FILTERS))
    mins = {"momentum": [None, 0.0], "oversold": [None, -10, -20, -30], "above_average": [None, 0.0]}.get(kind, [None])
    n = pick(GRID[kind])
    drop = bool(g.integers(2))
    return check({"signal": {"kind": kind, "n": n, "skip": pick(SKIPS) if kind == "momentum" and n > 21 else 0, "min": pick(mins)},
                  "filter": {"kind": fk, "n": pick(FILTERS[fk])}, "exit": {"kind": "drop" if drop else "none", "pct": pick(DROPS) if drop else 0},
                  "hold": pick(HOLDS), "top": pick(TOPS), "size": pick(["equal", "steady"])})


def neighbours(s):
    """The same idea with one number nudged up or down by about a quarter. A real edge survives a nudge."""
    out = []

    def add(path, v):
        t = json.loads(json.dumps(s))
        d = t if len(path) == 1 else t[path[0]]
        if d[path[-1]] == v:
            return
        d[path[-1]] = v
        try:
            out.append(check(t))
        except ValueError:
            pass
    for path, v in ((("signal", "n"), s["signal"]["n"]), (("filter", "n"), s["filter"]["n"]), (("hold",), s["hold"]), (("top",), s["top"])):
        if v:
            step = max(1, round(v * 0.25))
            add(path, v - step)
            add(path, v + step)
    if s["exit"]["kind"] == "drop":
        for q in (0.75, 1.25):
            add(("exit", "pct"), round(s["exit"]["pct"] * q, 4))
    return out


def family(s):
    """Strategies this alike share one look at the sealed years."""
    return f"{s['signal']['kind']}-{s['signal']['n']}-{s['filter']['kind']}"


def child(s, g):
    """A changed copy: one or two parts swapped for another allowed value."""
    for _ in range(50):
        t, other = json.loads(json.dumps(s)), random_spec(g)
        for part in g.choice(["n", "filter", "exit", "hold", "top", "size"], int(g.integers(1, 3)), replace=False):
            if part == "n":
                n = int(g.choice(GRID[t["signal"]["kind"]]))
                t["signal"].update(n=n, skip=t["signal"]["skip"] if n > 21 else 0)
            else:
                t[str(part)] = other[str(part)]
        if t != s:
            return check(t)
    return check(other)
