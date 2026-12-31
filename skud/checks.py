"""The checks. Fixed before any strategy was scored. Changing one means a new VERSION, and old results don't carry over.

On the research years:
  costs    still makes money at double trading costs, and with penny fees on a small account, with at least 100 buys
  luck     beats its random control by a margin that grows with every strategy ever tried: p <= 1 / attempts, from 5% down to one in a million. The control only draws names the strategy could have bought itself
           and beats holding its own average mix all the time, after costs, by 1.64 standard errors: a steady taste for calm or strong names is not a decision
           An idea about certain days must also beat itself: the same rule 5 to 16 trading days later in the month, where nobody must trade, and its own usual mix held at
           the end of every month, both at p <= 1%
  spy      with interest on its idle money, earns more than just holding SPY for no more risk, or makes a half-and-half mix with SPY clearly steadier than SPY alone
  eras     ahead of its random control's average in at least 3 of 4 equal stretches
  exit     if it sells early, that must beat the same strategy without it: better return for its risk, and more money or a smaller worst drop
  nudge    move each number by a quarter: at least 3 in 4 versions keep half the edge
On the sealed years, only if all of those pass, and only once per family (same signal, length and filter):
  sealed   makes money at double costs, beats just holding SPY in the same way, and beats its random control. The first family to get here needs p <= 5%, the second 2.5%, the third
           1.7% and so on down to 0.5%, because every extra try is another chance to pass by luck
Passing everything earns the word "good". It is not proof, and it is never a reason to use real money.

Every failure also gets a cause, measured from the numbers, which is what the coaches learn from.
"""
import math

import numpy as np

from . import engine as E, team as T
from .strategy import copy, dated, inside, neighbours, on, weights, _weights

VERSION = "checks-5"          # 5: the luck check compares with the strategy's own list, and with its own average mix. lab/ruler.py found the old one crooked: 28% of blind strategies on the list of ten funds passed at 5%
ORDER = ["costs", "luck", "spy", "eras", "exit", "nudge", "sealed"]
RESEARCH = 6
DRAWS = 300
CHOICES = 1.64
LATER, REASON = range(5, 17), 0.01


def tail(z):
    return 0.5 * math.erfc(z / math.sqrt(2))


def bar(attempts):
    """It stopped falling at 0.01%, which 10,000 ideas would have reached. Lowered on 31 December 2026 at 7,993, so no result was ever judged by the old floor and VERSION stays."""
    return max(1e-6, min(0.05, 1 / max(1, attempts)))


def sealed_bar(looks):
    return max(0.005, 0.05 / (looks + 1))


def _versus_random(x, held, turn, R, seed, groups):
    null, base = E.shuffled(held, turn, R, DRAWS, seed, groups=groups)
    z = float((E.sharpe(x) - null.mean()) / null.std()) if null.std() > 0 else 0.0
    return z, tail(z), base


def listed(s, m):
    """The kinds random picks stay within, split again into what the strategy may buy and what it may not. Our lists were made with hindsight, so being good compared with all other funds is no skill."""
    has = None if hasattr(m, "tables") else inside(s, m)
    return m.groups if has is None else np.asarray(m.groups) * 2 + has


def choices(x, held, R):
    """Standard errors ahead of holding its own average mix all the time. x: daily result after costs. Only decisions count."""
    d = x - (held.mean(0) * R).sum(1)
    return float(d.mean() / d.std() * math.sqrt(len(d))) if d.std() > 0 else 0.0


def right_days(s, m):
    """Is it the reason that pays? Each month's real gain, over what the same names usually make, is held against two controls that lack the reason:
      days    the same rule decided and held 5 to 16 trading days later, the average of the twelve, where nobody must trade
      names   the strategy's own usual mix held over the last days of every month, which asks if knowing WHO is behind adds anything to the time of the month
    Both are plain paired tests, month against month. (Picking one of the twelve at random for each month, as lab/monthend.py does, is too kind: the twelve overlap, so the
    picks swing less than a month really does.) Returns {control: p}, the average gain, and what the two controls made."""
    from .days import openings
    R = m.control - m.control.mean(0)
    n, at = s["hold"], openings(m.prices.index, s["filter"]["n"])
    at = at[at + max(LATER) + E.DELAY + n <= len(R)]
    if len(at) < 24:
        return {"days": 1.0, "names": 1.0}, 0.0, [0.0, 0.0]
    made = lambda a: R[a + E.DELAY:a + E.DELAY + n].sum(0)                 # what each name made in that window. What is picked is held unchanged
    then = lambda late: _weights(s, m, late=late)[at + late]
    W = then(0)
    real, usual = np.array([w @ made(a) for w, a in zip(W, at)]), np.array([W.mean(0) @ made(a) for a in at])
    other = np.mean([[w @ made(a + late) for w, a in zip(then(late), at)] for late in LATER], 0)
    p = lambda d: tail(float(d.mean() / d.std(ddof=1) * math.sqrt(len(d)))) if d.std() > 0 else 1.0
    return {"days": p(real - other), "names": p(real - usual)}, float(real.mean()), [float(other.mean()), float(usual.mean())]


