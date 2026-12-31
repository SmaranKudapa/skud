"""The judges on trial: blind rules and fair prices must not get through more often than stated. Each of these fails on the code from before 31 December 2026."""
import json
import math

import numpy as np
import pandas as pd
import pytest

from lab import bets as B, clock, fundmill, later, oddsmill, pickmill, proof, timing, worldquant as Q
from skud import engine as E, market, team


def wild(g, n):
    """Returns with calm and wild spells, and nothing to know about them."""
    h = np.zeros(n)
    for t, e in enumerate(g.standard_normal(n)):
        h[t] = .985 * h[t - 1] + .17 * e
    return .009 * np.exp(h / 2) * g.standard_normal(n)


def test_holding_in_wild_times_is_no_skill():
    g, got = np.random.default_rng(1), []
    for _ in range(300):
        r = wild(g, 1500)
        w = pd.Series(r).rolling(20).std().shift(2).fillna(0).to_numpy()
        p, x = (w > np.quantile(w, .85)).astype(float)[:, None], (r - r.mean())[:, None]
        got.append((fundmill.luck(p, x), clock.luck(p, x)))
    assert (np.array(got) <= .01).mean(0).max() <= .03 and (np.array(got) <= .05).mean(0).min() > .01


def test_a_real_month_end_is_found():
    g, days = np.random.default_rng(2), pd.bdate_range("2013-01-01", "2022-12-31")
    p, got = (fundmill.calendar(days).left < 4).to_numpy(float)[:, None], []
    for _ in range(100):
        r = wild(g, len(days))[:, None] + .0015 * p
        got.append(fundmill.luck(p, r - r.mean()))
    assert np.mean(np.array(got) <= .01) > .45


def test_wild_seasons_are_no_skill_either(monkeypatch):
    monkeypatch.setattr(timing, "SHUFFLES", 400)
    g, got, rows = np.random.default_rng(3), [], {y: np.arange(y * 250 + 100, y * 250 + 190) for y in range(18)}
    for _ in range(400):
        r = 2 * wild(g, 4500)
        w = pd.Series(r).rolling(20).std().shift(2).fillna(0).to_numpy()
        got.append(timing.luck((w > np.quantile(w, .8)).astype(float), r, rows)[0])
    assert np.mean(np.array(got) <= .01) <= .028


def test_open_bets_do_not_fool_the_doubter():
    """Yes is known early, no only at the end. Every price is fair, and the number is looked at every ten days."""
    g, high = np.random.default_rng(4), 0
    for _ in range(60):
        rows = []
        for t in range(150):
            for _ in range(3):
                p = g.uniform(.2, .8)
                yes = int(g.random() < p)
                rows.append((t, t + int(g.integers(1, 60)) if yes else t + 60, p, yes))
        high += max(proof.proof([(a, b if b <= t else None, p, w if b <= t else None) for a, b, p, w in rows if a <= t]) for t in range(10, 211, 10)) >= 100
    assert high <= 2
    assert proof.proof([(1, None, .5, None)]) == .75 and proof.proof([(1, 1, .5, 1)]) == 1.25 and proof.proof([(1, 3, .5, 1), (2, 2, .5, 0)]) == round(.75 * .75 + .5, 3)
    assert proof.proof([("2026-01-01", proof.OPEN, .5, 1)]) == 1.25


