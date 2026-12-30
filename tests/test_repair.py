"""The repair shop, on made-up results."""
import json
import zlib

import numpy as np
import pandas as pd
import pytest

from lab import askmill, centurymill, fundmill, gamemill, line, mill, oddsmill, pickmill, signalmill, repair as R, sieve as S

LISTS = {"fundmill": fundmill, "pickmill": pickmill, "askmill": askmill, "gamemill": gamemill, "oddsmill": oddsmill, "centurymill": centurymill, "signalmill": signalmill}


def rules(m):
    M = mill if m == "mill" else LISTS[m]
    got = M.lines(M.LIST.read_text(encoding="utf-8"))
    return [{**x, "rule": x["formula"]} for x in got] if m == "mill" else got


def test_every_change_gives_a_rule_the_mill_can_read():
    g = np.random.default_rng(1)
    for m in R.MILLS:
        rs, test = rules(m), (lambda x: mill.check(x["rule"])) if m == "mill" else LISTS[m].test
        for how in R.FITS[m]:
            made = [(x, new) for x in rs if (new := R.CHANGES[how](x, g, rs[:12]))]
            fine = [1 for x, new in made if R.allowed({**x, **new}, test) and R.same({**x, **new}) != R.same(x)]
            assert len(fine) > len(made) * .6 and len(made) >= 3, (m, how, len(made), len(fine))


def test_what_the_changes_do():
    g, x = np.random.default_rng(0), {"rule": "p > 0.5", "side": "yes"}
    assert R.limit(x, g, True)["rule"] == "p > 0.6" and R.limit(x, g, False)["rule"] == "p > 0.4" and R.limit({"rule": "c < -0.1"}, g, True)["rule"] == "c < -0.12"
    assert R.turned(x, g) == {"side": "no"} and R.turned({"rule": "r + m", "hold": 3}, g)["rule"] == "-(r + m)"
    assert R.parts("(a > 1) & (b < 2) & (c == 3)") == ["a > 1", "b < 2", "c == 3"] and len(R.parts(R.fewer({"rule": "(a > 1) & (b < 2)"}, g)["rule"])) == 1
    assert R.window({"rule": "mean(c, 200)"}, g, 1.5)["rule"] == "mean(c, 250)" and R.times({"hold": 21}, "hold", 1.7, 1, 60) == {"hold": 36} and R.times({"hold": "60"}, "hold", 1.7, 1, 60) is None


def test_causes():
    f = lambda z, a, **k: {"first": {"z": z, "ahead": a, **k}}
    assert [R.cause(x) for x in ({"few": "only 3 bets"}, f(-2, -4), f(-.3, -.01, fees=.02), f(-.3, -.8), f(1.2, .03), f(.1, .001), {**f(2.2, .1), "exam": {"ok": False}}, f(-1, -.05, fees=.01))] == ["few", "backwards", "costs", "costs", "weak", "nothing", "faded", "nothing"]


def shop(edge, rounds=8, seed=5):
    """A mill whose rules are 'p > k'. edge(k, side) is what a rule earns a day beside noise that belongs to the rule."""
    days = pd.bdate_range("2003-01-01", "2012-12-31")

    def first(xs):
        out = []
        for x in xs:
            k = float(x["rule"].split(">")[1].split(")")[0]) if ">" in x["rule"] else 0.0
            s = pd.Series(edge(k, x["side"]) + np.random.default_rng(zlib.crc32((x["side"] + x["rule"]).encode())).normal(0, .01, len(days)), days)
            z = s.mean() / s.std() * np.sqrt(len(s))
            out.append(({"ahead": float(s.mean() * 252), "z": round(float(z), 2), "fees": .001}, s))
        return out
    start = [{"name": f"r{k}", "way": "w", "side": "yes", "rule": f"p > 0.{k}", "why": "because"} for k in range(1, 9)]
    kept = [{**x, "first": r[0]} for x, r in zip(start, first(start))]
    book = R.load("nothing-there")
    for n in range(rounds):
        book["at"] = None
        book = R.round_("gamemill", kept, book, {"gamemill": book}, first, askmill.test, np.random.default_rng([seed, n]), 20)
    return kept, book


def test_it_finds_a_cure_and_sends_one_rule_only():
    kept, book = shop(lambda k, side: .0012 * min(k, 1.2) if side == "no" else -.0012 * min(k, 1.2))          # right idea, wrong side
    known = R.learn({"gamemill": book}, "gamemill")
    turned = known.get(("backwards", "Turned round"))
    assert turned and turned[1] / turned[0] > 1
    assert len(book["sent"]) == 1 and book["sent"][0]["rule"]["side"] == "no" and "Turned round" in book["sent"][0]["rule"]["steps"]      # one in two days
    s = R.summary("gamemill", book, kept)
    json.dumps(book), json.dumps(s)
    assert s["helps"][0][0] == "Turned round" and s["tried"] == len(book["tries"]) and s["better"] > 0 and len(book["alive"]) <= R.ALIVE


def test_where_nothing_is_there_little_gets_through():
    sent = sum(len(shop(lambda k, side: 0.0, 4, seed)[1]["sent"]) for seed in range(6))
    assert sent <= 3


def test_what_points_the_right_way_is_never_turned():
    _, book = shop(lambda k, side: .0002 if side == "yes" else -.0002, 3)
    assert not [t for t in book["tries"] if t["how"] == "Turned round" and t["cause"] in ("weak", "faded")] and any(t["cause"] == "weak" for t in book["tries"])


def test_halves_take_turns():
    days = pd.bdate_range("2010-01-01", "2012-12-31")
    s = pd.Series(np.where(days.quarter % 2 == 1, .01, -.01) + np.random.default_rng(0).normal(0, .001, len(days)), days)
    a, b, _ = R.halves(s, "Q")
    assert a * b < 0 and min(abs(a), abs(b)) > 20


def test_a_repaired_rule_reaches_the_mill(tmp_path, monkeypatch):
    (tmp_path / "data").mkdir()
    k = tmp_path / "data" / "askmill.json"
    assert S.repaired(k) == [] and line.due("askmill", tmp_path) and R.due("askmill", tmp_path)
    rule = {"name": "a, repair 1", "way": "w", "side": "no", "rule": "p > 0.5", "why": "y", "from": "a", "steps": ["Turned round"]}
    (tmp_path / "data" / "repair-askmill.json").write_text(json.dumps({"at": R.now(), "rounds": 1, "tries": [], "alive": [], "seen": [], "sent": [{"at": R.now(), "rule": rule}]}))
    assert not line.due("askmill", tmp_path) and not R.due("askmill", tmp_path)
    asked = []
    S.run("a bet", [], k, tmp_path / "s.json", lambda: (lambda x: asked.append(x["name"]) or "only 2 bets", None, None))
    assert asked == ["a, repair 1"] and json.loads(k.read_text())[0]["from"] == "a"
