"""The one format every strategy uses. A strategy is data, never code:

  {"signal": {"kind": "momentum", "n": 250, "skip": 21, "min": 0.0, "blend": false},   what to buy, best score first
   "filter": {"kind": "market_above_average", "n": 200},                               when buying is allowed
   "exit":   {"kind": "vol", "x": 2.0},                                                when to leave early
   "hold": 21, "top": 5, "size": "equal"}                                              days between picks, names, weighting

blend averages the ranking over half, one and two times n, so nothing hangs on one lucky number.
Timing: a decision made on day t's close is traded at day t+1's close, so it first earns day t+2's return.
"""
import hashlib
import json

import numpy as np
import pandas as pd

GRID = {"momentum": [20, 60, 120, 180, 250], "smooth": [60, 120, 180, 250], "residual": [60, 120, 180, 250], "breakout": [20, 50, 100, 250],
        "above_average": [20, 50, 100, 200], "reversal": [2, 3, 5, 10, 20], "oversold": [2, 3, 5, 14], "calm": [20, 60, 120, 250]}
FILTERS = {"none": [0], "above_average": [50, 100, 200], "market_above_average": [50, 100, 200], "calm_market": [20, 60]}
# Studies find stops help ideas that ride a trend and tend to hurt ideas that buy a fall, so each kind only gets exits that suit it.
RIDE, FALL = ("momentum", "smooth", "residual", "breakout", "above_average"), ("reversal", "oversold")
EXITS = {"none": [0], "drop": [0.08, 0.12, 0.2], "vol": [1.5, 2.0, 3.0], "bounce": [5, 10]}
HOLDS, TOPS, SKIPS = [1, 3, 5, 10, 21, 42], [2, 3, 5, 8], [0, 21]

KNOWN = [
    {"name": "Long-run winners", "island": "trend",
     "spec": {"signal": {"kind": "momentum", "n": 250, "skip": 21, "min": None, "blend": False}, "filter": {"kind": "none", "n": 0},
              "exit": {"kind": "none", "x": 0}, "hold": 21, "top": 5, "size": "equal"}},
    {"name": "Sharp dips in uptrends", "island": "rebound",
     "spec": {"signal": {"kind": "oversold", "n": 2, "skip": 0, "min": -10, "blend": False}, "filter": {"kind": "above_average", "n": 200},
              "exit": {"kind": "bounce", "x": 5}, "hold": 5, "top": 5, "size": "equal"}},
    {"name": "Calm names", "island": "steady",
     "spec": {"signal": {"kind": "calm", "n": 250, "skip": 0, "min": None, "blend": False}, "filter": {"kind": "none", "n": 0},
              "exit": {"kind": "none", "x": 0}, "hold": 21, "top": 8, "size": "equal"}},
]


def exits_for(kind):
    return ["none", "drop", "vol"] if kind in RIDE else ["none", "bounce"] if kind in FALL else ["none"]


def check(s):
    """Refuse anything outside the format, so no idea, however it was made, can smuggle in something else."""
    if set(s) != {"signal", "filter", "exit", "hold", "top", "size"}:
        raise ValueError("a strategy has exactly: signal, filter, exit, hold, top, size")
    g, f, x = s["signal"], s["filter"], s["exit"]
    ok = (set(g) == {"kind", "n", "skip", "min", "blend"} and g["kind"] in GRID and 2 <= g["n"] <= 320 and 0 <= g["skip"] < g["n"]
          and (g["min"] is None or np.isfinite(g["min"])) and isinstance(g["blend"], bool)
          and set(f) == {"kind", "n"} and f["kind"] in FILTERS and 0 <= f["n"] <= 300 and (f["kind"] == "none" or f["n"] >= 2)
          and set(x) == {"kind", "x"} and x["kind"] in exits_for(g["kind"]) and 0 <= x["x"] <= 30 and (x["kind"] == "none" or x["x"] > 0)
          and (x["kind"] != "drop" or x["x"] < 1) and 1 <= s["hold"] <= 84 and 1 <= s["top"] <= 20 and s["size"] in ("equal", "steady"))
    if not ok or not all(type(v) is int for v in (g["n"], g["skip"], f["n"], s["hold"], s["top"])):
        raise ValueError(f"strategy outside the allowed ranges: {s}")
    return s


