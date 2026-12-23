import json
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import pytest

from skud import agents as A, checks, engine as E, market, page, run
from skud.store import Store
from skud.strategy import KNOWN, check, child, family, random_spec, sid, weights

M = market.synthetic(1, days=1500, names=10)
SPECS = [k["spec"] for k in KNOWN] + [random_spec(np.random.default_rng(i)) for i in range(60)]
EASY = {"signal": {"kind": "momentum", "n": 60, "skip": 0, "min": None}, "filter": {"kind": "none", "n": 0},
        "exit": {"kind": "none", "pct": 0}, "hold": 5, "top": 5, "size": "equal"}


def cut(m, n):
    return market.Market(m.prices.iloc[:n], m.name, m.sealed_from, m.groups)


def store(tmp_path):
    return Store(tmp_path, tmp_path / "page.json")


def test_no_decision_uses_a_later_price():
    p = M.prices.copy()
    p.iloc[1000:] *= np.random.default_rng(0).uniform(0.2, 5, p.iloc[1000:].shape)
    other = market.Market(p, "changed", M.sealed_from)
    for s in SPECS:
        np.testing.assert_array_equal(weights(s, M)[:1000], weights(s, other)[:1000], err_msg=str(s))


def test_a_decision_first_earns_two_days_later_and_pays_both_ways():
    W = np.zeros((6, 1))
    W[1] = 1
    x, _, turn = E.daily(W, np.full((6, 1), 0.01), 0.001)
    np.testing.assert_allclose(x, [0, 0, 0, .009, -.001, 0], atol=1e-12)
    assert turn.sum() == 2


def test_never_more_than_fully_invested():
    for s in SPECS:
        W = weights(s, M)
        assert W.min() >= 0 and W.sum(1).max() <= 1 + 1e-9 and (W > 0).sum(1).max() <= s["top"]


def test_drop_exit_stays_out_until_the_next_pick():
    p = pd.DataFrame({"A": [10, 11, 12, 13, 14, 15, 13, 16, 17, 18.0]}, pd.bdate_range("2020-01-01", periods=10))
    s = {**EASY, "signal": {**EASY["signal"], "n": 2}, "exit": {"kind": "drop", "pct": .1}, "hold": 4, "top": 1}
    assert weights(s, market.Market(p, "x", "2030-01-01"))[:, 0].tolist() == [0, 0, 0, 0, 1, 1, 0, 0, 1, 1]


def test_random_control_swaps_only_within_a_type():
    """Two types, one that always wins. Always holding the winning type must not look like skill."""
    R = np.zeros((400, 6))
    R[:, :3] = 0.001 + np.random.default_rng(0).normal(0, .001, (400, 1))
    held = np.zeros((400, 6))
    held[:, 0] = 1
    null, _ = E.shuffled(held, np.zeros(400), R, 50, 1, groups=np.array([0, 0, 0, 1, 1, 1]))
    np.testing.assert_allclose(null, E.sharpe(R[:, 0]), rtol=1e-3)


def test_format_refuses_anything_unexpected():
    for bad in ({**EASY, "code": "import os"}, {**EASY, "top": 500}, {**EASY, "hold": 1.5}, {**EASY, "signal": {**EASY["signal"], "kind": "eval"}}):
        with pytest.raises(ValueError):
            check(bad)


def test_children_are_valid_and_different():
    g = np.random.default_rng(3)
    for s in SPECS:
        assert sid(check(child(s, g))) != sid(s)


def test_loop_counts_every_attempt_and_never_repeats(tmp_path):
    st = store(tmp_path)
    for _ in range(3):
        A.scout(st, M, 30)
        A.tester(st, M, workers=1)
        A.judge(st, M)
        A.coach(st, M)
    rows = st.read("attempts")
    assert len(rows) == 90 == len({r["id"] for r in rows}) and rows[-1]["attempts"] == 90
    assert all(r["checks"][1]["need"] == pytest.approx(1 / 90) for r in rows[-30:] if len(r["checks"]) > 1)
    assert any(r["from"] == "bred" for r in rows)


