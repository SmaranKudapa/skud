"""The rules for new betting ideas (lab/fresh.py): luck must not get through more often than promised, a real lead must, and nothing may know what comes later."""
import json

import numpy as np
import pandas as pd
import pytest

from lab import bets as B, fresh as F, line

T0 = pd.Timestamp("2025-07-01", tz="UTC")
RATES = {"2020-01-31": 4.0, "2027-12-31": 4.0}


def made(g, n, edge=0.0, start=T0, days=300, together=1, wait=1.5):
    """Bets at random prices. together: how many share one coin. wait: the longest a bet stays open, so that many overlap."""
    paid, at = np.round(g.uniform(.2, .8, n), 2), np.sort(g.uniform(0, days, n))
    coin = np.repeat(g.random(n // together + 1), together)[:n]
    cost = paid + B.fee(paid)
    at = start + pd.to_timedelta(at, unit="D")
    return pd.DataFrame({"at": at, "bought": at, "closed": at + pd.to_timedelta(np.repeat(g.uniform(.5, wait, n // together + 1), together)[:n], unit="D"), "paid": paid, "won": (coin < cost + edge).astype(float)})


def test_luck_hardly_ever_makes_fifty():
    g = np.random.default_rng(1)
    top = np.array([F.evidence(made(g, 240)).money.max() for _ in range(1000)])
    assert np.mean(top >= F.PROOF) <= .02 and np.mean(top >= 10) <= .1


def test_bets_that_share_an_answer_and_wait_long_dont_count_as_many():
    g, top = np.random.default_rng(1), []
    for _ in range(300):                                                                     # six bets on each answer, bought at different moments of its last week, all settled together
        close, coin = np.repeat(g.uniform(10, 310, 50), 6), np.repeat(g.random(50), 6)
        at, paid = T0 + pd.to_timedelta(close - g.uniform(.2, 7, 300), unit="D"), np.round(g.uniform(.2, .8, 300), 2)
        d = pd.DataFrame({"bought": at, "closed": T0 + pd.to_timedelta(close, unit="D"), "paid": paid, "won": (coin < paid + B.fee(paid)).astype(float)})
        top.append(F.evidence(d, F.waits(d)[0]).money.max())
    assert np.mean(np.array(top) >= F.PROOF) <= .035
    d = made(g, 60, .3).assign(round=0)
    assert len(F.evidence(d)) == 1 and F.evidence(d).money.iloc[0] < 3                         # said to be one round, so one bet


def test_rounds_can_only_be_made_longer():
    d, end = made(np.random.default_rng(9), 200), T0 + pd.Timedelta(days=400)
    assert len(F.ripe(d.assign(round=d["at"].dt.year * 12 + d["at"].dt.month), end, d)) == 200
    with pytest.raises(ValueError):
        F.ripe(d.assign(round=range(200)), end, d)


def test_the_money_adds_up():
    at = T0 + pd.to_timedelta([0, 1, 2, 2], unit="D")
    d = pd.DataFrame({"at": at, "bought": at, "paid": [.5, .5, .4, .4], "won": [1., 0., 1., 1.]})
    c = d.paid + B.fee(d.paid)
    e, gain = F.evidence(d), d.won - c
    assert list(e.n) == [1, 2, 4] and np.isclose(e.money.iloc[-1], np.mean([(1 + s * gain[0]) * (1 + s * gain[1]) * (1 + s * (gain[2] + gain[3])) for s in F.STAKES]))
    many = pd.DataFrame({"at": T0, "bought": T0, "paid": [.5] * 500, "won": 0.0})
    assert np.isclose(F.evidence(many).money.iloc[0], 1 - F.OPEN)                             # a whole round lost costs nine tenths, never more


def test_a_real_lead_is_proven_and_a_small_sample_is_not():
    g = np.random.default_rng(2)
    assert np.mean([F.prove(made(g, 500, .1))["ok"] for _ in range(60)]) > .8
    assert not any(F.prove(made(g, 90, .4))["ok"] for _ in range(20))                        # under 100 bets, however good


def test_later_bets_dont_change_what_was_known():
    d = made(np.random.default_rng(3), 300, .05)
    other = d.copy()
    other.loc[200:, ["won", "paid"]] = [0.0, .9]
    a, b = F.evidence(d), F.evidence(other)
    same = a.n <= 199
    assert same.sum() > 50 and np.allclose(a[same], b[same])


def test_young_bets_wait_until_all_of_them_can_be_settled():
    d, old = made(np.random.default_rng(4), 200, days=100, wait=20), made(np.random.default_rng(5), 200, wait=20)
    end = T0 + pd.Timedelta(days=60)
    days, longest = F.waits(old)
    kept = F.ripe(d, end, old)
    assert len(kept) and (kept.closed <= end + pd.Timedelta(days=1)).all() and kept["at"].max() < end - longest
    more = F.ripe(d, end + pd.Timedelta(days=5), old)                                        # what counted once is counted the same way later
    a, b = F.evidence(kept, days), F.evidence(more, days)
    assert np.allclose(a, b.iloc[:len(a)])


def test_new_months_are_not_touched_before_the_first_step():
    g = np.random.default_rng(6)
    never = lambda: pytest.fail("the new months were opened")
    bad = F.verdict(made(g, 400, -.05, T0 - pd.Timedelta(days=400)), never, RATES)
    assert bad["sealed"] is None and "follow" not in bad


def test_an_idea_is_followed_until_it_is_proven_or_its_year_is_over():
    g, today = np.random.default_rng(7), pd.Timestamp("2027-01-05", tz="UTC")
    early, good, flat = made(g, 400, .15, T0 - pd.Timedelta(days=400), 350), made(g, 600, .15), made(g, 60, 0)
    end = T0 + pd.Timedelta(days=400)
    x = F.verdict(early, lambda: (flat, end), RATES, today=today)
    assert x["sealed"] is None and x["follow"]["until"] == "2028-01-05"
    y = F.verdict(early, lambda: (good, end), RATES, x, today + pd.Timedelta(days=30))
    assert y["sealed"]["ok"] and y["follow"]["began"] == x["follow"]["began"]
    assert not F.verdict(early, lambda: (flat, end), RATES, x, today + pd.Timedelta(days=370))["sealed"]["ok"]
    failed = {**y, "sealed": {**y["sealed"], "ok": False}}
    assert F.verdict(early, lambda: pytest.fail("asked twice"), RATES, failed)["sealed"] == failed["sealed"]      # a verdict stands


def test_what_passed_is_followed_and_said_to_have_stopped():
    g, passed = np.random.default_rng(17), pd.Timestamp("2027-02-01", tz="UTC")
    early = made(g, 400, .15, T0 - pd.Timedelta(days=400), 350)
    before = {"sealed": {"ok": True, "at": passed.isoformat(), "checks": []}, "follow": {"began": "2027-01-05T00:00:00+00:00"}}
    old, end = made(g, 300, .15, passed - pd.Timedelta(days=100), 99), passed + pd.Timedelta(days=300)
    go = lambda edge, n=300: F.verdict(early, lambda: (pd.concat([old, made(g, n, edge, passed + pd.Timedelta(days=1), 200)]), end), RATES, before, end)
    good, bad, few = go(.15), go(-.15), go(-.15, 60)
    assert good["sealed"] == bad["sealed"] == before["sealed"]                               # the verdict stays
    assert good["after"]["n"] == 300 and not good["stopped"] and bad["stopped"] and not few["stopped"]


def test_a_changed_idea_may_only_use_later_days(tmp_path, monkeypatch):
    g = np.random.default_rng(8)
    (tmp_path / "data").mkdir()
    monkeypatch.setattr(F, "ROOT", tmp_path)
    monkeypatch.setattr(F.bills, "rates", lambda: RATES)
    seen, real = [], F.ripe
    monkeypatch.setattr(F, "ripe", lambda d, end, early: seen.append(d["at"].min()) or real(d, end, early))
    F.run("x", "X", made(g, 400, .15, T0 - pd.Timedelta(days=400), 350), lambda: (made(g, 600, .1), T0 + pd.Timedelta(days=400)), ["All"], [lambda d: d.paid > 0], since="2025-12-01")
    out = json.loads((tmp_path / "data" / "lab-x.json").read_text())
    assert seen[0] >= pd.Timestamp("2025-12-01", tz="UTC") and out["kind"] == "bets" and out["line"] == [] and out["follow"]["need"] == 50


def test_ideas_on_trial_come_back_every_four_weeks(tmp_path):
    (tmp_path / "lab").mkdir()
    (tmp_path / "data").mkdir()
    (tmp_path / "lab" / "queue.txt").write_text("a\nb\nc\nd\n")
    (tmp_path / "lab" / "queue-stocks.txt").write_text("")
    old, new = "2026-01-01T00:00:00Z", pd.Timestamp.now(tz="UTC").strftime("%Y-%m-%dT%H:%M:%SZ")
    (tmp_path / "lab" / "queue.txt").write_text("a\nb\nc\nd\ne\nf\n")
    for k, x in {"e": {"at": old, "follow": {"until": "x"}, "sealed": {"ok": True}}, "f": {"at": old, "follow": {"until": "x"}, "sealed": {"ok": False}}, "a": {"at": old}, "b": {"at": old, "follow": {}, "sealed": None}, "c": {"at": old, "follow": {"until": "x"}, "sealed": None}, "d": {"at": new, "follow": {"until": "x"}, "sealed": None}}.items():
        (tmp_path / "data" / f"lab-{k}.json").write_text(json.dumps(x))
    assert [i["id"] for i in line.waiting(tmp_path)[0]] == ["c", "e"]


def test_a_kind_is_only_given_up_on_much_evidence():
    from lab import signal_map as G
    g = np.random.default_rng(10)
    of = lambda n, spread: G.kind("x", "bets", [(float(z), str(i), None) for i, z in enumerate(g.normal(0, spread, n))])
    assert of(400, 1.0)["stop"] and not of(40, 1.0)["stop"] and not of(120, 1.9)["stop"]


def test_good_news_that_comes_early_fools_nobody():
    """Fair prices, but "yes" is known after two days and "no" only after twenty. Looked at every week, with only the settled bets in hand, as our data has them."""
    g, high, naive = np.random.default_rng(11), 0, 0
    late = lambda d: d.assign(closed=d["bought"] + pd.to_timedelta(np.where(d.won == 1, 2, 20), unit="D"))
    old = late(made(g, 300, start=T0 - pd.Timedelta(days=400)))
    days = F.waits(old)[0]
    for _ in range(100):
        d = late(made(g, 1500))
        looks = [T0 + pd.Timedelta(days=int(k)) for k in range(30, 300, 30)]
        high += any(len(e := F.evidence(F.ripe(d[d.closed <= end], end, old), days)) and e.money.max() >= F.PROOF for end in looks)
        naive += any(F.evidence(d[d.closed <= end], 1).money.max() >= F.PROOF for end in looks)
    assert high <= 3 and naive > 30                                                          # measured: 0 of 100, and 49 without the waiting


def test_months_that_related_ideas_have_opened_ask_for_more():
    d = made(np.random.default_rng(2), 600, .07)
    usual, worn = F.prove(d), F.prove(d, need=F.PROOF * 2)
    assert usual["ok"] and 50 <= usual["money"] < worn["money"] and worn["money"] >= 100 and worn["bets"] >= usual["bets"]
    early, end = made(np.random.default_rng(4), 400, .15, T0 - pd.Timedelta(days=400)), T0 + pd.Timedelta(days=400)
    x = F.verdict(early, lambda: (made(np.random.default_rng(5), 150), end), RATES, today=T0 + pd.Timedelta(days=401), need=100)
    assert x["follow"]["need"] == 100
