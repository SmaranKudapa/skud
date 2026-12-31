"""The one format every strategy uses. A strategy is data, never code:

  {"signal": {"kind": "momentum", "n": 250, "skip": 21, "min": 0.0, "blend": false},   what to buy, best score first
   "filter": {"kind": "market_above_average", "n": 200},                               when buying is allowed
   "exit":   {"kind": "vol", "x": 2.0},                                                when to leave early
   "hold": 21, "top": 5, "size": "equal", "pool": "all"}                               days between picks, names, weighting, what to choose from

blend averages the ranking over half, one and two times n, so nothing hangs on one lucky number.
One pair of parts only comes together: "laggard" (whoever is behind the others of its list) with the filter "month_end". It is about days on which
somebody must trade. It decides once a month, on a day known from the calendar, and holds over the month's last n days.
Timing: a decision made on day t's close is traded at day t+1's close, so it first earns day t+2's return.
"""
import hashlib
import json

import numpy as np
import pandas as pd

from . import days
from .market import BASKETS, LISTS, POOLS, SIDES, Market

COMPANIES = "companies"          # the pool of 1,000, in big.py

GRID = {"momentum": [20, 60, 120, 180, 250], "smooth": [60, 120, 180, 250], "residual": [60, 120, 180, 250], "breakout": [20, 50, 100, 250],
        "above_average": [20, 50, 100, 200], "cross": [40, 100, 200], "consistent": [60, 120, 250], "seasonal": [250],
        "reversal": [2, 3, 5, 10, 20], "oversold": [2, 3, 5, 14], "bands": [10, 20, 50], "pullback": [120, 180, 250],
        "calm": [20, 60, 120, 250], "beta": [60, 120, 250], "laggard": [10, 15, 20]}
FILTERS = {"none": [0], "above_average": [50, 100, 200], "market_above_average": [50, 100, 200], "market_buffer": [200], "calm_market": [20, 60], "month_turn": [4], "month_end": [3, 4, 5]}
DAYS = "month_end"               # the filter that marks an idea about days on which somebody must trade
ANY = [k for k in GRID if k != "laggard"]                # what a random idea is made of. The other parts are only used where a reason was written down
# Studies find stops help ideas that ride a trend and tend to hurt ideas that buy a fall, so each kind only gets exits that suit it.
RIDE, FALL = ("momentum", "smooth", "residual", "breakout", "above_average", "cross", "consistent"), ("reversal", "oversold", "bands")
EXITS = {"none": [0], "drop": [0.08, 0.12, 0.2], "vol": [1.5, 2.0, 3.0], "bounce": [5, 10]}
HOLDS, TOPS, SKIPS = [1, 3, 5, 10, 21, 42], [2, 3, 5, 8], [0, 21]
MANY = [5, 8, 12, 20]                                   # among 1,000 companies one pick can go very wrong, so there are more of them



def _published(name, island, kind, n, hold, top, pool="all", source="QuantConnect", **kw):
    return {"name": name, "island": island, "source": source, "spec": {
        "signal": {"kind": kind, "n": n, "skip": kw.get("skip", 0), "min": kw.get("min"), "blend": False}, "filter": {"kind": kw.get("filter", "none"), "n": kw.get("fn", 0)},
        "exit": {"kind": kw.get("exit", "none"), "x": kw.get("x", 0)}, "hold": hold, "top": top, "size": "equal", "pool": pool}}