def test_favourites_that_never_lost_yet_are_not_sure():
    g, got = np.random.default_rng(5), []
    for _ in range(1500):
        w = (g.random(300) < .97).astype(float)
        got.append(oddsmill.seen(pd.DataFrame({"at": np.arange(300) // 3, "gain": (w - .97) * 100, "cost": 0.0, "q": .97}))["z"])
    assert np.mean(np.array(got) > 2.326) <= .015


def test_a_second_look_stands_on_its_own(monkeypatch):
    """Old bets that were lucky enough to be looked at again can't carry the new ones."""
    def made(start, n, z):
        win = round(n / 2 + z * math.sqrt(n) / 2)
        at = pd.date_range(start, periods=n, freq="6h", tz="UTC")
        won = np.random.default_rng(6).permutation(np.r_[np.ones(win), np.zeros(n - win)])
        return pd.DataFrame({"at": at, "bought": at, "closed": at + pd.Timedelta(hours=3), "paid": .5 - .0175, "won": won})
    out = []
    monkeypatch.setattr(later.bills, "rates", lambda: {})
    monkeypatch.setattr(later, "publish", lambda id, name, labels, note, test: out.append(test({})))
    monkeypatch.setattr(B, "tried", lambda id: 33)
    later.verdict("t", "t", made("2022-01-01", 1000, 3.5), made("2026-02-01", 1000, 1.9))
    later.verdict("t", "t", made("2022-01-01", 1000, 3.5), made("2026-02-01", 1000, 3.6))
    luck = [r["checks"][1] for r in out]
    assert luck[0]["got"] < luck[0]["need"] and not luck[0]["ok"] and luck[1]["ok"]


def test_a_list_picked_with_hindsight_is_no_skill_of_the_team(monkeypatch):
    names = [f"N{i}" for i in range(40)]
    monkeypatch.setitem(market.LISTS, "picked", names[:10])
    g, days, now_, before = np.random.default_rng(7), pd.bdate_range("2010-01-01", periods=1600), [], []
    monkeypatch.setattr(team, "weights", lambda s, m: s["W"])
    for _ in range(12):
        r = .01 * g.standard_normal((1600, 1)) + .01 * g.standard_normal((1600, 40))
        r[:, :10] += .0008
        m, specs = market.Market(pd.DataFrame(100 * np.cumprod(1 + r, 0), days, names), "x", "2090-01-01"), []
        for _ in range(12):
            W = np.zeros(r.shape)
            for t in range(0, 1600, 21):
                W[t:t + 21, g.choice(10, 3, replace=False)] = 1 / 3
            specs.append({"pool": "picked", "top": 3, "W": W})
        W, a, _, ahead = team.walk(specs, m, whole=True)
        z = lambda x: x.mean() / x.std() * math.sqrt(len(x)) if x.std() > 0 else 0.0
        now_.append(z(ahead[a:]))
        before.append(z(team.lead(W, m)[1][a:]))
    assert np.mean(before) > .8 and np.mean(now_) < .5


def test_moving_with_the_market_is_no_skill():
    g, n = np.random.default_rng(8), 1000
    market_ = g.standard_normal(n)
    market_ = .001 + .01 * (market_ - market_.mean())
    d = pd.DataFrame({"lead": .3 * market_ + .001 * g.standard_normal(n), "fee": 0.0, "market": market_}, pd.bdate_range("2017-01-02", periods=n))
    assert d.lead.mean() / d.lead.std() * math.sqrt(n) > 2 and abs(Q.clean(d).mean() / Q.clean(d).std() * math.sqrt(n)) < 2 and Q.clean(d).corr(d.market) < 1e-9
    assert Q.clean(d.drop(columns="market")).equals(d.lead) and Q.clean(d.assign(lead=d.lead + .001)).mean() > .0009          # a real lead stays


def test_a_lead_that_remembers_yesterday_is_not_twice_as_sure():
    g, z = np.random.default_rng(9), []
    for _ in range(1500):
        e = g.standard_normal(1100)
        for t in range(1, 1100):
            e[t] += .3 * e[t - 1]
        z.append(e[100:].mean() / pickmill.swing(e[100:]) * math.sqrt(1000))
    assert np.mean(np.array(z) > 2.326) <= .025


def test_a_taste_for_jumpy_names_does_not_prove_itself():
    g, p = np.random.default_rng(10), []
    for _ in range(250):
        r = .0004 + .008 * g.standard_normal((120, 1)) + np.r_[np.full(8, .03), np.full(32, .01)] * g.standard_normal((120, 40))
        W = np.zeros((120, 40))
        W[:, g.choice(8, 3, replace=False)] = 1 / 3
        p.append(E.names_only(W, r, np.zeros(40, int), 200, 1))
    assert np.mean(np.array(p) <= .05) <= .10


# ---- the attack of the evening of 31 December 2026: each of these fails on the code from before it

def share(judge, kind, many=400):
    from lab import referee
    ks = range(kind, kind + many * judge.kinds, judge.kinds)
    return np.mean([referee.ask((judge, "attack", 0.0, k)) <= .01 for k in ks])


@pytest.mark.parametrize("name, kind", [("days_judge", 8), ("seasons_judge", 3), ("events_judge", 2), ("questions_judge", 4), ("paper_judge", 3)])
def test_the_tricks_that_worked_no_longer_do(name, kind):
    from lab import referee
    assert share(getattr(referee, name), kind) <= .0275


def test_a_trick_among_many_kinds_is_seen(monkeypatch):
    """Counted together it would hide: one kind in nine at 9%."""
    from lab import referee
    monkeypatch.setattr(fundmill, "luck", fundmill.plain)
    got = referee.trial("When to hold a fund", referee.days_judge, .01, 3000, "")
    assert got["mark"] == "crooked" and got["worst"] > .05 and got["through"] / got["blind"] < .03


def test_older_tests_keep_their_rules_and_new_ones_use_the_harder_checks():
    import pathlib, re
    old = set("""attention auctions buybacks clouds congress crashday crops curve december dips dividends double drift dropped expiry fear fedday gas lastmonth leaders longer monthend moon ranked revolving spinoffs stale storms surprise themes tugofwar wording""".split())
    asks = re.compile(r"(?:\bclock\.judge|\bC\.judge|\bL\.experiment|\binsiders\.experiment|\bT\.judge|\btiming\.judge|\branked\.run|\bR\.run|\bQ\.judge)\(")
    for f in pathlib.Path(fundmill.__file__).parent.glob("*.py"):
        text = f.read_text(encoding="utf-8")
        if asks.search(text) and f.stem not in old | {"referee"}:
            assert "strict=True" in text, f"{f.name} is new: pass strict=True to the judge (lab/referee.py, Attacked)"


def test_strict_changes_nothing_unless_asked():
    g, days = np.random.default_rng(11), pd.bdate_range("2015-01-01", periods=400)
    done = [(days[s:s + 20], .001 + .01 * g.standard_normal(20), np.zeros(20)) for s in range(0, 380, 5)]
    from lab import insiders
    a, b = (next(c["got"] for c in insiders.judge(done, days, np.zeros(400), 0, strict=k)[0]["checks"] if c["check"] == "luck") for k in (False, True))
    lead, _, n = insiders.portfolio(done, days, 0)
    x = lead[n > 0]
    assert np.isclose(a, fundmill.checks.tail(x.mean() / x.std() * len(x) ** .5)) and b > a