def copy(s):
    return json.loads(json.dumps(s))


def sid(s):
    return hashlib.sha256(json.dumps(s, sort_keys=True).encode()).hexdigest()[:10]


def family(s):
    """Strategies this alike share one look at the sealed years."""
    return f"{s['signal']['kind']}-{s['signal']['n']}-{s['filter']['kind']}"


def words(s):
    g, f, x, n = s["signal"], s["filter"], s["exit"], s["signal"]["n"]
    what = {"momentum": f"the biggest risers over {n} days" + (f", ignoring the last {g['skip']}" if g["skip"] else ""),
            "smooth": f"the smoothest risers over {n} days", "residual": f"names that beat the rest most over {n} days",
            "reversal": f"the biggest fallers over {n} days", "oversold": f"the most oversold names ({n}-day RSI)",
            "breakout": f"names closest to their {n}-day high", "calm": f"the calmest names over {n} days",
            "above_average": f"names furthest above their {n}-day average"}[g["kind"]]
    out = f"Buys {what}" + (", averaged over shorter and longer spans" if g["blend"] else "")
    out += f". Holds up to {s['top']} for {s['hold']} trading day{'s' if s['hold'] > 1 else ''}, then picks again."
    if g["min"] is not None:
        out += {"oversold": f" Only when RSI is under {-g['min']:g}.", "above_average": " Only when above it."}.get(g["kind"], " Only if they rose.")
    out += {"none": "", "above_average": f" Only names above their {f['n']}-day average.",
            "market_above_average": f" Only while the whole group is above its {f['n']}-day average.",
            "calm_market": " Only while the market is calmer than usual."}[f["kind"]]
    out += {"none": "", "drop": f" Sells early after a {x['x']:.0%} fall from the high.", "vol": f" Sells early after a fall {x['x']:g} times what is normal for that name.",
            "bounce": f" Sells early once a name is back above its {x['x']:g}-day average."}[x["kind"]]
    return out + (" Calmer names get more money." if s["size"] == "steady" else "")


def name(s):
    a = {"momentum": "Risers", "smooth": "Smooth risers", "residual": "Leaders", "reversal": "Fallers", "oversold": "Oversold", "breakout": "Near highs",
         "calm": "Calm names", "above_average": "Trend"}[s["signal"]["kind"]]
    return f"{a} {s['signal']['n']}{'~' if s['signal']['blend'] else ''}, hold {s['hold']}, pick {s['top']}"


def _memo(m, key, fn):
    if key not in m.cache:
        m.cache[key] = fn()
    return m.cache[key]


def _sma(m, n):
    return _memo(m, ("sma", n), lambda: m.prices.rolling(n).mean().to_numpy())


def _vol(m):
    return _memo(m, "vol60", lambda: m.prices.pct_change(fill_method=None).rolling(60, min_periods=20).std().to_numpy())


def _one_score(m, kind, n, skip):
    p = m.prices
    if kind == "momentum":
        return (p.shift(skip) / p.shift(n) - 1).to_numpy()
    if kind in ("smooth", "residual"):
        r = p.pct_change(fill_method=None)
        r = r.sub(r.mean(axis=1), axis=0) if kind == "residual" else r
        return (r.rolling(n).mean() / r.rolling(n).std().replace(0, np.nan)).to_numpy()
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