def beats_spy(x, spy, cash=None):
    """Two ways to be worth having. Alone: more money than SPY, and more for its risk. Or as a partner: half in each gives at least a tenth
    more return for the risk and a smaller worst drop. Plain cash passes neither, however calm it is.
    cash: daily interest on short government bills. x should already hold the interest on its idle money. Return for risk then counts only what
    comes on top of the bills, for SPY as well, so nobody is praised for collecting interest."""
    a, b, mix = E.stats(x), E.stats(spy), E.stats((x + spy) / 2)
    if cash is not None:
        for s, y in ((a, x), (b, spy), (mix, (x + spy) / 2)):
            s["sharpe"] = float(E.sharpe(y - cash))
    alone = a["yearly"] > b["yearly"] and a["sharpe"] >= 1.05 * b["sharpe"]          # borrowing to buy more SPY is not skill
    partner = b["sharpe"] > 0 and mix["sharpe"] >= 1.1 * b["sharpe"] and mix["worst_drop"] > b["worst_drop"]
    return bool(alone or partner), {"got": a["yearly"], "need": b["yearly"], "how": "alone" if alone else "partner" if partner else None,
                                    "mix_drop": mix["worst_drop"], "spy_drop": b["worst_drop"]}


def eras(x, m, base):
    """How each quarter of history went, and what the market was doing in the worst one."""
    day, out = m.day, []
    for part, mk in zip(np.array_split(x - base, 4), np.array_split(day, 4)):
        out.append((float(part.mean()), float(np.prod(1 + mk) ** (E.YEAR / len(mk)) - 1), float(mk.std())))
    worst = min(range(4), key=lambda i: out[i][0])
    mood = "falling market" if out[worst][1] < 0.03 else "wild market" if out[worst][2] > 1.2 * float(np.median([o[2] for o in out])) else "one good spell"
    return [o[0] for o in out], mood


def research(s, m, attempts, seed):
    """m must be Market.research(): the sealed years are not in it."""
    m = on(s, m)
    R, W = m.returns, weights(s, m)
    x, held, turn = E.daily(W, R)
    buys, sells = E.orders(held)
    n, years = int(buys.sum()), len(x) / E.YEAR
    st, c = E.stats(x), []                                       # trading alone. Interest only enters the comparison with SPY and the totals shown
    full = x + E.idle(held, m.cash)
    res = {"stats": E.stats(full), "alone": st["yearly"], "checks": c, "curve": x, "sd": float(x.std()), "buys_year": n / years, "sells_year": float(sells.sum()) / years,
           "needs": E.smallest(st["yearly"], n / years, float(sells.sum()) / years, s["top"]), "cause": None}

    def step(name, ok, got, need, cause, **more):
        c.append({"check": name, "ok": bool(ok), "got": got, "need": need, **more})
        if not ok:
            res["cause"] = cause
        return ok
    two, small = E.stats(E.daily(W, R, 2 * E.COST)[0])["yearly"], E.stats(E.with_fees(x, buys, sells, E.SMALL))["yearly"]
    gross = E.stats(E.daily(W, R, 0)[0])["yearly"]
    worst = min(two, small)
    if not step("costs", worst > 0 and n >= 100, worst, 0.0, "too few trades" if n < 100 else "costs" if gross > 0 else "no signal", buys=n, small=small):
        return res
    z, p, base = _versus_random(x, held, turn, m.control, seed, listed(s, m))
    parts, mood = eras(x, m, base)
    own = choices(x, held, m.control)
    more, there = {}, True
    if dated(s):
        q, then, other = right_days(s, m)
        more, there = {**q, "then": then, "other": other}, max(q.values()) <= REASON
    if not step("luck", p <= bar(attempts) and own >= CHOICES and there, p, bar(attempts), "luck" if z >= 0.5 else "no signal", z=z, mood=mood, own=own, **more):
        return res
    ok, said = beats_spy(full, m.yardstick(), m.cash)
    if not step("spy", ok, said.pop("got"), said.pop("need"), "worse than SPY", **said):
        return res
    ahead = sum(q > 0 for q in parts)
    if not step("eras", ahead >= 3, ahead, 3, mood):
        return res
    if s["exit"]["kind"] != "none":
        t = copy(s)
        t["exit"] = {"kind": "none", "x": 0}
        plain = E.stats(E.daily(weights(t, m), R)[0])
        ok = st["sharpe"] > plain["sharpe"] and (st["yearly"] > plain["yearly"] or st["worst_drop"] > 0.9 * plain["worst_drop"])
        if not step("exit", ok, st["sharpe"] - plain["sharpe"], 0.0, "useless exit"):
            return res
    else:
        step("exit", True, None, 0.0, None)
    edge, near = float(x.mean() - base), neighbours(s)
    kept = [(k, float(E.daily(weights(t, m), R)[0].mean() - base) >= edge / 2) for k, t in near]
    share = float(np.mean([k for _, k in kept])) if kept else 0.0
    step("nudge", share >= 0.75, share, 0.75, "fragile", versions=len(near), broke=sorted({k for k, good in kept if not good}))
    return res