def test_one_sealed_look_per_family(tmp_path):
    st = store(tmp_path)
    good = [{"check": k, "ok": True, "z": 4.0} for k in checks.ORDER[:4]]
    rows = [{"id": sid(s), "spec": s, "name": "x", "from": "random", "checks": good, "market": M.name, "version": checks.VERSION}
            for s in (EASY, {**EASY, "top": 3}, {**EASY, "hold": 3})]
    st.add("attempts", rows)
    assert A.judge(st, M).startswith("Judged 1,") and A.judge(st, M) == "Nothing to judge"
    assert len({family(r["spec"]) for r in rows}) == 1


def test_scout_never_breeds_from_a_family_whose_sealed_years_were_opened(tmp_path):
    st = store(tmp_path)
    good = [{"check": k, "ok": True, "z": 4.0} for k in checks.ORDER[:4]]
    st.add("attempts", [{"id": sid(EASY), "spec": EASY, "name": "x", "from": "random", "checks": good, "market": M.name, "version": checks.VERSION}])
    A.judge(st, M)
    A.scout(st, M, 40)
    assert not [q for q in st.state["queue"] if q["from"] == "bred"]


def planted(tmp_path, m):
    st = store(tmp_path)
    r = {**checks.research(EASY, m.research(), 1, 1)}
    r.pop("curve")
    st.add("attempts", [{"id": sid(EASY), "spec": EASY, "name": "x", "from": "random", "market": m.name, "version": checks.VERSION, "at": "2020-01-01T", "attempts": 1, **r}])
    return st


def test_paper_day_by_day_matches_the_engine(tmp_path):
    m = market.synthetic(9001, days=2000, edge_bps=8)
    st, first = planted(tmp_path, m), 1900
    for n in range(first, 1960):
        A.trader(st, cut(m, n))
        A.trader(st, cut(m, n))                        # a second run on the same day changes nothing
    rows = st.read("paper")
    assert len(rows) == 60 and not any(r["late"] for r in rows)
    W = weights(EASY, m)[:1959]
    W[:first - 1] = 0
    np.testing.assert_allclose([r["r"] for r in rows], E.daily(W, m.returns[:1959])[0][first - 1:], atol=2e-5)


def test_a_proven_strategy_takes_a_slot_once(tmp_path):
    m = market.synthetic(9001, days=2000, edge_bps=8)
    st = store(tmp_path)
    ok = [{"check": k, "ok": True, "z": 3.0} for k in checks.ORDER[:4]]
    specs = [{**EASY, "signal": {**EASY["signal"], "n": n}} for n in range(30, 30 + A.SLOTS)] + [{**EASY, "signal": {**EASY["signal"], "n": 30}, "top": 2}]
    st.add("attempts", [{"id": sid(s), "spec": s, "name": "x", "from": "random", "checks": ok, "market": m.name, "version": checks.VERSION,
                         "stats": {"yearly": .1, "sharpe": 1, "worst_drop": -.5}} for s in specs[:-1]])
    A.trader(st, cut(m, 1990))
    st.add("attempts", [{"id": sid(specs[-1]), "spec": specs[-1], "name": "x", "from": "random", "checks": ok, "market": m.name, "version": checks.VERSION}])
    st.add("sealed", [{"id": sid(specs[-1]), "check": {"ok": True, "z": 3}, "market": m.name, "version": checks.VERSION}])
    for n in range(1991, 1996):
        A.trader(st, cut(m, n))
    assert len(st.state["slots"]) == A.SLOTS and sid(specs[-1]) in st.state["slots"] and list(st.state["retired"]) == [sid(specs[0])]


def test_missed_days_are_filled_in_and_marked_late(tmp_path):
    m = market.synthetic(9001, days=2000, edge_bps=8)
    st = planted(tmp_path, m)
    A.trader(st, cut(m, 1900))
    A.trader(st, cut(m, 1904))
    assert [r["late"] for r in st.read("paper")] == [False, True, True, True, False]


