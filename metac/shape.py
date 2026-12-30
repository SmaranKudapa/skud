"""Turns a forecast into what Metaculus accepts. Nothing here needs a library.

Number questions want the whole curve: the chance that the answer lies below each of 201 points between the two ends of the scale (fewer for counted things). The rules come from Metaculus's own example bot: every step at least
0.00005, no step above 0.19 of 200 steps, nothing outside a closed end, and at least 0.1% outside an open one.
"""
import math

LEVELS = (5, 10, 25, 50, 75, 90, 95)
LOW, HIGH = .02, .98                                                                             # nobody knows better than 1 in 50, and one sure mistake costs more than fifty good calls earn


def logit(p):
    return math.log(p / (1 - p))


def one(ps, weights):
    """Several chances into one: the average of their log odds, so that a sure one counts for more than a vague one."""
    x = sum(w * logit(min(max(p, .005), .995)) for p, w in zip(ps, weights)) / sum(weights)
    return min(max(1 / (1 + math.exp(-x)), LOW), HIGH)


def share(tables, weights, floor=.01):
    """Several lists of chances into one that adds up to 1. Every answer keeps at least 1%, or less if there are many."""
    names, out = list(tables[0]), {}
    floor = min(floor, .3 / len(names))
    for n in names:
        out[n] = sum(w * t[n] / sum(t.values()) for t, w in zip(tables, weights)) / sum(weights)
    out = {n: floor + (1 - floor * len(names)) * v for n, v in out.items()}
    total = sum(out.values())
    return {n: v / total for n, v in out.items()}


def where(x, s):
    """A value's place on the scale: 0 at the low end, 1 at the high end. Some scales are stretched (zero_point)."""
    lo, hi, z = s["range_min"], s["range_max"], s.get("zero_point")
    if z is None:
        return (x - lo) / (hi - lo)
    r = (hi - z) / (lo - z)
    return math.log(max((x - lo) * (r - 1) / (hi - lo) + 1, 1e-12)) / math.log(r)


def raw(values, s, size, low, high):
    """values: the numbers at LEVELS. Straight lines between them, and beyond the first and last one as far again as three times the nearest step."""
    x = [where(v, s) for v in values]
    if not low:
        x = [max(v, .0005) for v in x]
    if not high:
        x = [min(v, .9995) for v in x]
    for i in range(1, len(x)):
        x[i] = max(x[i], x[i - 1] + 1e-6)
    a, b = x[0] - 3 * max(x[1] - x[0], 1e-4), x[-1] + 3 * max(x[-1] - x[-2], 1e-4)
    x = [a if low else min(max(a, 0), x[0] - 1e-9)] + x + [b if high else max(min(b, 1), x[-1] + 1e-9)]
    y = [0] + [p / 100 for p in LEVELS] + [1]
    out, k = [], 0
    for i in range(size):
        t = i / (size - 1)
        while k < len(x) - 2 and t > x[k + 1]:
            k += 1
        out.append(0.0 if t <= x[0] else 1.0 if t >= x[-1] else y[k] + (y[k + 1] - y[k]) * (t - x[k]) / (x[k + 1] - x[k]))
    return out


def legal(f, low, high):
    """The nearest curve that Metaculus takes. low, high: may the answer lie beyond that end?"""
    n = len(f) - 1
    a, b = 0 if low else f[0], 1 if high else f[-1]
    if b - a < 1e-9:
        raise ValueError("nothing inside the scale")
    keep, up = {(True, True): (.988, .001), (True, False): (.989, .001), (False, True): (.989, 0), (False, False): (.99, 0)}[(low, high)]
    f = [keep * (v - a) / (b - a) + .01 * i / n + up for i, v in enumerate(f)]
    steps, cap, lo, hi = [f[i + 1] - f[i] for i in range(n)], .19 * 200 / n, 1.0, 1.0
    want = sum(steps)
    grown = lambda k: sum(min(cap, k * s) for s in steps)
    if max(steps) > cap:                                                                         # too much on one spot: what is cut off goes to the rest
        while grown(hi) < want and hi < 1e9:
            hi *= 1.5
        for _ in range(100):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if grown(mid) < want else (lo, mid)
        steps = [min(cap, hi * s) for s in steps]
    out = [f[0]]
    for s in steps:
        out.append(out[-1] + s)
    if not high:
        out[-1] = 1.0
    out = [round(v, 10) for v in out]
    check(out, low, high)
    return out


def check(f, low, high):
    n = len(f) - 1
    d = [f[i + 1] - f[i] for i in range(n)]
    if min(d) < 4.99e-5 or max(d) > .2 * 200 / n or not (f[0] >= .001 if low else f[0] == 0) or not (f[-1] <= .999 + 1e-9 if high else f[-1] == 1):
        raise ValueError("not a curve Metaculus takes")


def curve(values, q):
    """values: the numbers at LEVELS."""
    s, low, high = q["scaling"], q["open_lower_bound"], q["open_upper_bound"]
    return legal(raw(values, s, (s.get("inbound_outcome_count") or 200) + 1, low, high), low, high)


def counted(q):
    """The possible answers of a question that counts something, if there are few enough to give each a chance of its own."""
    s = q["scaling"]
    n = s.get("inbound_outcome_count")
    if q["type"] != "discrete" or not n or n > 40:
        return None
    step = (s["range_max"] - s["range_min"]) / n
    names = [f"{s['range_min'] + (i + .5) * step:g}" for i in range(n)]
    return (["less"] if q["open_lower_bound"] else []) + names + (["more"] if q["open_upper_bound"] else [])


def ladder(chances, q):
    """chances: {answer: chance} for counted()."""
    total, f = chances.get("less", 0.0), []
    f.append(total)
    for n in counted(q):
        if n not in ("less", "more"):
            total += chances[n]
            f.append(total)
    return legal(f, q["open_lower_bound"], q["open_upper_bound"])


def middle(lists, weights):
    """Several lists of values at LEVELS into one."""
    return [sum(w * v[i] for v, w in zip(lists, weights)) / sum(weights) for i in range(len(LEVELS))]
