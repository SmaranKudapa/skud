import io
import json
import urllib.error
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import pytest

from skud import agents as A, alpaca, big, bills, checks, engine as E, health, market, page, run, team, tick
from skud.store import Store
from skud.strategy import _allowed, ANY, CURES, FALL, FIXES, GRID, KNOWN, check, cross, exits_for, family, fix, random_spec, sid, weights

M = market.synthetic(1, days=1500, names=10)
SPECS = [k["spec"] for k in KNOWN] + [random_spec(np.random.default_rng(i)) for i in range(250)]
EASY = {"signal": {"kind": "momentum", "n": 60, "skip": 0, "min": None, "blend": False}, "filter": {"kind": "none", "n": 0},
        "exit": {"kind": "none", "x": 0}, "hold": 5, "top": 5, "size": "equal", "pool": "all"}
ISLAND = {"island": "trend", "round": 1, "attempts": 1, "at": "2020-01-01T"}


def cut(m, n):
    return market.Market(m.prices.iloc[:n], m.name, m.sealed_from, m.groups)


def store(tmp_path):
    return Store(tmp_path, tmp_path / "page.json")


def fake(s, m, z=4.0, n=checks.RESEARCH, **more):
    """A strategy that has passed n research checks, without the wait."""
    c = [{"check": k, "ok": i < n, "z": z, "own": z} for i, k in enumerate(checks.ORDER[:min(n + 1, checks.RESEARCH)])]
    return {"id": sid(s), "spec": s, "name": "x", "from": "random", "checks": c, "cause": None if n == checks.RESEARCH else "luck", "market": m.name,
            "version": checks.VERSION, "stats": {"yearly": .1, "sharpe": 1, "worst_drop": -.5}, "sd": .01, "needs": 50, **ISLAND, **more}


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
    s = {**EASY, "signal": {**EASY["signal"], "n": 2}, "exit": {"kind": "drop", "x": .1}, "hold": 4, "top": 1}
    assert weights(s, market.Market(p, "x", "2030-01-01"))[:, 0].tolist() == [0, 0, 0, 0, 1, 1, 0, 0, 1, 1]


def test_random_control_swaps_only_within_a_type():
    """Two types, one that always wins. Always holding the winning type must not look like skill."""
    R = np.zeros((400, 6))
    R[:, :3] = 0.001 + np.random.default_rng(0).normal(0, .001, (400, 1))
    held = np.zeros((400, 6))
    held[:, 0] = 1
    null, _ = E.shuffled(held, np.zeros(400), R, 50, 1, groups=np.array([0, 0, 0, 1, 1, 1]))
    np.testing.assert_allclose(null, E.sharpe(R[:, 0]), rtol=1e-3)


def test_being_on_a_good_list_or_having_a_steady_taste_is_not_skill():
    """The ten broad funds do better than all others. Holding any of them blindly must not look like skill, and neither must always holding the best."""
    g, names = np.random.default_rng(3), market.WIDE
    r = .0002 + .008 * g.standard_normal((1500, len(names)))
    r[:, [n in market.POOLS["funds"] for n in names]] += .001
    kind = {s: i for i, k in enumerate(market.KINDS) for s in k}
    m = market.Market(pd.DataFrame(100 * np.cumprod(1 + r, 0), pd.bdate_range("2010-01-04", periods=1500), names), "x", "2030-01-01", [kind[n] for n in names])
    W = np.zeros(m.returns.shape)
    for t in range(1500):
        W[t, [names.index(k) for k in g.choice(["SPY", "QQQ", "IWM", "DIA", "XLF", "XLE", "XLV"], 2, replace=False)]] = .5
    x, held, turn = E.daily(W, m.returns, 0)
    old, new = (checks._versus_random(x, held, turn * 0, m.control, 1, k)[0] for k in (m.groups, checks.listed({**EASY, "pool": "funds"}, m)))
    assert old > 2.5 and abs(new) < 2 and new < old - 1.5
    assert checks.listed({**EASY, "pool": "all"}, m) is m.groups
    H = np.zeros(m.returns.shape)
    H[:, names.index("QQQ")] = 1
    assert abs(checks.choices(m.returns[:, names.index("QQQ")], H, m.returns)) < 1e-6


def test_format_refuses_anything_unexpected():
    for bad in ({**EASY, "code": "import os"}, {**EASY, "top": 500}, {**EASY, "hold": 1.5}, {**EASY, "signal": {**EASY["signal"], "kind": "eval"}}):
        with pytest.raises(ValueError):
            check(bad)


def test_paper_day_by_day_matches_the_engine(tmp_path, monkeypatch):
    monkeypatch.setattr(A.real, "cost", lambda *a: E.COST)      # what practice orders really cost changes daily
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


def test_missed_days_are_filled_in_and_marked_late(tmp_path):
    m = market.synthetic(9001, days=2000, edge_bps=8)
    st = planted(tmp_path, m)
    A.trader(st, cut(m, 1900))
    A.trader(st, cut(m, 1904))
    assert [r["late"] for r in st.read("paper")] == [False, True, True, True, False]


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


def test_every_fix_and_mix_gives_a_valid_strategy():
    g = np.random.default_rng(3)
    for s in SPECS:
        for how in FIXES:
            t = fix(s, how, g)
            assert t is None or (check(t) and sid(t) != sid(s))
        check(cross(s, SPECS[int(g.integers(len(SPECS)))], g))
    assert {h for c in CURES.values() for h in c} <= set(FIXES)


def test_exits_suit_the_idea_and_useless_ones_fail():
    assert all("drop" not in exits_for(k) and "vol" not in exits_for(k) for k in FALL)
    m = market.synthetic(9001, edge_bps=8)
    r = checks.research({**EASY, "exit": {"kind": "drop", "x": 0.02}}, m.research(), 1, 1)
    e = [c for c in r["checks"] if c["check"] == "exit"]
    assert not e or not e[0]["ok"]
    assert r["cause"] in ("costs", "luck", "useless exit", "falling market", "wild market", "one good spell")


def test_small_accounts_pay_pennies():
    x, b, s = np.zeros(252), np.full(252, 5), np.full(252, 5)
    assert E.with_fees(x, b, s, 10).sum() == pytest.approx(-252 * .15 / 10) and abs(E.with_fees(x, b, s, 10000).sum()) < .01
    assert E.smallest(.2, 1000, 1000, 5) == 1000 and E.smallest(.2, 10, 10, 5) == 10 and E.smallest(-.1, 1, 1, 1) is None


