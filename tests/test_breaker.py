"""The breaker, on made-up ideas: a real one must survive, accidents and decoration must not. And what orders really cost."""
import json
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from lab import breaker as L, fundmill as F, oddsmill, pickmill as P, stress
from skud import breaker as A, engine as E, real


def world(edge, seed=0, n=40):
    g, days = np.random.default_rng(seed), pd.bdate_range("1990-01-01", "2016-12-31")
    m = g.normal(.0004, .01, len(days))
    good = np.repeat(g.permuted(np.tile(np.arange(n), (len(days) // 250 + 1, 1)), axis=1), 250, 0)[:len(days)] >= n - 8         # each year another eight do well
    r = pd.DataFrame(m[:, None] + g.normal(0, .006, (len(days), n)) + good * edge, days, [f"i{k}" for k in range(n)])
    return r, pd.Series(.0001, days), pd.Series(m, days)


Century = SimpleNamespace(__name__="lab.centurymill", EXAM=pd.Timestamp("1995-01-01"))


def rule(text):
    return {"name": "x", "best": "8", "hold": "5", "rule": text}


def test_rule(x):
    from lab import mill
    return mill.check(x["rule"])


test_rule.__test__ = False


def test_a_real_one_survives():
    run, moved = L.funds(Century, world(.0015))
    got = L.attack(rule("total(r - m, 60)"), run, moved, test_rule, False)
    assert got["verdict"] == "survived" and {"time", "best days", "relatives", "late", "costs", "timing"} <= set(got["marks"]), got
    json.dumps(got)


def test_an_accident_breaks():
    """The best of 25 rules on noise."""
    w = world(0.0, 4)
    run, moved = L.funds(Century, w)
    rules = [rule(f"{s}total(r - m, {k})") for k in range(3, 40, 3) for s in ("", "-")]
    x = max(rules, key=lambda x: float((lambda d: d.extra - d.fee)(run(x)).mean()))
    assert L.attack(x, run, moved, test_rule, False)["verdict"] != "survived"


def test_decoration_is_found():
    run, moved = L.funds(Century, world(.0015))
    got = L.attack(rule("total(r - m, 60) + 0.001 * total(r, 7)"), run, moved, test_rule, False)
    assert not got["marks"]["simpler"]["ok"] and got["verdict"] == "cracked" and got["marks"]["simpler"]["core"].startswith("total(r - m, 60")


def test_marks():
    assert A.time([1, 1, 1, 1, -1])["ok"] and not A.time([1, 1, 1, -1, -1])["ok"]
    assert not A.best_days(np.r_[np.full(3, 10.), np.full(17, -.1)])["ok"] and A.relatives(1, [1] * 5) is None and not A.relatives(1, [1] * 4 + [-1] * 4)["ok"]
    assert A.late(1, [.6, .4])["ok"] is False and A.verdict({"a": {"ok": True}, "b": None})["verdict"] == "survived" and A.verdict({k: {"ok": False} for k in "abc"})["verdict"] == "broke"


def test_parts():
    assert L.pieces({"rule": "(a > 1) & (b < 2)", "side": "yes"}) == ["(b < 2)", "(a > 1)"]
    got = L.pieces({"rule": stress.rule()["rule"], "hold": "21"})
    assert "rank(rank(total(r - m, 250)) - rank(lag(total(r - m, 250), 250)))" in got and "rank(-spread(r, 120))" in got


def test_every_mill_hands_over_its_tools(monkeypatch):
    r, idle, whole = world(.001)
    from lab import centurymill as C
    monkeypatch.setattr(C, "load", lambda: C.steps(r, idle, whole))
    run, moved = L.funds(C, L.tools(C))
    assert callable(C.steps(r, idle, whole)[0]) and len(run(rule("total(r, 60)"))) > 1000
    days = pd.bdate_range("2003-01-01", "2020-12-31")
    g = np.random.default_rng(0)
    own = {f: pd.DataFrame({k: 50 * np.cumprod(1 + g.normal(0, .01, len(days))) for k in "ohlc"}, days) for f in {"spy", *sum(P.GROUPS.values(), [])}}
    monkeypatch.setattr(P, "load", lambda: P.steps(own, pd.DataFrame({f: d["c"].pct_change() for f, d in own.items()}), pd.Series(.0, days), whole))
    run, moved = L.funds(P, L.tools(P))
    x = {"name": "a", "funds": "sectors", "best": "3", "hold": "5", "rule": "total(r, 20)"}
    a, b = run(x), run(x, wait=1)
    assert len(a) > 1000 and a.extra.std() > 0 and not np.allclose(a.extra[-50:], b.extra[-50:]) and len(moved(x, 5)[1]) == 5


def test_bets_are_attacked_in_cents(monkeypatch):
    g, n = np.random.default_rng(0), 6000
    day = pd.Timestamp("2013-08-01") + pd.to_timedelta(np.sort(g.integers(0, 4000, n)), unit="D")
    d = pd.DataFrame({k: 0.0 for k in oddsmill.WORDS}, index=range(n)).assign(at=day, game=range(n), p=g.uniform(.2, .8, n), us=1)
    d["result"] = (g.random(n) < d.p + .12 * (d.p > .5)).astype(float)
    monkeypatch.setattr(oddsmill, "load", lambda: oddsmill.steps(d))
    run = L.bets(oddsmill, L.tools(oddsmill))
    x = {"name": "b", "side": "yes", "rule": "(p > 0.5) & (us == 1)"}
    got = L.attack(x, run, None, oddsmill.test, True)
    assert 7 < got["lead"] < 13 and got["marks"]["costs"]["ok"] and not got["marks"]["simpler"]["ok"]           # "us == 1" does nothing here
    assert abs(float(run(x).fee.mean()) - 100 * float((oddsmill.GAP + .07 * d.p * (1 - d.p))[d.p > .5].mean())) < 1e-6


def test_what_orders_cost(tmp_path):
    assert real.COST == E.COST and real.cost(tmp_path) == E.COST
    book = {"costs": {"n": 0, "dollars": 0, "paid": 0}}
    for k in range(30):                                                             # the market rises .3% while orders go out: a loss for buyers, a gain for sellers. The true cost is .1%
        real.note(book, f"2027-01-{k + 1:02}", "buy", 1000, 4.0)
        real.note(book, f"2027-01-{k + 1:02}", "sell", 1000, -2.0)
    assert real.cost(book=book) == pytest.approx((10 * .0005 + 30 * .001) / 40)
    assert real.cost(book={"costs": {"n": 172}}) < .0006                            # one odd day changes little
    assert A.dear() >= 3


def test_a_strategy_that_passes_is_attacked():
    from skud import market
    from skud.strategy import _published  # noqa: F401
    from tests.test_skud import M, SPECS
    got = A.strategy(SPECS[0], M)
    assert got["verdict"] in ("survived", "cracked", "broke") and {"time", "best days", "late", "costs"} <= set(got["marks"])
    json.dumps(got)


def test_a_winner_brings_its_mill_into_line(tmp_path):
    from lab import line
    (tmp_path / "data").mkdir()
    assert not line.winner("pickmill", tmp_path)
    (tmp_path / "data" / "pickmill.json").write_text(json.dumps([{"name": "a", "hidden": {"ok": True}}, {"name": "b", "hidden": {"ok": False}}, {"name": "c"}]))
    assert line.winner("pickmill", tmp_path)
    (tmp_path / "data" / "breaker-pickmill.json").write_text(json.dumps([{"name": "a"}]))
    assert not line.winner("pickmill", tmp_path)
