import numpy as np
import pandas as pd

from lab import bythen_past as P

T = lambda s: pd.Timestamp(s, tz="UTC")


def q(ticker, title, opened="2025-03-01T15:00:00Z", **k):
    return {"ticker": ticker, "event_ticker": ticker.rsplit("-", 1)[0], "title": title, "open_time": opened, "can_close_early": True, "yes_sub_title": "", "rules_primary": "", **k}


def test_deadlines_are_read_from_words():
    assert P.deadline("Will X resign before Jun 5, 2025?") == T("2025-06-05") and P.deadline("Fired by March 2026?") == T("2026-03-31")
    assert P.deadline("", None, "If X happens before Jan 1, 2027, then yes") == T("2027-01-01") and P.deadline("Out before 2026?") == T("2026-01-01") and P.deadline("Will it rain?") is None


def test_only_questions_whose_answers_are_all_in():
    rows = [q("KXA-1", "Will A resign before Jun 5, 2025?"), q("KXB-1", "Will B resign before Jan 1, 2027?"), q("KXC-1", "Will C resign before Mar 6, 2025?"), q("KXD-1", "Will D win before Jun 5, 2025?")]
    d = P.wanted(rows, {f"KX{k}": "Politics" for k in "ABCD"})
    assert set(d.ticker) == {"KXA-1"} and list(d["at"]) == [T("2025-03-02 17:00"), T("2025-03-08 17:00")]


def test_the_ending_isn_t_used_to_choose():
    a, b = q("KXA-1", "Will A resign before Jun 5, 2025?"), q("KXA-1", "Will A resign before Jun 5, 2025?", close_time="2025-03-03T00:00:00Z", volume_fp="9", status="finalized", result="yes")
    assert P.wanted([a], {"KXA": "Politics"}).equals(P.wanted([b], {"KXA": "Politics"}))


def test_price_votes_and_verdict():
    d = pd.DataFrame({"arm": "day", "ticker": list("abcd"), "event": list("eefg"), "series": list("sstu"), "title": ["Will A resign by May 2025", "Will A resign by June 2025", "Will the king visit Mars by May 2025", "Will it snow by May 2025"],
                      "at": T("2025-03-02 17:00"), "opened": T("2025-03-01"), "yes_bid": [.3, .46, .3, .3], "yes_ask": [.34, .5, .45, .33], "no_pay": [.7, .54, .7, .8]})
    d["gap"] = d.yes_ask - d.yes_bid
    f = P.fair(d)
    assert list(f.ticker) == ["a", "b"] and list(P.votes(f).ticker) == ["b"]
    g = np.random.default_rng(0)
    b = pd.DataFrame({"paid": .5, "won": (g.random(400) < .75).astype(float), "opened": T("2025-03-01")})
    assert P.told(b)["says"].startswith("holds") and P.told(b.assign(won=1 - b.won))["says"].startswith("not worth") and P.told(b.assign(won=np.nan))["unsettled"] == 400