def _score(m, g):
    kind, n, skip = g["kind"], g["n"], g["skip"]
    one = lambda k: _memo(m, ("score", kind, k, min(skip, k - 1)), lambda: _one_score(m, kind, k, min(skip, k - 1)))
    if not g["blend"]:
        return one(n), one(n)

    def mix():
        parts = [pd.DataFrame(one(k)).rank(axis=1, pct=True).to_numpy() for k in sorted({max(2, n // 2), n, min(320, n * 2)})]
        return sum(parts) / len(parts)
    return _memo(m, ("blend", kind, n, skip), mix), one(n)


def _allowed(m, f):
    if f["kind"] == "above_average":
        return m.prices.to_numpy() > _sma(m, f["n"])
    day = m.returns.mean(1)
    if f["kind"] == "market_above_average":
        def up():
            level = pd.Series(np.cumprod(1 + day))
            return (level > level.rolling(f["n"]).mean()).to_numpy()
        return _memo(m, ("mkt", f["n"]), up)[:, None]

    def calm():
        v = pd.Series(day).rolling(f["n"]).std()
        return (v < v.rolling(252, min_periods=120).median()).to_numpy()
    return _memo(m, ("calm", f["n"]), calm)[:, None]


def weights(s, m):
    """Target share of the account per name, decided at each day's close from that close and earlier only."""
    g, f, x = s["signal"], s["filter"], s["exit"]
    score, raw = _score(m, g)
    P = m.prices.to_numpy()
    ok = np.isfinite(score) & np.isfinite(raw) & np.isfinite(P)
    if g["min"] is not None:
        ok &= raw > g["min"]
    if f["kind"] != "none":
        ok &= _allowed(m, f)
    T, N = P.shape
    W, k, vol = np.zeros((T, N)), min(s["top"], N), _vol(m)
    avg = _sma(m, int(x["x"])) if x["kind"] == "bounce" else None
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
        block, q = np.repeat(w[None], b - a, 0), P[a:b, c]
        out = None
        if x["kind"] == "bounce":
            out = q > avg[a:b, c]
            out[0] = False
        elif x["kind"] != "none":
            room = x["x"] if x["kind"] == "drop" else np.clip(x["x"] * np.nan_to_num(vol[a, c], nan=0.02) * np.sqrt(max(5, s["hold"])), 0.02, 0.6)
            out = q < np.maximum.accumulate(q, 0) * (1 - room)
        if out is not None:
            block[np.maximum.accumulate(out, 0)] = 0
        W[a:b, c] = block
    return W


def random_spec(g, kinds=None):
    pick = lambda xs: xs[int(g.integers(len(xs)))]
    kind, fk = pick(list(kinds or GRID)), pick(list(FILTERS))
    n, xk = pick(GRID[kind]), pick(exits_for(kind))
    mins = {"momentum": [None, 0.0], "smooth": [None, 0.0], "oversold": [None, -10, -20, -30], "above_average": [None, 0.0]}.get(kind, [None])
    return check({"signal": {"kind": kind, "n": n, "skip": pick(SKIPS) if kind == "momentum" and n > 21 else 0, "min": pick(mins), "blend": bool(g.random() < 0.25)},
                  "filter": {"kind": fk, "n": pick(FILTERS[fk])}, "exit": {"kind": xk, "x": pick(EXITS[xk])},
                  "hold": pick(HOLDS), "top": pick(TOPS), "size": pick(["equal", "steady"])})


def neighbours(s):
    """The same idea with one number nudged up or down by about a quarter. A real edge survives a nudge."""
    out = []

    def add(path, v):
        t = copy(s)
        d = t if len(path) == 1 else t[path[0]]
        if d[path[-1]] != v:
            d[path[-1]] = v
            try:
                out.append((path[0] if path[0] != "signal" else "length", check(t)))
            except ValueError:
                pass
    for path, v in ((("signal", "n"), s["signal"]["n"]), (("filter", "n"), s["filter"]["n"]), (("hold",), s["hold"]), (("top",), s["top"])):
        if v:
            step = max(1, round(v * 0.25))
            add(path, v - step)
            add(path, v + step)
    if s["exit"]["kind"] in ("drop", "vol"):
        for q in (0.75, 1.25):
            add(("exit", "x"), round(s["exit"]["x"] * q, 4))
    return out


# ------------------------------------------------------------------------------------------------ changes to a strategy
def _next(xs, v, step):
    xs = sorted(xs)
    i = int(np.argmin([abs(x - v) for x in xs])) + step
    return xs[min(max(i, 0), len(xs) - 1)]


def _set(**kw):
    def f(s, g):
        t = copy(s)
        for k, v in kw.items():
            t[k] = v(t, g) if callable(v) else copy(v)
        return t
    return f


def _signal(**kw):
    def f(s, g):
        t = copy(s)
        for k, v in kw.items():
            t["signal"][k] = v(t, g) if callable(v) else v
        t["signal"]["skip"] = t["signal"]["skip"] if t["signal"]["n"] > 21 else 0
        return t
    return f


FIXES = {
    "hold longer": _set(hold=lambda t, g: _next(HOLDS, t["hold"], 1)), "hold shorter": _set(hold=lambda t, g: _next(HOLDS, t["hold"], -1)),
    "fewer names": _set(top=lambda t, g: _next(TOPS, t["top"], -1)), "more names": _set(top=lambda t, g: _next(TOPS, t["top"], 1)),
    "average the spans": _signal(blend=True), "look further back": _signal(n=lambda t, g: _next(GRID[t["signal"]["kind"]], t["signal"]["n"], 1)),
    "look less far back": _signal(n=lambda t, g: _next(GRID[t["signal"]["kind"]], t["signal"]["n"], -1)),
    "only in rising markets": _set(filter={"kind": "market_above_average", "n": 200}), "only in calm markets": _set(filter={"kind": "calm_market", "n": 20}),
    "only rising names": _set(filter={"kind": "above_average", "n": 200}), "drop the filter": _set(filter={"kind": "none", "n": 0}),
    "drop the exit": _set(exit={"kind": "none", "x": 0}),
    "suit the exit": _set(exit=lambda t, g: {"kind": "bounce", "x": 5} if t["signal"]["kind"] in FALL else {"kind": "vol", "x": 2.0} if t["signal"]["kind"] in RIDE else {"kind": "none", "x": 0}),
    "even out risk": _set(size="steady"), "take anything": _signal(min=None),
}
# What went wrong decides which changes are worth trying. The coaches learn which of these really helps.
CURES = {
    "costs": ["hold longer", "fewer names", "look further back", "average the spans"],
    "too few trades": ["hold shorter", "more names", "take anything", "drop the filter"],
    "luck": ["average the spans", "even out risk", "more names", "suit the exit", "drop the filter", "only rising names", "look further back", "look less far back"],
    "falling market": ["only in rising markets", "only rising names", "suit the exit", "only in calm markets"],
    "wild market": ["only in calm markets", "even out risk", "more names", "suit the exit"],
    "one good spell": ["average the spans", "more names", "drop the filter", "even out risk"],
    "useless exit": ["drop the exit", "suit the exit"],
    "fragile": ["average the spans", "more names", "hold longer", "even out risk"],
    "faded": ["average the spans", "look less far back", "look further back", "only in rising markets", "only in calm markets"],
}


def fix(s, how, g):
    """One targeted change. None when it would change nothing."""
    t = FIXES[how](s, g)
    try:
        return None if t == s else check(t)
    except ValueError:
        return None


def cross(a, b, g):
    """Signal from one strong strategy, the rest part by part from either."""
    t = copy(a)
    for part in ("filter", "exit", "hold", "top", "size"):
        if g.random() < 0.5:
            t[part] = copy(b[part])
    if t["exit"]["kind"] not in exits_for(t["signal"]["kind"]):
        t["exit"] = {"kind": "none", "x": 0}
    return check(t)