# Ideas other people published, mostly found by reading public GitHub libraries. The rules are theirs, simplified to daily closes and
# buying only; the code is ours. They face the same checks as everything else, and strong ones get bred from.
KNOWN = [
    _published("Long-run winners", "trend", "momentum", 250, 21, 5, source="Jegadeesh and Titman 1993", skip=21),
    _published("Sector rotation", "trend", "momentum", 250, 21, 3, "sectors"),
    _published("Asset class rotation", "trend", "momentum", 250, 21, 3, "classes"),
    _published("Country rotation", "trend", "momentum", 120, 21, 5, "countries"),
    _published("Asset class trend", "trend", "above_average", 200, 21, 5, "classes", min=0.0),
    _published("Winners in up markets", "trend", "momentum", 120, 21, 5, "stocks", filter="market_above_average", fn=250),
    _published("Average crossover", "trend", "cross", 100, 5, 5, source="je-suis-tm/quant-trading", min=0.0),
    _published("Same month last year", "wild", "seasonal", 250, 21, 5, "stocks"),
    _published("Turn of the month", "wild", "momentum", 20, 1, 5, "classes", filter="month_turn", fn=4),
    _published("Leaders, not followers", "trend", "residual", 250, 21, 5, "stocks"),
    _published("Last month's losers", "rebound", "reversal", 20, 21, 5, "stocks"),
    _published("Sharp dips in uptrends", "rebound", "oversold", 2, 5, 5, source="Connors and Alvarez 2008", min=-10, filter="above_average", fn=200, exit="bounce", x=5),
    _published("Sharp dips, broad funds", "rebound", "oversold", 2, 5, 3, "funds", source="Connors and Alvarez 2008", min=-10, filter="above_average", fn=200, exit="bounce", x=5),
    _published("Below the bands", "rebound", "bands", 20, 5, 5, source="je-suis-tm/quant-trading", min=2.0, exit="bounce", x=5),
    _published("Winners on sale", "rebound", "pullback", 250, 21, 5, "stocks"),
    _published("Calm names", "steady", "calm", 250, 21, 5, "stocks"),
    _published("Low beta", "steady", "beta", 250, 21, 5, "stocks"),
    # The studies behind these used thousands of companies, so this is the closest thing to a fair repeat.
    _published("Long-run winners, 1,000 companies", "companies", "momentum", 250, 21, 20, "companies", source="Jegadeesh and Titman 1993", skip=21),
    _published("Last month's losers, 1,000 companies", "companies", "reversal", 20, 21, 20, "companies", source="Jegadeesh 1990"),
    _published("Last week's losers, 1,000 companies", "companies", "reversal", 5, 5, 20, "companies", source="Lehmann 1990"),
    _published("Calm names, 1,000 companies", "companies", "calm", 250, 21, 20, "companies", source="Ang, Hodrick, Xing and Zhang 2006"),
    _published("Low beta, 1,000 companies", "companies", "beta", 250, 21, 20, "companies", source="Frazzini and Pedersen 2014"),
    _published("Leaders, not followers, 1,000 companies", "companies", "residual", 250, 21, 20, "companies", source="Blitz, Huij and Martens 2011"),
    _published("Near the year's high, 1,000 companies", "companies", "breakout", 250, 21, 20, "companies", source="George and Hwang 2004"),
    _published("Same month last year, 1,000 companies", "companies", "seasonal", 250, 21, 20, "companies", source="Heston and Sadka 2008"),
    _published("Sharp dips in uptrends, 1,000 companies", "companies", "oversold", 2, 5, 20, "companies", source="Connors and Alvarez 2008", min=-10, filter="above_average", fn=200, exit="bounce", x=5),
]


# Whoever promised to hold a fixed mix must buy what fell behind before the month is over, whatever it costs. lab/monthend.py saw that push from 2003 on.
# From 1987 to 2002 the days paid too, but knowing who was behind added nothing clear (p 0.14 to 0.6), so this is a lead and not a fact.
# This is the whole neighbourhood of that one reason: which funds, how far back, how many days, how big a gap. It is short on purpose, and nothing is added after looking at results.
# Its hidden years were used up by lab/monthend.py, so none of these may ever sit the exam. They can only prove themselves on paper.
REASONED = [{"signal": {"kind": "laggard", "n": n, "skip": 0, "min": gap, "blend": False}, "filter": {"kind": DAYS, "n": held}, "exit": {"kind": "none", "x": 0},
             "hold": held, "top": top, "size": "equal", "pool": pool}
            for pool, top in (("balance", 1), ("mixes", 1), ("mixes", 2)) for n in GRID["laggard"] for held in FILTERS[DAYS] for gap in (0.0, 0.01)]


def dated(s):
    """Is this an idea about certain days?"""
    return "team" not in s and s["filter"]["kind"] == DAYS


def tops(s):
    if s["pool"] in SIDES:
        return [1] if s["pool"] == "balance" else [1, 2, 3]
    return MANY if s["pool"] == COMPANIES else TOPS


def exits_for(kind):
    return ["none", "drop", "vol"] if kind in RIDE else ["none", "bounce"] if kind in FALL else ["none"]