def test_coach_retires_what_breaks_and_it_never_returns(tmp_path):
    m = market.synthetic(9001, days=2000, edge_bps=8)
    st = planted(tmp_path, m)
    A.trader(st, m)
    i = sid(EASY)
    st.add("paper", [{"id": i, "day": f"d{k}", "w": {}, "r": -0.2, "spy": 0, "late": False} for k in range(5)])
    assert "Retired 1" in A.coach(st, m) and st.state["retired"][i]["why"] == "fell too far"
    A.trader(st, m)
    assert i not in st.state["slots"]


def test_page_hides_sealed_years_until_they_are_opened(tmp_path):
    m = market.synthetic(9001, edge_bps=8)
    st = planted(tmp_path, m)
    A.trader(st, m)
    page.build(st, m)
    s = json.loads(st.page.read_text())["strategies"][0]
    assert s["cut"] == 1 and s["group"] == "trial"
    A.judge(st, m)
    page.build(st, m)
    s = json.loads(st.page.read_text())["strategies"][0]
    assert s["cut"] == 0.75 and s["group"] == "good"


def test_alpaca_pages_and_drops_the_unfinished_day(monkeypatch):
    monkeypatch.setenv("ALPACA_KEY_ID", "k")
    monkeypatch.setenv("ALPACA_SECRET_KEY", "s")
    days, calls = pd.bdate_range("2016-01-04", "2020-12-31"), []

    def get(url, headers, form=None):
        if "start=2020-01-02" in url:
            return {}
        calls.append(url)
        part = days[:700] if "page_token" not in url else days[700:]
        return {"bars": {"SPY": [{"t": f"{d:%Y-%m-%d}T05:00:00Z", "c": 100.0 + i} for i, d in enumerate(part)]},
                "next_page_token": None if "page_token" in url else "next"}
    m = market.alpaca(["SPY"], get, datetime(2020, 12, 31, 15, tzinfo=timezone.utc))
    assert len(calls) == 2 and m.prices.index[-1] == pd.Timestamp("2020-12-30")


def test_pipeline_fills_in_as_each_agent_finishes(tmp_path):
    st = store(tmp_path)
    seen = {}
    for who in run.ORDER:
        run.turn(st, M, who, 40, 1)
        page.build(st, M)
        seen[who] = json.loads(st.page.read_text())["flow"]["round"]
    assert seen["scout"] == [40] + [None] * 6
    assert seen["tester"][0] == 40 and None not in seen["tester"][:5] and seen["tester"][5:] == [None, None]
    assert seen["judge"][5] is not None and seen["judge"][6] is None and None not in seen["trader"]
    assert seen["coach"][:6] == sorted(seen["coach"][:6], reverse=True)


def test_rejected_keys_are_reported_without_being_shown(monkeypatch, capsys):
    import urllib.error

    def no(url, headers, form=None):
        raise urllib.error.HTTPError(url, 401, "no", {}, None)
    monkeypatch.setenv("ALPACA_KEY_ID", " PKabcdef1 ")
    monkeypatch.setenv("ALPACA_SECRET_KEY", "supersecretvalue")
    with pytest.raises(market.KeysRejected):
        market.alpaca(["SPY"], no)
    said = capsys.readouterr().out
    assert "abcdef1" not in said and "supersecret" not in said
    monkeypatch.setenv("ALPACA_KEY_ID", "supersecretvalue")
    monkeypatch.setenv("ALPACA_SECRET_KEY", "PKabcdef1")
    with pytest.raises(market.KeysRejected, match="swapped"):
        market.alpaca(["SPY"], no)


def test_broker_accounts_sign_in_with_a_token(monkeypatch):
    import urllib.error

    def get(url, headers, form=None):
        if "authx.sandbox" in url:
            return {"access_token": "T"} if form["client_id"] == "C" else None
        if url.startswith("https://data.sandbox") and headers == {"Authorization": "Bearer T"}:
            return {}
        raise urllib.error.HTTPError(url, 401, "no", {}, None)
    assert market._sign_in("C", "S", get) == ("https://data.sandbox.alpaca.markets", {"Authorization": "Bearer T"})


def test_no_code_can_place_an_order():
    src = "".join(p.read_text() for p in (run.ROOT / "skud").glob("*.py"))
    assert "/v2/orders" not in src and "api.alpaca.markets" not in src and "broker-api" not in src
