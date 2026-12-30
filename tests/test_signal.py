"""Kalshi's odds and funds, made up: no rule may see what comes later, and an effect that is there must be found."""
import numpy as np
import pandas as pd

from lab import breaker as L, signalmill as G

DAYS = pd.bdate_range("2021-07-01", "2026-01-30")


def world(effect=0.0, seed=0):
    g, n = np.random.default_rng(seed), len(DAYS)
    sig = pd.DataFrame({k + w: g.normal(0, 2, n) for k in G.DAYS for w in ("", "night")}, DAYS)
    own = {}
    for f in G.FUNDS:
        night, day = g.normal(0, .004, n), g.normal(0, .008, n)
        if f == "tlt":
            night = night + effect * (sig.fed.shift(1) < -1).to_numpy()
        c = 100 * np.cumprod((1 + night) * (1 + day))
        own[f] = pd.DataFrame({"o": c / (1 + day), "h": c, "l": c, "c": c}, DAYS)
    return own, sig


def test_nothing_sees_the_future():
    own, sig = world()
    cut = 700
    own2, sig2 = {f: d.copy() for f, d in own.items()}, sig.copy()
    for f in own2: own2[f].iloc[cut:] *= 3
    sig2.iloc[cut + 1:] = 9.0
    for x in G.lines(G.LIST.read_text(encoding="utf-8")):
        a, b = G.held(x, own, sig), G.held(x, own2, sig2)
        assert a.iloc[:cut + 1].equals(b.iloc[:cut + 1]), x["name"]                 # what is held on day `cut` was decided without that day's prices, or anything later
    sig3 = sig.copy(); sig3.iloc[cut] = 9.0                                           # today's odds may move what is held tomorrow, not today, except overnight odds for a purchase at the opening
    x = {"when": "close", "funds": "tlt", "rule": "fed < -1"}
    assert G.held(x, own, sig).iloc[cut].equals(G.held(x, own, sig3).iloc[cut])
    day = {"when": "open", "funds": "tlt", "rule": "fed < -1"}
    assert G.held(day, own, sig).iloc[cut].equals(G.held(day, own, sig3).iloc[cut])


def test_an_effect_is_found_and_noise_isnt():
    x = {"name": "a", "way": "b", "when": "close", "funds": "tlt", "rule": "fed < -1", "why": "c"}
    first, exam, hidden = G.steps(*world(.008))
    assert first(x)[0]["z"] > 3 and exam(x)["p"] < .02 and exam(x)["ahead"] > .1
    e = [G.book(x, *world(0, s), G.START, G.EXAM)[0].extra for s in range(40)]
    assert abs(np.mean([v.mean() / v.std() * len(v) ** .5 for v in e])) < .5 and G.steps(*world())[0]({**x, "rule": "fed < -90"}) == "only 0 days held"
    e = G.echo(*world(.008))
    assert e["fed"]["tlt"][1] < -.12 and abs(e["fed"]["spy"][1]) < .12
    run, _ = L.funds(G, world(.008))
    assert len(run(x)) > 300 and run(x).extra.mean() > 3 * abs(run(x, wait=3).extra.mean())


def test_costs():
    own, sig = world()
    d = G.book({"when": "open", "funds": "tlt", "rule": "fed > -99"}, own, sig, G.START, G.EXAM)[0]
    assert np.allclose(d.fee, 2 * G.COST)
    d = G.book({"when": "close", "funds": "tlt", "rule": "fed > -99"}, own, sig, G.START, G.EXAM)[0]
    assert d.fee.sum() < 1e-9


def test_changes_of_odds():
    t = lambda d, h: pd.Timestamp(f"2024-03-{d:02} {h:02}:00", tz="UTC")
    q = pd.DataFrame([("A", t(4, 15), .40, 100, 1), ("A", t(5, 15), .50, 300, 1), ("A", t(5, 19), .90, 999, 1), ("B", t(4, 15), .60, 10, -1), ("B", t(5, 16), .70, 100, -1), ("C", t(5, 16), .20, 500, 1)], columns=["ticker", "hour", "p", "n", "way"])
    got = G.changes(q, pd.DatetimeIndex([t(4, 19), t(5, 19), t(6, 19)]))
    assert np.isclose(got.iloc[1], (10 * 300 - 10 * 100) / 400)                       # C is new, so it has no change, and the trades of 19:00 come too late
    assert np.isclose(got.iloc[2], 40)


def test_which_way_a_question_points():
    assert G.sign("Fed funds rate?", "Above 5.25%", "FED") == 1 and G.sign("x", "2.0% or lower", "CPI") == -1 and G.sign("Will the Fed cut?", "Cut 25bps", "KXFEDDECISION") == -1 and G.sign("x", "Hike 25bps", "KXFEDDECISION") == 1
    assert G.sign("Recession in 2024?", "In 2024", "RECSSNBER") == 1 and G.sign("CPI?", "3.1%", "CPI") == 0
