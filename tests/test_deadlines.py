"""Deadlines: the right day out of the words, the right kind of question, one vote a storyline, and nothing taken from the ending."""
import numpy as np
import pandas as pd
import pytest

from lab import deadlines as D

T = lambda s: pd.Timestamp(s, tz="UTC")


@pytest.mark.parametrize("text,day", [("Before Jan 1, 2026", "2026-01-01"), ("by December 31, 2025", "2026-01-01"), ("Before 2026", "2026-01-01"), ("in 2025", "2026-01-01"), ("Before July", "2025-07-01"), ("By February 15", "2026-02-16"), ("by the end of April 2025", "2025-05-01"), ("this year", "2026-01-01"),
                                      ("before Sep 2025", "2025-09-01"), ("by September 2025", "2025-10-01")])
def test_the_day_named(text, day):
    assert D.deadline(T("2025-03-01"), text) == T(day)


def test_a_date_that_is_over_is_passed_by():
    assert D.deadline(T("2025-03-01"), "Before 2025", "Will he resign before May 1, 2025?") == T("2025-05-01") and pd.isna(D.deadline(T("2025-03-01"), "Will he resign?", None))


def test_kinds():
    assert D.kind("Will X resign before May 1, 2025?", "Before May 1, 2025") == "event" and D.kind("How high will Bitcoin get this year?", "$125,000 or above") == "number"
    for a, b in (("Will CPI rise in May 2025?", "Above 0.3%"), ("Opalite streams by Nov 7, 2025?", "More than 275 million"), ("Will Zach be eliminated from Love Island before Jul 10, 2026?", "Zach"), ("Will X resign?", "Yes"), ("Trips in Sep 2026?", "4")):
        assert D.kind(a, b) is None


def test_storylines_and_votes():
    d = pd.DataFrame({"ticker": list("abcd"), "arm": "new", "series": ["S", "S", "Q", "R"], "event": ["1", "2", "3", "4"], "title": ["Will Bob resign before May 2025?", "Will Eve resign before May 2025?", "Will Bob resign before June 2026?", "Will Rome ban cars by 2026?"]})
    d["line"] = D.storylines(d)
    assert d.line[0] == d.line[1] == d.line[2] != d.line[3]
    assert np.allclose(D.votes(d), [1 / 3, 1 / 3, 1 / 3, 1])


def test_moments_come_from_opening_and_deadline_only():
    m = dict(D.moments(T("2025-01-01 18:00"), T("2025-03-01")))
    assert m["new"] == T("2025-01-03 17:00") and set(m) == {"new", "30", "14", "7"} and all(t < T("2025-03-01") for t in m.values())
    q = pd.DataFrame({"ticker": ["a", "b"], "result": ["yes", ""], "closed": [T("2025-01-20"), pd.NaT], "opened": T("2025-01-01 18:00"), "ends": T("2025-03-01")})
    p = pd.DataFrame([{"ticker": k, "arm": a, "at": t, "yes_bid": .3, "yes_ask": .5 if a == "14" else .34, "gap": .04} for k in "ab" for a, t in m.items()])
    d = D.looks(q, p)
    assert list(d.arm) == ["new"] and d.yes[0] == 1 and d.price[0] == pytest.approx(.32)              # once it has happened there is nothing left to forecast, and no answer is no row


def test_the_rule_and_the_falling_chance():
    assert np.allclose(D.pulled([.5, .3, .1]), [.413, .232, .073], atol=.001)
    assert D.waited(.25, 10, 10) == pytest.approx(.25) and D.waited(.25, 5, 10) == pytest.approx(.134, abs=.001) and D.waited(.25, 0, 10) == 0


def test_a_pull_is_found_and_judged():
    g = np.random.default_rng(0)
    p = g.uniform(.1, .8, 4000)
    d = pd.DataFrame({"ticker": range(4000), "arm": "new", "line": range(4000), "price": p, "yes": (g.random(4000) < D.pulled(p, .5)) * 1.})
    assert abs(D.best(d) - .5) < .15 and D.says(D.better(d, D.pulled(d.price), d.price)) == "helps clearly" and D.says(D.better(d, D.pulled(d.price, -.35), d.price)) == "no"
    b = D.fit(np.c_[np.ones(4000), D.odds(p)], d.yes.to_numpy(), D.votes(d))
    assert abs(b[0] + .5) < .15 and abs(b[1] - 1) < .15