def check(s):
    """Refuse anything outside the format, so no idea, however it was made, can smuggle in something else."""
    if set(s) != {"signal", "filter", "exit", "hold", "top", "size", "pool"}:
        raise ValueError("a strategy has exactly: signal, filter, exit, hold, top, size, pool")
    g, f, x = s["signal"], s["filter"], s["exit"]
    ok = (set(g) == {"kind", "n", "skip", "min", "blend"} and g["kind"] in GRID and 2 <= g["n"] <= 320 and 0 <= g["skip"] < g["n"]
          and (g["min"] is None or np.isfinite(g["min"])) and isinstance(g["blend"], bool)
          and set(f) == {"kind", "n"} and f["kind"] in FILTERS and 0 <= f["n"] <= 300 and (f["kind"] == "none" or f["n"] >= 2)
          and set(x) == {"kind", "x"} and x["kind"] in exits_for(g["kind"]) and 0 <= x["x"] <= 30 and (x["kind"] == "none" or x["x"] > 0)
          and (x["kind"] != "drop" or x["x"] < 1) and 1 <= s["hold"] <= 84 and 1 <= s["top"] <= 20 and s["size"] in ("equal", "steady")
          and (g["kind"] == "laggard") == (f["kind"] == DAYS) == (s["pool"] in SIDES) and (f["kind"] != DAYS or (s["hold"] == f["n"] <= 10 and s["top"] in tops(s)))
          and (s["pool"] in ("all", COMPANIES) or s["pool"] in LISTS) and (f["kind"] != "month_turn" or s["hold"] == 1))
    if not ok or not all(type(v) is int for v in (g["n"], g["skip"], f["n"], s["hold"], s["top"])):
        raise ValueError(f"strategy outside the allowed ranges: {s}")
    return s


def copy(s):
    return json.loads(json.dumps(s))


def sid(s):
    return hashlib.sha256(json.dumps(s, sort_keys=True).encode()).hexdigest()[:10]


def family(s):
    """Strategies this alike share one look at the sealed years. So does every team: they are all one recipe."""
    if "team" in s:
        return "team"
    if dated(s):                                            # one reason, one look
        return DAYS
    return f"{s['signal']['kind']}-{s['signal']['n']}-{s['filter']['kind']}-{s['pool']}"


def words(s):
    if "team" in s:
        return f"Splits the money equally between {len(s['team'])} strategies that do well at different times: " + "; ".join(name(t) for t in s["team"]) + "."
    g, f, x, n = s["signal"], s["filter"], s["exit"], s["signal"]["n"]
    what = {"momentum": f"the biggest risers over {n} days" + (f", ignoring the last {g['skip']}" if g["skip"] else ""),
            "smooth": f"the smoothest risers over {n} days", "residual": f"names that beat the rest most over {n} days",
            "reversal": f"the biggest fallers over {n} days", "oversold": f"the most oversold names ({n}-day RSI)",
            "breakout": f"names closest to their {n}-day high", "calm": f"the calmest names over {n} days",
            "above_average": f"names furthest above their {n}-day average",
            "cross": f"names whose {n // 4}-day average is furthest above their {n}-day average", "consistent": f"names that rose on the most days out of {n}",
            "seasonal": "names that did best in the coming weeks last year", "bands": f"names furthest below their usual {n}-day range",
            "pullback": f"big risers over {n} days that slipped in the last month", "beta": f"names that move least with the rest, over {n} days",
            "laggard": f"what fell furthest behind the others of its list over {n} days"}[g["kind"]]
    out = f"Buys {what}" + (", averaged over shorter and longer spans" if g["blend"] else "")
    out += f". Decides once a month and holds up to {s['top']} over its last {s['hold']} trading days." if dated(s) else f". Holds up to {s['top']} for {s['hold']} trading day{'s' if s['hold'] > 1 else ''}, then picks again."
    out += {"all": "", "sectors": " Chooses among US sectors.", "countries": " Chooses among countries.", "funds": " Chooses among ten broad funds.", "etfs": " Chooses among all the funds.", "industries": " Chooses among US industries.", "classes": " Chooses among stocks, bonds, property and gold.",
            "stocks": " Chooses among single stocks.", "balance": " Chooses between US stocks and long government bonds.", "mixes": " Chooses among three stock and three bond funds.", COMPANIES: " Chooses among the 1,000 most traded US companies."}[s["pool"]]
    if g["min"] is not None and (g["min"] or not dated(s)):
        out += {"oversold": f" Only when RSI is under {-g['min']:g}.", "above_average": " Only when above it.", "cross": " Only when above it.", "bands": " Only when far below.", "laggard": f" Only when at least {g['min']:.0%} behind their average."}.get(g["kind"], " Only if they rose.")
    out += {"none": "", "above_average": f" Only names above their {f['n']}-day average.",
            "market_above_average": f" Only while the whole group is above its {f['n']}-day average.",
            "market_buffer": f" Stops buying when the whole group falls 3% below its {f['n']}-day average, and starts again 4% above it.",
            "calm_market": " Only while the market is calmer than usual.", "month_turn": " Only for the four days around the start of a month.", DAYS: ""}[f["kind"]]
    out += {"none": "", "drop": f" Sells early after a {x['x']:.0%} fall from the high.", "vol": f" Sells early after a fall {x['x']:g} times what is normal for that name.",
            "bounce": f" Sells early once a name is back above its {x['x']:g}-day average."}[x["kind"]]
    return out + (" Calmer names get more money." if s["size"] == "steady" else "")


