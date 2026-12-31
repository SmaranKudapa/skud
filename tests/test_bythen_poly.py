import numpy as np
import pandas as pd

from lab import bythen_poly as P

T = lambda s: pd.Timestamp(s, tz="UTC")
AT = T("2026-08-05 17:00")
S = int(AT.timestamp())


def world(n, lean, seed=0):
    """n storylines with nothing in common. Yes is priced at p and comes true with p - lean. "No" costs a cent more than 1 - p."""
    g = np.random.default_rng(seed)
    p = g.uniform(.25, .75, n)
    name = ["".join(g.choice(list("bcdfghklmnprstvz"), 9)) for _ in range(n)]
    return pd.DataFrame({"arm": "week", "ticker": name, "event": name, "series": name, "title": [f"Will {a} resign by August 31?" for a in name], "at": [AT - pd.Timedelta(days=int(k)) for k in g.integers(0, 150, n)], "seen": p, "paid": 1 - p + .01,
                         "won": (g.random(n) >= p - lean).astype(float)})


def test_a_blind_world_gives_nothing():
    says = [P.told(P.votes(world(300, 0, s)), "week") for s in range(25)]
    assert sum(x["says"].startswith("holds") for x in says) <= 1 and abs(np.mean([x["gain"] for x in says]) + 2.6) < 1.2


def test_a_planted_gain_is_found():
    says = [P.told(P.votes(world(300, .15, s)), "week") for s in range(20)]
    assert sum(x["says"].startswith("holds") for x in says) >= 19 and abs(np.mean([x["gain"] for x in says]) - 12.4) < 1.5
    assert P.told(P.votes(world(20, .15)), "week")["says"] == "too few to tell"


def test_deadlines():
    o, e = T("2025-11-20"), T("2030-01-01")
    for title, day in (("Out by March 31?", "2026-03-31"), ("Out by December 31?", "2025-12-31"), ("Out in January?", "2026-01-31"), ("Out before 2027?", "2027-01-01"), ("Out by end of 2026?", "2026-12-31"), ("Out by June 5, 2026?", "2026-06-05"),
                       ("Out before February?", "2026-02-01"), ("Out in Q1 2026?", "2026-03-31"), ("Out by the end of March?", "2026-03-31")):
        assert P.deadline(title, o, e) == T(day), title
    assert P.deadline("Out soon?", o, e) == e


def test_nothing_looks_ahead():
    old = [(S - 7000, .40, False, 50), (S - 100, .42, True, 50)]
    late = [(S + 60, .30, True, 5), (S + 90, .30, False, 500), (S + 120, .30, True, 50), (S + 200, .41, True, 30), (S + 300, .60, True, 30)]
    assert P.deal(old, S) == (.42, None)                                                                # what is seen comes from before, too small, the wrong side and too dear don't fill
    seen, paid = P.deal(old + late, S)
    assert seen == .42 and abs(paid - .59) < 1e-9
    assert P.deal(old + late + [(S + 7 * 3600, .99, True, 999)], S) == (seen, paid) and P.deal(late, S) == (None, None)
    points = [{"timestamp": S - 6 * 3600, "price": .4, "resolution_seconds": 10800}, {"timestamp": S - 3600, "price": .9, "resolution_seconds": 10800}, {"timestamp": S - 4000, "price": 0.0, "resolution_seconds": 0}]
    assert P.before(points, S) == .4 and P.before(points[1:], S) is None                                # neither an unfinished piece nor the point with the answer


def m(**k):
    return {"question": "Will A resign by August 31?", "outcomes": '["Yes", "No"]', "acceptingOrdersTimestamp": "2026-07-20T10:00:00Z", "endDate": "2026-08-31T00:00:00Z", "conditionId": "c", "clobTokenIds": '["y", "n"]', "slug": "will-a-resign-by-august-31", **k}


def test_the_answer_only_removes_what_was_closed_by_then():
    q = lambda **k: P.looks(pd.DataFrame([P.question(m(**k), {"id": 1})]))
    a, b = q(), q(closed=True, outcomePrices='["1", "0"]', closedTime="2026-07-25 06:03:37+00")
    assert list(a.arm) == ["week", "day"] and list(b.arm) == ["day"] and b.won.iloc[0] == 0 and np.isnan(a.won.iloc[0]) and a.new.all()
    assert list(a["at"]) == [T("2026-07-27 17:00"), T("2026-07-21 17:00")]
    assert P.question(m(question="Will A win by August 31?"), {"id": 1}) is None and P.question(m(question="Will A resign by December 31?"), {"id": 1}) is None


def test_the_choice_of_a_storyline_ignores_answers_and_fills():
    d = world(200, 0)
    d["event"] = d.series = [f"e{k // 2}" for k in range(200)]
    d["at"] = AT
    a = P.votes(d)
    assert len(a) == 100 and a.index.equals(P.votes(d.assign(won=1 - d.won)).index) and a.index.equals(P.votes(d.assign(paid=np.nan)).index)
    d["at"] = [AT + pd.Timedelta(days=k % 2) for k in range(200)]
    assert len(P.votes(d)) == 100 and len(P.votes(d.assign(paid=np.nan))) == 200                        # what wasn't filled may be tried again


def test_bets_of_one_story_are_not_many():
    g = np.tile([1., -1.], 50)
    assert P.error(np.repeat([1., -1.], 50), np.repeat([0, 1], 50)) > 5 * P.error(g, range(100))
    f = P.families(["Will Iran strike Israel by June 30?", "Will Iran strike Qatar by July 31?", "Will the king abdicate by May 1?"])
    assert f[0] == f[1] != f[2]
