"""The whole way from a first test to "this one is real": what must not be called good twice, for ever, or after copy upon copy has tried."""
import json

import numpy as np
import pandas as pd

from lab import ledger, proof as P, repair as R, sieve as S
from skud import agents as A, checks, market, page
from tests.test_repair import shop
from tests.test_skud import EASY, bad_days, cut, planted, sid


def test_a_pass_that_breaks_on_paper_is_no_longer_called_good(tmp_path):
    m, i = market.synthetic(9001, days=2000, edge_bps=8), sid(EASY)
    st = planted(tmp_path, m)
    st.add("sealed", [{"id": i, "check": {"check": "sealed", "ok": True, "z": 3.0}, "market": m.name, "version": checks.VERSION}])
    A.trader(st, cut(m, 1900))
    assert A.is_good(i, A.looks(st, m), st.state["slots"])
    bad_days(st, m, 1900, 5, -.2)
    A.coach(st, cut(m, 1905))
    seen = A.looks(st, m)
    assert seen[i]["check"]["ok"] and seen[i]["stopped"] and not A.is_good(i, seen, st.state["slots"])      # the verdict stays, the word good goes
    page.build(st, cut(m, 1905))
    s = next(s for s in json.loads(st.page.read_text())["strategies"] if s["id"] == i)
    assert not s["good"] and s["stopped"] and s["state"] == "bench" and s["checks"][-1] is True
    del st.state["slots"][i]                                                                # let go after months on the bench
    st.state["gone"][i] = {"why": "faded", "at": "x"}
    page.build(st, cut(m, 1905))
    d = json.loads(st.page.read_text())
    assert not d["strategies"] and d["failed"]["passed, then stopped working"][0] == 1


def test_a_sealed_fail_that_breaks_is_not_said_to_have_passed(tmp_path):
    m, i = market.synthetic(9001, days=2000, edge_bps=8), sid(EASY)
    st = planted(tmp_path, m)
    st.add("sealed", [{"id": i, "check": {"check": "sealed", "ok": False, "z": .5}, "market": m.name, "version": checks.VERSION}])
    st.state["stopped"] = {i: "2027-01-01"}
    assert "stopped" not in A.looks(st, m)[i]


def test_whoever_broke_is_proven_anew_only_by_the_days_since(tmp_path, monkeypatch):
    m, i, used = market.synthetic(9001, days=2000, edge_bps=8), sid(EASY), []
    st = planted(tmp_path, m)
    A.trader(st, cut(m, 1700))
    bad_days(st, m, 1700, 240, .01)
    st.state["slots"][i]["exam"] = 3
    st.state["entered"] = {i: "2000-01-01"}
    st.state["stopped"] = {i: str(m.prices.index[1900].date())}
    monkeypatch.setattr(A.E, "names_only", lambda W, *a: used.append(len(W)) or 0.0)
    A.coach(st, cut(m, 1940))
    assert used == [] and not st.state["slots"][i].get("proved")                            # 39 days since are too few, whatever came before
    bad_days(st, m, 1940, 60, .01)
    A.coach(st, m)
    assert used == [99] and st.state["slots"][i]["proved"] and st.state["slots"][i]["exam"] == 5


def test_the_hidden_years_wear_out_and_old_verdicts_stay():
    days = pd.bdate_range("2003-01-01", "2012-12-31")
    g = np.random.default_rng(1)
    daily = {n: pd.Series(g.normal(0, .01, len(days)), days) for n in "abc"}
    ask = lambda kept: S.grind([{"name": "a", "way": "w", "why": "y"}], kept, lambda f: ({"ahead": .1, "z": 3.0}, daily[f["name"]]), lambda f: {"ahead": .1, "z": 4.0, "p": .00003, "paid": .1}, lambda f: {"ahead": .1, "z": 2.5, "p": .006, "ok": True})
    old = [{"name": f"o{k}", "way": "w", "why": "y", "first": {"z": 3.0, "ahead": .1}, "hidden": {"ok": True, "p": .009}} for k in range(4)]
    assert ask([])[-1]["hidden"]["ok"] and not ask(old)[-1]["hidden"]["ok"] and ask(old)[-1]["hidden"]["need"] == round(ledger.bar(4, .01), 5)
    assert ask(old)[:4] == old


def test_a_rule_that_passed_everything_is_shown_first():
    rule = lambda n, z, ok: {"name": n, "at": "x", "way": "w", "why": "y", "first": {"z": 3.0, "ahead": .1}, "sorted": True, "exam": {"z": z, "ahead": .1, "ok": True}, "hidden": {"ok": ok, "ahead": .1}}
    best = S.summary([rule(f"r{k}", 9 - k / 10, False) for k in range(12)] + [rule("winner", 4.0, True)], "a year")["best"]
    assert best[0]["name"] == "winner" and best[0]["ok"] and len(best) == 8


def test_no_copy_of_a_rule_gets_a_second_look_at_the_hidden_years():
    kept, book = shop(lambda k, side: .0004, 2)
    assert {t["root"] for t in book["tries"]} - {"r1"}
    kept = [{**x, "hidden": {"ok": False}} if x["name"] != "r1" else x for x in kept]
    n = len(book["tries"])
    days = pd.bdate_range("2003-01-01", "2012-12-31")
    first = lambda xs: [({"ahead": .1, "z": 1.0}, pd.Series(np.random.default_rng(1).normal(0, .01, len(days)), days)) for _ in xs]
    book = R.round_("gamemill", kept, book, {"gamemill": book}, first, lambda x: None, np.random.default_rng(3), 20)
    assert len(book["tries"]) > n and {t["root"] for t in book["tries"][n:]} == {"r1"} and all(x["root"] == "r1" for x in book["alive"])


def test_a_proof_says_when_the_last_bets_lost():
    row = lambda t, won: (f"2027-{t // 28 + 1:02d}-{t % 28 + 1:02d}", f"2027-{t // 28 + 1:02d}-{t % 28 + 1:02d}", .5, won)
    good, dead = [row(t, 1) for t in range(200)], [row(t, int(t < 200)) for t in range(270)]
    assert P.behind(good) is False and P.behind(dead) is True and P.behind(good[:99]) is None
    assert P.behind([*good, ("2027-12-01", P.OPEN, .5, None)]) is False


def test_only_those_put_down_beforehand_sit_the_paper_exam(tmp_path, monkeypatch):
    m, i, used = market.synthetic(9001, days=2000, edge_bps=8), sid(EASY), []
    st = planted(tmp_path, m)
    monkeypatch.setattr(A.E, "names_only", lambda W, *a: used.append(len(W)) or 0.0)
    slots = {"a": {"core": True, "state": "live"}, "b": {"core": False, "state": "live"}, "c": {"core": True, "state": "bench"}}
    assert A.enter(st, slots, {}, "2027-01-04") == {"a": "2027-01-04"}
    slots["b"]["core"] = True
    assert list(A.enter(st, slots, {}, "2028-01-03")) == ["a"] and A.enter(st, slots, {}, "2028-01-05")["b"] == "2028-01-05"      # once a year
    st.state["entered"] = {"x": "2999-01-01"}
    A.trader(st, cut(m, 1700))
    bad_days(st, m, 1700, 240, .01)
    A.coach(st, cut(m, 1940))
    assert used == []                                                                        # good days before a name is down count for nothing