def team(specs, m):
    """The research checks for the team recipe. Luck is judged on the year-by-year walk, where nothing is known in advance."""
    W, a, leads, ahead = T.walk(specs, m, whole=True)
    x, ahead, spy = E.daily(W, m.returns)[0][a:], ahead[a:], m.yardstick()[a:]
    st, c = E.stats(x), []
    held = E.daily(W, m.returns)[1]
    buys, sells = E.orders(held)
    x = x + E.idle(held, m.cash)[a:]
    st = E.stats(x)
    n, sold, years = int(buys[a:].sum()), int(sells[a:].sum()), len(x) / E.YEAR
    two = E.stats(E.daily(W, m.returns, 2 * E.COST)[0][a:])["yearly"]
    z = float(ahead.mean() / ahead.std() * math.sqrt(len(ahead))) if ahead.std() > 0 else 0.0
    ok, said = beats_spy(x, spy, m.cash[a:])
    parts = [float(q.mean()) for q in np.array_split(ahead, 4)]
    c = [{"check": "costs", "ok": bool(two > 0), "got": two, "need": 0.0, "buys": n}, {"check": "luck", "ok": bool(tail(z) <= T.NEED), "got": tail(z), "need": T.NEED, "z": z},
         {"check": "spy", "ok": ok, **said}, {"check": "eras", "ok": sum(q > 0 for q in parts) >= 3, "got": sum(q > 0 for q in parts), "need": 3}]
    return {"stats": st, "checks": c, "sd": float(x.std()), "buys_year": n / years, "sells_year": sold / years, "spy_year": E.stats(spy)["yearly"],
            "needs": E.smallest(st["yearly"], n / years, sold / years, 20), "cause": next((k["check"] for k in c if not k["ok"]), None),
            "pick": T.pick(leads, leads.shape[1]), "first": a, "rough": float(np.percentile(x, 1)),
            "line": [round(float(v), 4) for v in np.cumprod(1 + np.r_[np.zeros(a), x])[np.linspace(0, len(W) - 1, 90).astype(int)]]}


def sealed(s, m, seed, looks=0):
    """Opens the sealed years. Signals may look back into research years; only sealed days are scored."""
    m = on(s, m)
    W, a = weights(s, m), int(m.prices.index.searchsorted(m.sealed_from))
    x, held, turn = E.daily(W, m.returns)
    two = E.stats(E.daily(W, m.returns, 2 * E.COST)[0][a:])["yearly"]
    z, p, _ = _versus_random(x[a:], held[a:], turn[a:], m.control[a:], seed, listed(s, m))
    full = x + E.idle(held, m.cash)
    better, said = beats_spy(full[a:], m.yardstick()[a:], m.cash[a:])
    return {"check": "sealed", "ok": bool(p <= sealed_bar(looks) and two > 0 and better), "spy": said, "got": p, "need": sealed_bar(looks), "z": z, "stats": E.stats(full[a:])}
