"""The attacks, on made-up industries: a real pattern must survive and an accident must not."""
import numpy as np
import pandas as pd

from lab import pickmill as P, stress as T


def world(edge=0.0, seed=0):
    g = np.random.default_rng(seed)
    days = pd.bdate_range("1994-01-01", "2024-12-31")
    market = g.normal(.0004, .01, len(days))
    r = pd.DataFrame(market[:, None] + g.normal(0, .008, (len(days), 40)), days, [f"i{k}" for k in range(40)])
    if edge:
        top = r.shift(1).rank(axis=1) > 35
        r = r + top * edge
    return T.World(r, pd.Series(.0001, days), pd.Series(market, days))


def test_the_rule_is_the_one_that_passed():
    want = "rank(rank(total(r - m, 250)) - rank(lag(total(r - m, 250), 250))) * less(0 * r, total(m, 250)) + rank(-spread(r, 120)) * (1 - less(0 * r, total(m, 250)))"
    assert T.rule()["rule"] == want


def test_same_numbers_as_the_mill():
    w = world()
    x = T.rule("total(r, 20)", best=4)
    a, b = w.look(x), P.seen(P.look({**x, "funds": list(w.r)}, w.own, w.r, w.idle, T.FROM, T.END))
    assert a == b


def test_attacks():
    w = world(.002)
    d = w.lead(w.held(T.rule("r", best=5, hold=1)).shift(-1).fillna(0))                     # bought at once, as only here one can
    y = T.years(d)
    assert y["ok"] and len(y["stretches"]) == 5 and len(y["best years"]) == 3
    n = world(seed=3)
    m = T.moments(n, 40)
    assert 0 <= m["as good"] <= 1 and abs(m["real"] - n.look(T.rule())["ahead"]) < .02        # the parts put together are the rule, but for the days on which it changes sides
    assert len(T.neighbours(n)) == 24


def test_followed_from_its_first_day_on():
    from lab import watch
    g = np.random.default_rng(1)
    days = pd.bdate_range("2024-05-01", "2027-03-31")
    c = pd.DataFrame(50 * np.cumprod(1 + g.normal(.0004, .01, (len(days), len(T.FUNDS))), 0), days, T.FUNDS)
    before = watch.newly_strong(c[:"2026-12-31"])
    assert before["gain"] is None and len(before["now"]) == 5
    after = watch.newly_strong(c)
    assert after["used"] == len(pd.bdate_range("2027-01-01", "2027-03-31")) and abs(after["ahead"]) < .2
    s = watch.summary([], [], pd.Timestamp("2026-12-30"), fresh=before)["ideas"][-1]
    assert s["id"] == "fresh" and s["next"].startswith("Holding mostly ")