def test_loop_counts_every_attempt_and_never_repeats(tmp_path):
    st = store(tmp_path)
    for _ in range(4):
        A.scout(st, M, 30)
        A.tester(st, M, workers=1)
        A.judge(st, M)
        A.coach(st, M)
    rows = st.read("attempts")
    assert len(rows) == len({r["id"] for r in rows}) == rows[-1]["attempts"] and {r["island"] for r in rows} == set(A.ISLANDS) - {"companies"}
    assert {"random", "fixed"} <= {r["from"] for r in rows} and all(r["cause"] or A.far(r) == checks.RESEARCH for r in rows)
    luck = [c for r in rows if r["round"] == 4 for c in r["checks"] if c["check"] == "luck"]
    assert luck and all(c["need"] == pytest.approx(checks.bar(len(rows))) for c in luck)


def test_coaches_learn_which_fix_works(tmp_path):
    """Give it a history where one fix always helps and the rest never do. It must come to prefer that one."""
    past, g = [], np.random.default_rng(0)
    for k in range(60):
        s = {**EASY, "top": 1 + k % 20, "hold": 5 + k // 20}
        p = fake(s, M, z=1.0, n=1)
        for how, z in (("more names", 3.0), ("even out risk", 0.0)):
            past.append({**fake({**s, "size": "steady", "top": 1 + (k * 7 + len(how)) % 20}, M, z=z, n=1), "id": f"{k}{how}", "parent": p["id"], "from": "fixed", "fix": how, "cured": "luck"})
        past.append(p)
    learned = A.lessons(past)["fixes"]
    assert learned["luck|more names"] == [60, 60] and learned["luck|even out risk"] == [60, 0]
    first = [A._choose_fix("luck", learned, g)[0] for _ in range(100)]
    assert first.count("more names") > 80 and first.count("even out risk") == 0


def test_turn_of_month_is_held_over_the_right_days():
    p = pd.DataFrame({c: np.linspace(100, 120, 260) for c in "ABCDEF"}, pd.bdate_range("2021-01-01", periods=260))
    s = {**EASY, "signal": {**EASY["signal"], "n": 20}, "filter": {"kind": "month_turn", "n": 4}, "hold": 1}
    _, held, _ = E.daily(weights(s, market.Market(p, "x", "2030-01-01")), np.zeros(p.shape))
    march = [d.day for d, h in zip(p.index, held.sum(1)) if h > 0 and d.month == 3]
    assert march == [1, 2, 3, 31]


def test_pools_only_pick_their_own_names():
    names = market.WIDE
    p = pd.DataFrame(100 * np.cumprod(1 + np.random.default_rng(0).normal(0, .01, (400, len(names))), 0), pd.bdate_range("2020-01-01", periods=400), names)
    m = market.Market(p, "x", "2030-01-01")
    for pool, allowed in market.POOLS.items():
        W = weights({**EASY, "pool": pool}, m)
        assert W.sum() > 0 and set(np.array(names)[W.sum(0) > 0]) <= set(allowed) <= set(names)


def test_buffer_waits_for_a_real_turn():
    path = np.concatenate([np.linspace(100, 150, 300), np.full(200, 150.0) + np.tile([1.0, -1.0], 100), np.linspace(150, 100, 60), np.linspace(100, 160, 260)])
    p = pd.DataFrame({c: path for c in "ABCDEF"}, pd.bdate_range("2020-01-01", periods=len(path)))
    m = market.Market(p, "x", "2030-01-01")
    flips = lambda kind: int(np.abs(np.diff(_allowed(m, {"kind": kind, "n": 200})[205:, 0].astype(int))).sum())
    assert flips("market_buffer") == 2 < flips("market_above_average")


def test_lessons_are_plain_words_with_their_counts():
    from skud.words import BUY, DO, WHEN, learned
    assert set(BUY) == set(GRID) and set(DO) == set(FIXES) and set(WHEN) == set(CURES)
    got = learned({"kinds": {"smooth": [40, 20], "breakout": [40, 1], "calm": [3, 3]}, "fixes": {"luck|more names": [20, 12], "luck|drop the filter": [20, 1]}})
    assert [(o["mark"], o["up"]) for o in got if o["mark"]] == [("smooth", True), ("breakout", False)] and all(o["of"] >= 6 for o in got)
    assert "spreading over more names often helps" in " ".join(o["what"] for o in got) and learned({"kinds": {}, "fixes": {}}) == []


def test_sealed_exam_gets_harder_each_time():
    assert [round(checks.sealed_bar(k), 4) for k in (0, 1, 4, 50)] == [0.05, 0.025, 0.01, 0.005]


def overlap(a, b, m):
    return A.overlaps(A.sample(A.weights(a, m), m), A.sample(A.weights(b, m), m)[None])[0]


def test_twins_share_one_slot():
    m = market.synthetic(9002, days=1500)
    twin = {**EASY, "top": 4}
    far_off = {**EASY, "signal": {**EASY["signal"], "kind": "reversal", "n": 5}}
    assert overlap(EASY, EASY, m) == pytest.approx(1) and overlap(EASY, twin, m) > A.ALIKE > overlap(EASY, far_off, m)


def test_bad_prices_stop_the_run():
    p = pd.DataFrame(100.0, pd.bdate_range("2024-01-01", periods=30), list("ABCDEFGH"))
    gap, split, many = p.copy(), p.copy(), p.copy()
    gap.iloc[-1, 0], split.iloc[-1, 1], many.iloc[-1, :5] = np.nan, 50.0, np.nan
    got, old = market.inspect(gap)
    assert old == ["A"] and got.iloc[-1, 0] == 100 and market.inspect(p)[1] == []
    for bad in (split, many):
        with pytest.raises(SystemExit):
            market.inspect(bad)


def test_journal_matches_the_paper_log(tmp_path):
    m = market.synthetic(9001, days=2000, edge_bps=8)
    st = planted(tmp_path, m)
    for n in range(1900, 1912):
        A.trader(st, cut(m, n))
    j, rows = page.journal(A.paper_log(st), {sid(EASY): "x"}, [], []), st.read("paper")
    assert list(j) == [r["day"] for r in rows] and [d["r"] for d in j.values()] == pytest.approx([r["r"] for r in rows], abs=1e-6)
    assert len(j[rows[2]["day"]]["buy"]) == rows[2]["b"] == 5 and not j[rows[1]["day"]]["buy"]
    for k, size in enumerate(E.SIZES):                   # the days in dollars add up to what the account made, fees included
        has = size
        for r in rows:
            has = has * (1 + r["r"]) - (r["b"] * E.BUY_FEE + r["s"] * E.SELL_FEE if has > 0 else 0)
        assert sum(d["usd"][k] for d in j.values()) == pytest.approx(has - size, abs=.01)


def test_random_share_rises_when_learning_does_not_help():
    rows = lambda how, n, z: [{"from": how, "checks": [{"ok": True}, {"ok": False, "z": z}]} for _ in range(n)]
    assert A.learning(rows("fixed", 200, 0) + rows("random", 60, 2))["random_share"] == 0.5
    assert A.learning(rows("fixed", 200, 2) + rows("random", 60, 0))["random_share"] == 0.25


def test_one_sealed_look_per_family_and_no_steering(tmp_path):
    st = store(tmp_path)
    st.add("attempts", [fake(s, M) for s in (EASY, {**EASY, "top": 3}, {**EASY, "hold": 3})])
    assert A.judge(st, M).startswith("Judged 1,") and A.judge(st, M) == "Nothing to judge"
    A.scout(st, M, 60)
    assert not [q for q in st.state["queue"] if q.get("parent")]


def planted(tmp_path, m, **more):
    st = store(tmp_path)
    r = checks.research(EASY, m.research(), 1, 1)
    r.pop("curve")
    st.add("attempts", [{**fake(EASY, m), **r, **more}])
    return st


def test_a_proven_strategy_takes_its_twins_slot_once(tmp_path):
    m = market.synthetic(9001, days=2000, edge_bps=8)
    st, twin, other = store(tmp_path), {**EASY, "top": 4}, {**EASY, "signal": {**EASY["signal"], "kind": "reversal", "n": 5}}
    st.add("attempts", [fake(s, m, z=z) for s, z in ((EASY, 3), (other, 3), (twin, 2))])
    A.trader(st, cut(m, 1990))
    assert set(st.state["slots"]) == {sid(EASY), sid(other)} and st.state["twins"] == {sid(twin): sid(EASY)}
    st.add("sealed", [{"id": sid(twin), "check": {"ok": True, "z": 3}, "market": m.name, "version": checks.VERSION}])
    for n in range(1991, 1996):
        A.trader(st, cut(m, n))
    assert set(st.state["slots"]) == {sid(twin), sid(other)} and list(st.state["gone"]) == [sid(EASY)]


def test_everything_different_is_tracked_and_the_core_is_the_best_of_it(tmp_path, monkeypatch):
    monkeypatch.setattr(A, "ALIKE", 1.0)
    m = market.synthetic(9001, days=2000, edge_bps=8)
    st, isl = store(tmp_path), ["trend", "rebound", "steady", "wild", "funds"]
    specs = [{**EASY, "signal": {**EASY["signal"], "n": n}} for n in range(30, 80)]
    st.add("attempts", [fake(s, m, z=2 + k / 100, island=isl[k % 5], buys_year=9, sells_year=9, parent=None) for k, s in enumerate(specs)])
    A.trader(st, cut(m, 1990))
    core = {i for i, s in st.state["slots"].items() if s["core"]}
    assert len(st.state["slots"]) == 50 and core == {sid(s) for s in specs[-20:]}
    A.trader(st, cut(m, 1991))
    log = A.paper_log(st)
    assert len(log) == 50 and all(len(r) == 2 for r in log.values())
    W = A.weights(specs[0], cut(m, 1991))[-1]                # the short memory of recent weeks gives what the whole history gives
    assert sorted(log[sid(specs[0])][-1]["w"].values()) == pytest.approx(sorted(W[W > 0]), abs=1e-4)
    st.page.unlink(missing_ok=True)
    page.build(st, cut(m, 1991))
    first = json.loads(st.page.with_name("crowd.json").read_text())
    page.build(st, cut(m, 1991))                             # the second time the charts are taken from the file
    data, crowd = json.loads(st.page.read_text()), json.loads(st.page.with_name("crowd.json").read_text())
    assert crowd == first and {o["id"] for o in data["strategies"]} == core and len(crowd["rows"]) == 30
    assert all([crowd["days"][q[0]][0] for q in o["d"]] == [r["day"] for r in log[o["id"]]] for o in crowd["rows"])
    from skud import lives
    monkeypatch.setattr("skud.store.FULL", 100)              # the log goes on in a second file, and the practice accounts read that too
    st.add("paper", [{**log[sid(specs[0])][-1], "day": "2099-01-01"}])
    assert (st.root / "paper.2.jsonl").exists()
    monkeypatch.setattr(lives, "Store", lambda: st)
    assert lives.research()[1][-1]["day"] == "2099-01-01"
    (st.root / "paper.2.jsonl").unlink()
    names = {c for i in core for c in log[i][-1]["w"]}
    assert set(lives.strategies(st.state, st.read("paper"))[0]) == names
    monkeypatch.setattr(A, "MOST", 50)                      # full, and nobody has had a fair go yet: a newcomer waits
    late = {**EASY, "signal": {**EASY["signal"], "n": 200}}
    st.add("attempts", [fake(late, m, z=9)])
    A.trader(st, cut(m, 1992))
    assert sid(late) not in st.state["slots"] and len(st.state["slots"]) == 50


def test_recent_weeks_are_the_end_of_the_whole_history_and_samples_are_kept(tmp_path):
    m, b = market.synthetic(9001, days=2000, edge_bps=8), big.Big(*tables(5, 60)[:2], "2021-01-01")
    g = np.random.default_rng(4)
    for k in range(60):
        s = random_spec(g, ANY, ["all"])
        for n in (1, 3, 40):
            assert np.allclose(A.recent(s, m, n), A.weights(s, m)[-n:])
    for h in (1, 3, 10):
        s = {**BIG, "hold": h}
        assert np.allclose(A.recent(s, b, 30), A.weights(s, b)[-30:])
    st = planted(tmp_path, m)
    A.trader(st, cut(m, 1990))
    n, at, w = A.load_samples(st, m)[sid(EASY)]
    x = np.zeros(n, np.float32)
    x[at] = w
    assert np.allclose(x, A.sample(A.weights(EASY, m), m))


def test_kept_samples_are_thrown_away_when_the_list_of_names_changes(tmp_path):
    m = market.synthetic(9001, days=2000, edge_bps=8)
    st = planted(tmp_path, m)
    A.trader(st, cut(m, 1990))
    assert A.load_samples(st, m) and A.load_samples(st, cut(m, 1995))                      # more days are fine
    moved = market.Market(m.prices[m.prices.columns[::-1]], m.name, m.sealed_from, m.groups)
    assert A.load_samples(st, moved) == {}


def test_recent_weeks_hold_over_new_year():
    t, spy, *_ = tables(5, 60)
    days = spy.index
    for y in sorted(t)[1:]:
        for extra in (1, 2, 3, 30):
            end = days[days.searchsorted(pd.Timestamp(y, 1, 1)) + extra - 1]
            b = big.Big({k: v[v.index <= end] for k, v in t.items() if k <= y}, spy[spy.index <= end], "2021-01-01")
            for h in (1, 5, 21):
                assert np.allclose(A.recent({**BIG, "hold": h}, b, 4), A.weights({**BIG, "hold": h}, b)[-4:]), (y, extra, h)


def test_a_strict_exam_stops_early_but_agrees():
    g = np.random.default_rng(0)
    W, R = np.zeros((60, 30)), g.normal(0, .01, (60, 30))
    W[:, :5] = .2
    for lift in (0, .002, .02):
        R2 = R.copy()
        R2[:, :5] += lift
        full, quick = E.names_only(W, R2, np.zeros(30, int), 3000, 1), E.names_only(W, R2, np.zeros(30, int), 3000, 1, .002)
        assert (full <= .002) == (quick <= .002)


def test_memory_stays_bounded_and_answers_do_not_change():
    m, s = market.synthetic(3, days=900), [random_spec(np.random.default_rng(k)) for k in range(400)]
    got = [A.weights(x, m) for x in s]
    assert len(m.cache) <= 260
    fresh = market.synthetic(3, days=900)
    assert all(np.array_equal(A.weights(s[k], fresh), got[k]) for k in (0, 200, 399))


def test_the_bar_for_proof_rises_with_how_many_are_on_paper(tmp_path, monkeypatch):
    def draws(crowd):
        m, used = market.synthetic(9001, days=2000, edge_bps=8), []
        st = planted(tmp_path / str(crowd), m)
        A.trader(st, cut(m, 1900))
        A.coach(st, cut(m, 1900))                                                    # the day it is put down for the exam
        assert list(st.state["entered"]) == [sid(EASY)]
        st.state["entered"] |= {f"x{k}": "2000-01-01" for k in range(crowd)}
        bad_days(st, m, 1900, 60, .01)
        monkeypatch.setattr(A.E, "names_only", lambda W, r, g, n, seed, bar=None: used.append(n) or .001)
        A.coach(st, cut(m, 1960))
        return used, bool(st.state["slots"][sid(EASY)].get("proved"))
    assert draws(0) == ([2000], True) and draws(399) == ([2000, 200000], False)


def bad_days(st, m, first, n, r):
    st.add("paper", [{"id": sid(EASY), "day": str(m.prices.index[first + k].date()), "w": {}, "r": r, "b": 0, "s": 0, "spy": 0, "late": False} for k in range(n)])


def test_a_strategy_that_slips_is_benched_studied_repaired_and_can_come_back(tmp_path):
    m, i = market.synthetic(9001, days=2000, edge_bps=8), sid(EASY)
    st = planted(tmp_path, m)
    A.trader(st, cut(m, 1900))
    bad_days(st, m, 1900, 5, -0.2)
    assert "Benched" in A.coach(st, cut(m, 1905))
    slot = st.state["slots"][i]
    assert slot["state"] == "bench" and st.state["repairs"] == [{"id": i, "cause": slot["why"]}] and slot["why"] in CURES
    A.scout(st, m, 30)
    mended = [q for q in st.state["queue"] if q.get("parent") == i and q["from"] == "fixed"]
    assert mended and st.state["repairs"] == [] and all(q["cured"] == slot["why"] for q in mended[:3])
    before = len(st.read("paper"))
    A.trader(st, cut(m, 1906))
    assert len(st.read("paper")) == before + 1                                     # still tracked while benched
    bad_days(st, m, 1906, 20, 0.01)
    assert "is back" in A.coach(st, cut(m, 1926)) and st.state["slots"][i]["state"] == "live"


def test_page_hides_sealed_years_until_they_are_opened(tmp_path):
    m = market.synthetic(9001, edge_bps=8)
    st = planted(tmp_path, m)
    A.trader(st, m)
    page.build(st, m)
    s = json.loads(st.page.read_text())["strategies"][0]
    assert s["cut"] == 1 and not s["good"] and s["checks"][6] is None
    A.judge(st, m)
    page.build(st, m)
    s = json.loads(st.page.read_text())["strategies"][0]
    assert s["cut"] == 0.75 and s["good"]


def test_pipeline_fills_in_as_each_agent_finishes(tmp_path):
    st, seen = store(tmp_path), {}
    for who in run.ORDER:
        run.turn(st, M, who, 40, 1)
        page.build(st, M)
        seen[who] = json.loads(st.page.read_text())["flow"]["round"]["n"]
    assert seen["scout"][0] >= 38 and seen["scout"][1:] == [None] * 8
    assert None not in seen["tester"][:7] and seen["tester"][7:] == [None, None]
    assert seen["judge"][7] is not None and seen["judge"][8] is None and None not in seen["trader"]
    assert seen["coach"][:7] == sorted(seen["coach"][:7], reverse=True)


def test_live_prices_compare_with_the_last_close(monkeypatch):
    monkeypatch.setenv("ALPACA_KEY_ID", "k")
    monkeypatch.setenv("ALPACA_SECRET_KEY", "s")

    def get(url, headers, form=None):
        if "start=2020-01-02" in url:
            return {}
        if "15Min" in url:
            return {"bars": {"SPY": [{"t": "2026-12-23T15:00:00Z", "c": 101}, {"t": "2026-12-23T15:15:00Z", "c": 102}], "KO": []}}
        return {"bars": {k: [{"t": "2026-12-22T05:00:00Z", "c": 100}, {"t": "2026-12-23T05:00:00Z", "c": 999}] for k in ("SPY", "KO")}}
    got = tick.moves({"strategies": [{"state": "live", "held": {"KO": 1}}]}, get, datetime(2026, 12, 23, 15, 40, tzinfo=timezone.utc))
    assert got["moves"] == {"SPY": 0.02} and got["day"] == "2026-12-23"


def test_live_prices_find_a_company_that_changed_its_ticker(monkeypatch):
    monkeypatch.setenv("ALPACA_KEY_ID", "k")
    monkeypatch.setenv("ALPACA_SECRET_KEY", "s")

    def get(url, headers, form=None):
        if "start=2020-01-02" in url:
            return {}
        names = ["OLD"] if "asof=2025-12-31" in url else ["SPY"]
        assert ("OLD" in url) and ("SPY" in url) != ("asof" in url)
        return {"bars": {n: [{"t": "2026-12-23T15:00:00Z", "c": 103}] if "15Min" in url else [{"t": "2026-12-22T05:00:00Z", "c": 100}] for n in names}}
    got = tick.moves({"strategies": [{"state": "live", "held": {"OLD": 1}}]}, get, datetime(2026, 12, 23, 15, 40, tzinfo=timezone.utc))
    assert got["moves"] == {"OLD": 0.03, "SPY": 0.03}


def test_health_counts_minutes_and_names_the_failed_step():
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:")
    runs = [{"id": k, "status": "completed", "conclusion": c, "name": "run", "run_started_at": now + "00:00Z", "updated_at": now + f"0{k}:10Z", "html_url": "u"} for k, c in ((1, "success"), (2, "failure"))]
    h = health.summarise(runs, lambda i: "Trader")
    assert h["minutes"] == 5 and h["runs"][1]["step"] == "Trader" and h["runs"][0]["step"] is None


def test_errors_reach_the_dashboard(tmp_path, monkeypatch):
    monkeypatch.setattr(run, "Store", lambda: store(tmp_path))
    monkeypatch.setattr(run, "prices", lambda p: (_ for _ in ()).throw(RuntimeError("the feed is down")))
    with pytest.raises(RuntimeError):
        run.main(["trader"])
    d = json.loads((tmp_path / "page.json").read_text())
    assert d["agents"]["trader"]["state"] == "stopped" and "the feed is down" in d["errors"][0]["what"]


def test_rejected_keys_are_reported_without_being_shown(monkeypatch, capsys):
    import urllib.error

    def no(url, headers, form=None):
        raise urllib.error.HTTPError(url, 401, "no", {}, None)
    monkeypatch.setenv("ALPACA_KEY_ID", " PKabcdef1 ")
    monkeypatch.setenv("ALPACA_SECRET_KEY", "supersecretvalue")
    with pytest.raises(alpaca.KeysRejected):
        market.alpaca(["SPY"], no)
    said = capsys.readouterr().out
    assert "abcdef1" not in said and "supersecret" not in said
    monkeypatch.setenv("ALPACA_KEY_ID", "supersecretvalue")
    monkeypatch.setenv("ALPACA_SECRET_KEY", "PKabcdef1")
    with pytest.raises(alpaca.KeysRejected, match="swapped"):
        market.alpaca(["SPY"], no)


def test_broker_accounts_sign_in_with_a_token():
    import urllib.error

    def get(url, headers, form=None):
        if "authx.sandbox" in url:
            return {"access_token": "T"}
        if url.startswith("https://data.sandbox") and headers == {"Authorization": "Bearer T"}:
            return {}
        raise urllib.error.HTTPError(url, 401, "no", {}, None)
    assert alpaca.sign_in("C", "S", get) == ("https://data.sandbox.alpaca.markets", {"Authorization": "Bearer T"})


def test_only_the_practice_accounts_can_send_orders_and_only_to_the_paper_address():
    for d in ("skud", "lab", "pc"):
        for p in (run.ROOT / d).glob("*.py"):
            t = p.read_text(encoding="utf-8")
            if p.name == "lives.py":
                t = t.replace("https://paper-api.alpaca.markets/v2/", "")
            if p.name == "revolving.py":                                       # only reads the list of company names
                t = t.replace("https://broker-api.sandbox.alpaca.markets/v1/assets", "").replace("https://paper-api.alpaca.markets/v2/assets", "")
            if p.name == "instant.py":                                         # only reads the opening hours
                t = t.replace("https://paper-api.alpaca.markets/v2/calendar", "")
            assert "v2/orders" not in t and "api.alpaca.markets" not in t and "broker-api" not in t, p.name


def late(seed=5, days=3000):
    """A made-up market where half the names only start halfway through."""
    m = market.synthetic(seed, days=days)
    p = m.prices.copy()
    p.iloc[:days // 2, 10:] = np.nan
    return market.Market(p, m.name, m.sealed_from)


def test_fund_strategies_live_on_the_funds_island(tmp_path):
    names = market.NAMES
    g = np.random.default_rng(0)
    p = pd.DataFrame(100 * np.cumprod(1 + g.normal(3e-4, .01, (1500, len(names))), 0), pd.bdate_range("2018-01-01", periods=1500), names)
    m, st = market.Market(p, "alpaca-x", "2022-06-01"), store(tmp_path)
    for _ in range(2):
        A.scout(st, m, 60)
        A.tester(st, m, 1)
    rows = A.history(st, m)
    assert {r["island"] for r in rows} == set(A.ISLANDS) - {"companies"} and all((r["island"] == "funds") == (r["spec"]["pool"] in market.BASKETS or r["spec"]["pool"] in market.SIDES) for r in rows)
    funds = next(r for r in rows if r["island"] == "funds")
    assert not weights(funds["spec"], m)[:, [names.index(s) for s in market.STOCKS]].any()


def test_full_files_roll_over(tmp_path, monkeypatch):
    monkeypatch.setattr("skud.store.FULL", 30)
    st = store(tmp_path)
    for k in range(9):
        st.add("lessons", [{"k": k, "pad": "x" * 10}])
    assert [r["k"] for r in st.read("lessons")] == list(range(9)) and len(st.files("lessons")) > 2


def test_beating_spy_means_more_than_being_calm():
    g = np.random.default_rng(0)

    def days(mean, sd):
        x = g.standard_normal(4000)
        return mean + sd * (x - x.mean()) / x.std()
    spy = days(4e-4, .011)
    for not_worth_it in (np.zeros(4000), spy * .3, spy * 1.5, days(-1e-4, .005)):
        assert not checks.beats_spy(not_worth_it, spy)[0]
    assert checks.beats_spy(spy + 2e-4, spy)[1]["how"] == "alone"
    assert checks.beats_spy(days(2e-4, .005), spy)[1]["how"] == "partner"


def test_team_never_uses_the_year_it_trades():
    m = market.synthetic(77, days=2600).research()
    specs = [random_spec(np.random.default_rng(k)) for k in range(40)]
    W, a, _ = team.walk(specs, m)
    cut_at = a + 252
    p = m.prices.copy()
    p.iloc[cut_at:] *= np.linspace(1, 3, 20)[None, :] ** np.linspace(0, 1, len(p) - cut_at)[:, None]
    again = team.walk(specs, market.Market(p, "x", "2090-01-01"))[0]
    assert W[a:].any() and np.allclose(W[:cut_at], again[:cut_at])


def test_team_forms_once_per_size_sits_one_exam_and_trades(tmp_path, monkeypatch):
    monkeypatch.setattr(team, "SIZES", [20, 40])
    m, st = market.synthetic(9003, days=3000, names=30, edge_bps=6), store(tmp_path)
    for n in range(2):
        for who in run.ORDER:
            run.turn(st, m, who, 40, 1)
    rows = A.teams(st, m)
    assert len({t["size"] for t in rows}) == len(rows) >= 1
    exams = [r for r in st.read("sealed") if r["id"] in {t["id"] for t in rows}]
    assert len(exams) <= 1
    newest = [t for t in rows if t["spec"]["team"]][-1]
    assert newest["id"] in st.state["slots"] and st.state["slots"][newest["id"]]["core"] and sum(k in {t["id"] for t in rows} for k in st.state["slots"]) == 1
    page.build(st, m)
    s = next(s for s in json.loads(st.page.read_text())["strategies"] if s.get("members"))
    assert len(s["members"]) == len(newest["spec"]["team"]) >= 3 and len(s["line"]) == 90 and len(s["checks"]) == 7


def test_random_picks_never_land_on_a_name_that_did_not_exist():
    m = late()
    dead = m.prices.isna().to_numpy()
    assert (m.returns[dead] == 0).all() and np.allclose(m.control[1:][dead[1:]], np.repeat(m.day[1:, None], 20, 1)[dead[1:]])
    assert (m.control[~dead] == m.returns[~dead]).all() and not weights(EASY, m)[dead].any()


def test_older_prices_join_without_a_jump_and_must_agree():
    days = pd.bdate_range("2015-01-01", "2017-01-01")
    g = np.random.default_rng(1)
    true = pd.DataFrame(100 * np.cumprod(1 + g.normal(0, .01, (len(days), 3)), 0), days, ["SPY", "AAPL", "KO"])
    new = true[true.index >= "2016-01-01"]
    older = {c: {str(d.date()): v / 7 for d, v in true[c][:"2016-03-31"].items()} for c in true}      # a different scale, as after a split
    older["KO"] = {d: 50 + 5 * g.random() for d in older["KO"]}                                         # not the same company at all
    got, joined, odd = market.lengthen(new, older, "2015-02-01")
    assert joined == ["SPY", "AAPL"] and odd == ["KO"] and got.index[0] == pd.Timestamp("2015-02-02")
    assert np.allclose(got["AAPL"], true["AAPL"]["2015-02-01":]) and got["KO"][:"2015-12-31"].isna().all()


def test_tiingo_downloads_in_batches_and_stops_at_the_limit():
    from skud import tiingo
    asked = []

    def get(url, headers):
        asked.append(url)
        assert headers == {"Authorization": "Token k"} and "k&" not in url
        if len(asked) == 4:
            raise urllib.error.HTTPError(url, 429, "", {}, None)
        return [{"date": "2010-01-04T00:00:00.000Z", "adjClose": 5.0}]
    one = tiingo.more(list("ABCDEF"), {}, "k", get, batch=2)
    two = tiingo.more(list("ABCDEF"), one, "k", get, batch=9)
    assert list(one) == ["A", "B"] and list(two) == ["A", "B", "C"] and two["C"] == {"2010-01-04": 5.0}


def test_longer_history_tests_everything_again_and_keeps_the_paper_record(tmp_path):
    m = market.synthetic(9001, days=2000, edge_bps=8)
    short = market.Market(m.prices.iloc[800:], "alpaca-a", m.sealed_from)
    long = market.Market(m.prices, "alpaca-b", m.sealed_from)
    st = store(tmp_path)
    for who in run.ORDER:
        run.turn(st, short, who, 20, 1)
    tested, before = {r["id"] for r in st.read("attempts")}, len(st.read("paper"))
    for who in run.ORDER:
        run.turn(st, long, who, 10, 1)
    again = {r["id"] for r in A.history(st, long)}
    assert tested < again and len(A.tried(st, long)) == len(again) and len(st.read("paper")) >= before
    assert all(A.is_good(i, A.looks(st, long), st.state["slots"]) or A.fit({r["id"]: r for r in A.history(st, long)}[i]) for i in st.state["slots"])


def test_the_price_check_never_asks_about_tomorrow():
    data = {"strategies": []}

    def get(url, headers, form=None):
        raise AssertionError("asked for prices with the market shut")
    for when in ("2026-12-24T00:43:00+00:00", "2026-12-23T14:35:00+00:00", "2026-12-26T18:00:00+00:00"):
        asked = []
        try:
            got = tick.moves(data, lambda u, h, f=None: asked.append(u) or get(u, h), datetime.fromisoformat(when))
        except Exception:
            got = "asked"
        assert (got == "asked") == (when == "2026-12-24T00:43:00+00:00"), when                  # 7:43 PM in New York: still that day's prices


def test_idle_money_earns_interest_but_interest_is_not_skill():
    m = market.synthetic(3)
    half = np.full((len(m.returns), m.returns.shape[1]), .5 / m.returns.shape[1])
    m.cash = np.full(len(m.returns), 2e-4)
    assert np.allclose(E.idle(half, m.cash), 1e-4) and len(m.research().cash) == len(m.research().prices)
    s = random_spec(np.random.default_rng(4), ["momentum"], ["all"])
    with_, without = checks.research(s, m.research(), 10, 1), checks.research(s, market.synthetic(3).research(), 10, 1)
    assert with_["stats"]["yearly"] >= without["stats"]["yearly"] and with_["alone"] == without["stats"]["yearly"]
    assert [c for c in with_["checks"] if c["check"] in ("costs", "luck")] == [c for c in without["checks"] if c["check"] in ("costs", "luck")]


def test_bill_rates_fall_back_to_the_saved_ones(tmp_path, monkeypatch):
    keep = tmp_path / "bills.json"
    monkeypatch.setattr(bills, "rates", lambda: {"2020-01-31": 1.0})
    assert bills.latest(keep) == {"2020-01-31": 1.0}

    def down():
        raise OSError
    monkeypatch.setattr(bills, "rates", down)
    assert bills.latest(keep) == {"2020-01-31": 1.0}


def test_skud_waits_when_told_to_slow_down(monkeypatch):
    asked, slept = [], []

    def busy(request, timeout):
        asked.append(1)
        if len(asked) < 3:
            raise urllib.error.HTTPError("x", 429, "slow down", {}, None)
        return io.BytesIO(b'{"ok": 1}')
    monkeypatch.setattr(alpaca.urllib.request, "urlopen", busy)
    assert alpaca.fetch("https://x", {}, wait=slept.append) == {"ok": 1} and slept == [4, 8]

    def no(request, timeout):
        asked.append(1)
        raise urllib.error.HTTPError("x", 403, "no", {}, None)
    monkeypatch.setattr(alpaca.urllib.request, "urlopen", no)
    asked.clear()
    with pytest.raises(urllib.error.HTTPError):
        alpaca.fetch("https://x", {}, wait=slept.append)
    assert len(asked) == 1


# ---------- the 1,000 companies

def tables(seed=0, names=40, years=(2019, 2020, 2021), edge=0.0):
    """Made-up yearly lists, 18 months before to a month after, where a fifth of the names change every year."""
    g = np.random.default_rng(seed)
    days, pool = pd.bdate_range("2017-07-03", "2022-01-31"), names * 2
    r = g.normal(3e-4, .01, (len(days), 1)) + g.normal(0, .015, (len(days), pool))
    if edge:
        for t in range(60, len(days)):
            past = r[t - 60:t].sum(0)
            r[t] += edge * (past - past.mean()) / past.std()
    p = pd.DataFrame(50 * np.cumprod(1 + r, 0), days, [f"C{k}" for k in range(pool)])
    out = {}
    for k, y in enumerate(years):
        have = list(p.columns[k * names // 5:k * names // 5 + names])
        out[y] = p.loc[f"{y - 2}-07-01":f"{y + 1}-01-31", list(g.permutation(have))]
    spy = pd.Series(r[:, 0], days)
    return out, spy[spy.index >= "2018-01-01"], p


BIG = {"signal": {"kind": "momentum", "n": 60, "skip": 0, "min": None, "blend": False}, "filter": {"kind": "none", "n": 0}, "exit": {"kind": "none", "x": 0},
       "hold": 5, "top": 5, "size": "equal", "pool": "companies"}


def test_yearly_lists_earn_what_the_named_companies_earned():
    t, spy, p = tables()
    m = big.Big(t, spy, "2021-06-01")
    W, days = weights(BIG, m), m.prices.index
    x = E.daily(W, m.returns, 0)[0]
    R = p.pct_change().reindex(days)
    assert days[0] == pd.Timestamp("2019-01-01") and W.sum(1).max() <= 1 + 1e-9
    for k in (30, 258, 259, 260, 261, 262, 263, 400, 520, 521, 522, 523, 524):                 # new years included
        w = dict(zip(m.names(k - 2), W[k - 2]))
        assert np.isclose(x[k], sum(v * R.iloc[k][c] for c, v in w.items() if v)), days[k]
    for k in range(5, len(days), 7):                                                          # only that year's names, and the right ones
        mine = t[days[k].year]
        assert set(m.names(k)) == set(mine.columns)
    stay = set(t[2019].columns) & set(t[2020].columns)
    a, b = m.names(100), m.names(300)
    assert stay and all(a.index(c) == b.index(c) for c in stay)                               # staying on the list is not a trade


def test_the_big_list_never_sees_the_future():
    t, spy, p = tables(1)
    m = big.Big(t, spy, "2021-01-01")
    r = m.research()
    assert r.prices.index[-1] < pd.Timestamp("2021-01-01") and 2021 not in r.tables
    n = len(r.returns)
    np.testing.assert_allclose(r.returns, m.returns[:n])
    for s in (BIG, {**BIG, "signal": {**BIG["signal"], "blend": True}}, {**BIG, "exit": {"kind": "vol", "x": 2.0}, "filter": {"kind": "market_above_average", "n": 50}}):
        np.testing.assert_allclose(weights(s, r), weights(s, m)[:n])


def test_a_dead_company_neither_earns_nor_makes_luck_easy():
    t, spy, _ = tables(2)
    t[2019] = t[2019].copy()
    t[2019].iloc[t[2019].index.searchsorted(pd.Timestamp("2019-06-03")):, 3] = np.nan
    m = big.Big(t, spy, "2021-01-01")
    k = m.prices.index.get_loc(pd.Timestamp("2019-09-02"))
    assert m.returns[k, 3] == 0 and np.isclose(m.control[k, 3], m.day[k]) and m.day[k] != 0
    assert weights(BIG, m)[k, 3] == 0


def test_counting_only_the_names_held_gives_the_same_luck():
    g = np.random.default_rng(3)
    held, R = np.zeros((500, 400)), g.normal(0, .01, (500, 400))
    for t in range(500):
        held[t, g.choice(400, 6, False)] = 1 / 6
    turn = g.random(500)
    few = E.shuffled(held, turn, R, 5, 1)
    gen = np.random.default_rng(1)
    for i in range(5):
        k, perm = int(gen.integers(60, 440)), gen.permutation(np.arange(400))
        x = (np.roll(held, -k, 0) * R[:, perm]).sum(1) - np.roll(turn, -k) * E.COST
        assert np.isclose(few[0][i], E.sharpe(x), atol=1e-3)


def test_luck_on_the_big_list_is_fair_and_a_real_pattern_shows():
    p = []
    for s in range(10):
        t, spy, _ = tables(20 + s, 320)
        r = checks.research(BIG, wrap(big.Big(t, spy, "2022-06-01")), 1, s)
        p.append(r["checks"][1]["got"] if len(r["checks"]) > 1 else .9)
    assert .2 < np.mean(p) < .85
    t, spy, _ = tables(7, 320, edge=1.5e-3)
    assert checks.research(BIG, wrap(big.Big(t, spy, "2022-06-01")), 1, 1)["checks"][1]["got"] < .01


def wrap(b):
    """Skud's usual market with the companies attached, both ending on the same day."""
    days = b.prices.index
    g = np.random.default_rng(0)
    m = market.Market(pd.DataFrame(np.cumprod(1 + np.c_[b.spy, g.normal(3e-4, .01, (len(days), 12))], 0) * 50, days, ["SPY"] + [f"F{k}" for k in range(12)]), "made-up", b.sealed_from)
    m.big = b
    return m


def test_the_whole_loop_with_companies(tmp_path):
    t, spy, p = tables(4, 60, edge=1.5e-3)
    st, m = store(tmp_path), wrap(big.Big(t, spy, "2021-01-01"))
    for who in ("scout", "tester", "judge", "trader", "coach"):
        run.turn(st, m, who, 60, 1)
    rows = st.read("attempts")
    mine = [r for r in rows if r["island"] == "companies"]
    assert len(mine) > 12 and all((r["spec"]["pool"] == "companies") == (r["island"] == "companies") for r in rows) and min(r["spec"]["top"] for r in mine) >= 5
    assert not any(r["spec"]["pool"] == "companies" for r in A.unbred(A.history(st, m)))
    page.build(st, m)
    d = json.loads(st.page.read_text())
    assert "companies" in d["flow"]["lanes"] and all("spy" in s and s["from"][:4] == "2019" for s in d["strategies"] if s["island"] == "companies")
    # Paper: what is written down must match what the named companies then earned.
    i = next(r["id"] for r in mine if r["checks"][0]["ok"])
    (st.root / "paper.jsonl").unlink(missing_ok=True)
    st.state["slots"] = {i: {"start": str(m.prices.index[255].date()), "state": "live", "since": str(m.prices.index[255].date()), "returns": 0}}
    keep, A.fit = A.fit, lambda r: r["id"] == i
    try:
        A.trader(st, m)
    finally:
        A.fit = keep
    log, R = [r for r in st.read("paper") if r["id"] == i], p.pct_change()
    assert len(log) > 200
    for a, b, c in zip(log, log[1:], log[2:]):                                             # bought a day after deciding, first earning the day after that
        fees = (c["b"] + c["s"]) * E.COST
        assert abs(c["r"] - sum(w * R.loc[c["day"], n] for n, w in a["w"].items())) <= fees + 1e-5


def test_saved_years_come_back_the_same(tmp_path):
    t = tables()[0][2019].astype(np.float32)
    t.iloc[3, 2] = np.nan
    big.pack({k: t * (n + 1) for n, k in enumerate(big.FIELDS)}, tmp_path / "2019.npz")
    got = big.unpack(tmp_path / "2019.npz")
    assert list(got) == list(big.FIELDS)
    pd.testing.assert_frame_equal(got["vwap"], t * 6, check_freq=False, check_column_type=False)


def test_every_island_gets_a_few_places_in_the_core(tmp_path, monkeypatch):
    st, m = store(tmp_path), wrap(big.Big(*tables(5, 60)[:2], "2021-01-01"))
    monkeypatch.setattr(A, "ALIKE", 1.1)
    kinds, rows = ANY, []
    for k, isl in enumerate(["trend", "steady", "wild", "rebound", "funds"]):
        rows += [fake({**EASY, "signal": {**EASY["signal"], "kind": kinds[(k * 6 + j) % len(kinds)], "n": 60 + k}}, m, z=5, n=2, island=isl,
                      alone=.2) for j in range(6)]
    for r in rows:
        r["spec"]["pool"] = "sectors" if r["island"] == "funds" else "all"
        r["id"] = sid(r["spec"])
    st.add("attempts", rows)
    A.trader(st, m)
    count = lambda k: sum(s["core"] and i in {r["id"] for r in rows if r["island"] == k} for i, s in st.state["slots"].items())
    assert sum(map(count, A.ISLANDS)) == A.LIVE and count("funds") >= 3
    more = [fake({**BIG, "hold": h, "signal": {**BIG["signal"], "kind": k}}, m, z=2, n=1, island="companies", alone=.2) for h, k in ((5, "calm"), (10, "beta"), (21, "momentum"), (3, "bands"))]
    st.add("attempts", more)
    rows += more
    A.trader(st, m)
    assert count("companies") == 3 and sum(map(count, A.ISLANDS)) == A.LIVE and min(map(count, ("trend", "steady", "wild", "rebound", "funds"))) >= 3


def test_a_broken_run_is_tried_again_without_waiting_for_the_next_planned_one():
    from datetime import datetime, timedelta, timezone
    from skud import due
    t = datetime(2026, 12, 24, 13, 56, tzinfo=timezone.utc)
    later = lambda h: t + timedelta(hours=h)
    assert not due.owed(t, later(3)) and due.owed(t, later(3), broke=True) and not due.owed(t, later(1), broke=True) and due.owed(t, later(8.5))


def test_replaced_runs_and_tryouts_are_not_failures_but_cost_minutes():
    from datetime import datetime, timezone
    from skud import health
    t = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    run = lambda **k: {"status": "completed", "conclusion": "success", "head_branch": "main", "run_started_at": t, "updated_at": t, "name": "run", "id": 1, "html_url": ""} | k
    h = health.summarise([run(), run(conclusion="cancelled"), run(conclusion="failure", head_branch="try"), run(conclusion="failure")], lambda i: "Judge")
    assert [r["ok"] for r in h["runs"]] == [True, False] and h["minutes"] == 4