def name(s):
    if "team" in s:
        return f"Team of {len(s['team'])}"
    a = {"momentum": "Risers", "smooth": "Smooth risers", "residual": "Leaders", "reversal": "Fallers", "oversold": "Oversold", "breakout": "Near highs",
         "calm": "Calm names", "above_average": "Trend", "cross": "Crossover", "consistent": "Steady risers", "seasonal": "Season", "bands": "Below bands", "pullback": "Winners on sale",
         "beta": "Low beta", "laggard": "Left behind"}[s["signal"]["kind"]]
    a = {"all": "", "stocks": "", "etfs": "Funds: ", "funds": "Broad funds: ", "balance": "Month end, stocks or bonds: ", "mixes": "Month end, six funds: "}.get(s["pool"], s["pool"].capitalize() + ": ") + (a.lower() if s["pool"] not in ("all", "stocks") else a)
    return f"{a} {s['signal']['n']}{'~' if s['signal']['blend'] else ''}, hold {s['hold']}, pick {s['top']}"


def _memo(m, key, fn):
    if key not in m.cache:
        if len(m.cache) >= 250:                             # some 6 MB each: hundreds of strategies on paper would fill the memory
            m.cache.clear()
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
    if kind == "cross":
        return _sma(m, max(2, n // 4)) / _sma(m, n) - 1
    if kind == "consistent":
        return (p.diff() > 0).rolling(n).mean().where(p.notna()).to_numpy()
    if kind == "seasonal":                                  # the month that followed this date one year ago, all of it long past
        return (p.shift(231) / p.shift(252) - 1).to_numpy()
    if kind == "bands":
        return ((p.rolling(n).mean() - p) / p.rolling(n).std().replace(0, np.nan)).to_numpy()
    if kind == "pullback":
        return ((p.shift(21) / p.shift(n) - 1).rank(axis=1, pct=True) - (p / p.shift(21) - 1).rank(axis=1, pct=True)).to_numpy()
    if kind == "beta":
        r = p.pct_change(fill_method=None)
        day = r.mean(axis=1)
        return -r.rolling(n).cov(day).div(day.rolling(n).var(), axis=0).to_numpy()
    if kind == "calm":
        return -p.pct_change(fill_method=None).rolling(n).std().to_numpy()
    return p.to_numpy() / _sma(m, n) - 1


def inside(s, m):
    """Which names a strategy may buy. None: all of them. Practice and made-up markets don't have our names, so a list is ignored there."""
    if s.get("pool") not in LISTS:
        return None
    has = np.array([c in LISTS[s["pool"]] for c in m.prices.columns])
    return has if has.sum() > s["top"] else None


def _behind(m, n, has):
    """How far each name is behind the average of its list over n days."""
    gain = (m.prices / m.prices.shift(n) - 1).to_numpy()
    mine = gain if has is None else gain[:, has]
    return np.where(np.isfinite(mine).all(1), mine.mean(1), np.nan)[:, None] - gain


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
    day = m.day
    if f["kind"] == "market_above_average":
        def up():
            level = pd.Series(np.cumprod(1 + day))
            return (level > level.rolling(f["n"]).mean()).to_numpy()
        return _memo(m, ("mkt", f["n"]), up)[:, None]

    if f["kind"] == "market_buffer":                        # two lines, not one, so a market hovering at its average isn't bought and sold over and over
        def buffered():
            level = pd.Series(np.cumprod(1 + day))
            gap = (level / level.rolling(f["n"]).mean()).to_numpy()
            state = pd.Series(np.where(gap > 1.04, 1.0, np.where(gap < 0.97, 0.0, np.nan))).ffill()
            first = np.flatnonzero(~np.isnan(gap))          # no line crossed yet: go by the plain average
            return (state.fillna(float(len(first) > 0 and gap[first[0]] > 1)).to_numpy() > 0) & ~np.isnan(gap)
        return _memo(m, ("buffer", f["n"]), buffered)[:, None]

    if f["kind"] == "month_turn":                           # bought a day after deciding, so look two business days ahead on the calendar
        def turn():
            then = m.prices.index + pd.offsets.BDay(2)
            first = then.to_series().map(lambda d: len(pd.bdate_range(d.replace(day=1), d)))
            return ((first <= 3) | ((then + pd.offsets.BDay(1)).month != then.month)).to_numpy()
        return _memo(m, "turn", turn)[:, None]

    def calm():
        v = pd.Series(day).rolling(f["n"]).std()
        return (v < v.rolling(252, min_periods=120).median()).to_numpy()
    return _memo(m, ("calm", f["n"]), calm)[:, None]


def on(s, m):
    """The market a strategy lives on: the 1,000 companies have their own, with a new list each year."""
    return m.big if s.get("pool") == COMPANIES and getattr(m, "big", None) is not None else m


def weights(s, m):
    """Target share of the account per name, decided at each day's close from that close and earlier only."""
    if "team" in s:
        return sum(weights(t, m) for t in s["team"]) / len(s["team"])
    if hasattr(m, "tables"):
        return m.weights(lambda part, start: _weights(s, part, start), Market)
    return _weights(s, m)


def recent(s, m, n):
    """The last n rows of weights(s, m), without working out the years before them."""
    if "team" in s:
        return sum(recent(t, m, n) for t in s["team"]) / len(s["team"])
    if hasattr(m, "tables"):
        return m.weights(lambda part, start: _weights(s, part, start), Market, max(0, len(m.returns) - n))[-n:]
    return _weights(s, m, max(0, len(m.prices) - n) // s["hold"] * s["hold"])[-n:]          # ideas about certain days are quick, and always worked out in full


def _weights(s, m, start=0, late=0):
    """late: decide and hold everything that many days later than the calendar says. Only for checking that the days matter."""
    g, f, x = s["signal"], s["filter"], s["exit"]
    has = inside(s, m)
    score, raw = _score(m, g) if not dated(s) else [_memo(m, ("behind", g["n"], s["pool"], s["top"]), lambda: _behind(m, g["n"], has))] * 2
    P = m.prices.to_numpy()
    ok = np.isfinite(score) & np.isfinite(raw) & np.isfinite(P)
    if g["min"] is not None:
        ok &= raw > g["min"]
    if f["kind"] not in ("none", DAYS):
        ok &= _allowed(m, f)
    if has is not None:
        ok &= has
    T, N = P.shape
    W, k, vol = np.zeros((T, N)), min(s["top"], N), _vol(m)
    avg = _sma(m, int(x["x"])) if x["kind"] == "bounce" else None
    for a in days.openings(m.prices.index, f["n"]) + late if dated(s) else range(start, T, s["hold"]):
        if a >= T:
            continue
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


def random_spec(g, kinds=None, pools=("all", "stocks", *BASKETS)):
    pick = lambda xs: xs[int(g.integers(len(xs)))]
    kind, fk = pick(list(kinds or ANY)), pick([k for k in FILTERS if k != DAYS])
    n, xk = pick(GRID[kind]), pick(exits_for(kind))
    mins = {"momentum": [None, 0.0], "smooth": [None, 0.0], "oversold": [None, -10, -20, -30], "above_average": [None, 0.0], "cross": [None, 0.0], "bands": [1.0, 2.0]}.get(kind, [None])
    pool = pick(list(pools))
    return check({"signal": {"kind": kind, "n": n, "skip": pick(SKIPS) if kind == "momentum" and n > 21 else 0, "min": pick(mins), "blend": bool(g.random() < 0.25)},
                  "filter": {"kind": fk, "n": pick(FILTERS[fk])}, "exit": {"kind": xk, "x": pick(EXITS[xk])},
                  "hold": 1 if fk == "month_turn" else pick(HOLDS), "top": pick(MANY if pool == COMPANIES else TOPS), "size": pick(["equal", "steady"]), "pool": pool})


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
    if dated(s):                                            # its number of days sits in two places, which move together
        for k in (-1, 1):
            add(("signal", "n"), s["signal"]["n"] + k * max(1, round(s["signal"]["n"] * 0.25)))
            t = copy(s)
            t["hold"] = t["filter"]["n"] = s["hold"] + k
            out.append(("hold", check(t)))
        return out
    turn = s["filter"]["kind"] == "month_turn"
    for path, v in ((("signal", "n"), 0 if s["signal"]["kind"] == "seasonal" else s["signal"]["n"]), (("filter", "n"), 0 if turn else s["filter"]["n"]),
                    (("hold",), 0 if turn else s["hold"]), (("top",), s["top"])):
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
    "fewer names": _set(top=lambda t, g: _next(tops(t), t["top"], -1)), "more names": _set(top=lambda t, g: _next(tops(t), t["top"], 1)),
    "average the spans": _signal(blend=True), "look further back": _signal(n=lambda t, g: _next(GRID[t["signal"]["kind"]], t["signal"]["n"], 1)),
    "look less far back": _signal(n=lambda t, g: _next(GRID[t["signal"]["kind"]], t["signal"]["n"], -1)),
    "only in rising markets": _set(filter={"kind": "market_above_average", "n": 200}), "only in rising markets, with a buffer": _set(filter={"kind": "market_buffer", "n": 200}), "only in calm markets": _set(filter={"kind": "calm_market", "n": 20}),
    "only rising names": _set(filter={"kind": "above_average", "n": 200}), "drop the filter": _set(filter={"kind": "none", "n": 0}),
    "drop the exit": _set(exit={"kind": "none", "x": 0}),
    "suit the exit": _set(exit=lambda t, g: {"kind": "bounce", "x": 5} if t["signal"]["kind"] in FALL else {"kind": "vol", "x": 2.0} if t["signal"]["kind"] in RIDE else {"kind": "none", "x": 0}),
    "even out risk": _set(size="steady"), "choose from everything": _set(pool="all"), "stick to stocks": _set(pool="stocks"),
    "stick to asset classes": _set(pool="classes"), "take anything": _signal(min=None),
}
# What went wrong decides which changes are worth trying. The coaches learn which of these really helps.
CURES = {
    "costs": ["hold longer", "fewer names", "look further back", "average the spans"],
    "too few trades": ["hold shorter", "more names", "take anything", "drop the filter"],
    "luck": ["average the spans", "even out risk", "more names", "suit the exit", "drop the filter", "only rising names", "look further back", "look less far back",
             "choose from everything", "stick to stocks"],
    "falling market": ["only in rising markets", "only in rising markets, with a buffer", "only rising names", "suit the exit", "only in calm markets", "stick to asset classes"],
    "wild market": ["only in calm markets", "even out risk", "more names", "suit the exit"],
    "one good spell": ["average the spans", "more names", "drop the filter", "even out risk"],
    "worse than SPY": ["look further back", "fewer names", "drop the filter", "only rising names", "choose from everything", "even out risk"],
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
    if dated(a) or dated(b):                                # a reason isn't mixed with something else
        return check(t)
    for part in ("filter", "exit", "hold", "top", "size", "pool"):
        if g.random() < 0.5:
            t[part] = copy(b[part])
    if t["top"] not in tops(t):
        t["top"] = _next(tops(t), t["top"], 0)
    if t["exit"]["kind"] not in exits_for(t["signal"]["kind"]):
        t["exit"] = {"kind": "none", "x": 0}
    if t["filter"]["kind"] == "month_turn":
        t["hold"] = 1
    return check(t)
