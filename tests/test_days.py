"""Ideas about days on which somebody must trade, and the smaller farm."""
import numpy as np
import pandas as pd
import pytest

from skud import agents as A, checks, days, engine as E, market, page
from skud.store import Store
from skud.strategy import FIXES, GRID, KNOWN, REASONED, check, cross, dated, family, fix, neighbours, random_spec, sid, weights, words, name

IDEA = next(s for s in REASONED if s["pool"] == "balance" and s["signal"]["n"] == 15 and s["hold"] == 4 and s["signal"]["min"] == .01)
OPEN = pd.bdate_range("2004-06-01", "2024-12-31")
OPEN = OPEN[~np.isin(OPEN.values.astype("M8[D]"), days.closed(2004, 2025))]


def two(seed, push=0.0, always=0.0, bounce=0.0, names=("SPY", "TLT"), size=1.0):
    """Stocks and bonds that nobody can foretell. push: what the one that is 2% behind gets in the month's last four days. always: what both get then, whoever is behind.
    bounce: what the one behind over 15 days gets on every day of the month."""
    g, n = np.random.default_rng(seed), len(OPEN)
    r = np.c_[g.normal(4e-4, .011 * size, n), g.normal(1.5e-4, .008 * size, n)]
    for _, k in pd.Series(range(n), OPEN).groupby(OPEN.to_period("M")):
        k = k.to_numpy()
        gain = np.prod(1 + r[k[:-5]], 0) - 1 if len(k) > 5 else np.zeros(2)
        r[k[-4:]] += always / 4
        if abs(gain[0] - gain[1]) >= .02:
            r[k[-4:], int(gain[0] > gain[1])] += push / 4
    for t in range(20, n) if bounce else []:
        past = r[t - 16:t - 1].sum(0)
        r[t, int(past[0] > past[1])] += bounce
    r = np.repeat(r, len(names) // 2, 1) + (g.normal(0, .001, (n, len(names))) if len(names) > 2 else 0)
    half = len(names) // 2
    return market.Market(pd.DataFrame(100 * np.cumprod(1 + r, 0), OPEN, list(names)), "made-up", "2023-01-01", [0] * half + [1] * half)


def test_the_calendar_knows_the_last_days_of_a_month():
    d = pd.DatetimeIndex(["2024-03-27", "2024-03-28", "2025-12-24", "2025-12-31", "2021-12-30", "2026-05-22", "2021-06-17", "2022-06-17"])
    assert days.left(d).tolist() == [1, 0, 4, 0, 1, 4, 9, 8]                      # Good Friday, Christmas, Memorial Day, and Juneteenth only since 2022
    at = days.openings(OPEN, 4)
    assert len(at) == len(set(zip(OPEN[at].year, OPEN[at].month))) >= 245 and set(days.left(OPEN)[at]) == {5}
    assert all(days.openings(OPEN[:n], 4).tolist() == at[at < n].tolist() for n in range(3000, 3030))


def test_it_holds_the_last_days_of_the_month_and_whoever_was_behind():
    m = two(1)
    _, held, _ = E.daily(weights(IDEA, m), m.returns)
    on, P = np.flatnonzero(held.sum(1)), m.prices.to_numpy()
    assert set(days.left(OPEN)[on]) == {0, 1, 2, 3} and len(on) % 4 == 0 and .3 * 247 < len(on) / 4 < 247
    for t in on[::4]:
        gain = P[t - 2] / P[t - 17] - 1
        assert held[t, int(gain[0] > gain[1])] == 1 and abs(gain[0] - gain[1]) > .02


def test_no_day_idea_uses_a_later_price_and_paper_sees_the_same():
    m = two(2, names=tuple(market.SIDES["mixes"]))
    p = m.prices.copy()
    p.iloc[3000:] *= np.random.default_rng(0).uniform(.5, 2, p.iloc[3000:].shape)
    other = market.Market(p, "x", m.sealed_from, m.groups)
    for s in REASONED:
        W = weights(s, m)
        assert W.any() and W.sum(1).max() <= 1 + 1e-9 and (W > 0).sum(1).max() <= s["top"]
        np.testing.assert_array_equal(W[:3000], weights(s, other)[:3000])
        for n in (2990, 2994, 3003):
            short = market.Market(m.prices.iloc[:n], "x", m.sealed_from, m.groups)
            np.testing.assert_array_equal(weights(s, short), W[:n])
            np.testing.assert_array_equal(A.recent(s, short, 7), W[n - 7:n])


def test_the_parts_only_come_together_and_nothing_else_gets_them():
    assert len({sid(check(s)) for s in REASONED}) == len(REASONED) == 54 and {family(s) for s in REASONED} == {"month_end"}
    off = {"kind": "none", "n": 0}
    for bad in ({**IDEA, "filter": off}, {**IDEA, "hold": 5}, {**IDEA, "pool": "all"}, {**IDEA, "pool": "companies"}, {**IDEA, "top": 2}, {**KNOWN[0]["spec"], "filter": IDEA["filter"], "hold": 4}, {**KNOWN[0]["spec"], "pool": "balance"}):
        with pytest.raises(ValueError):
            check(bad)
    g = np.random.default_rng(0)
    assert not any(dated(random_spec(g)) for _ in range(500))
    assert cross(IDEA, KNOWN[0]["spec"], g) == IDEA and cross(KNOWN[0]["spec"], IDEA, g) == KNOWN[0]["spec"]
    for s in REASONED:
        assert len(neighbours(s)) == 4 and all(dated(t) for _, t in neighbours(s)) and "month" in words(s) and name(s)
        assert all(t is None or (dated(t) and check(t)) for t in (fix(s, how, g) for how in FIXES))
    assert "balance" not in market.POOLS and "balance" not in market.BASKETS           # lab/ruler.py and random ideas go through these


def test_only_the_reason_passes_not_the_time_of_the_month_or_the_habit():
    ask = lambda **k: np.array([list(checks.right_days(IDEA, two(s, **k).research())[0].values()) for s in range(12)])
    push, always, bounce, nothing = ask(push=.012), ask(always=.012), ask(bounce=.003), ask()
    assert (push.max(1) <= .01).sum() >= 9
    assert (always[:, 0] <= .01).sum() >= 9 and (always[:, 1] <= .01).sum() <= 1       # everything rises at the month's end: right days, but knowing who is behind adds nothing
    assert (bounce[:, 0] <= .01).sum() <= 2                                            # whoever is behind always comes back: nothing special about these days
    assert (nothing.max(1) <= .01).sum() == 0


def test_the_extra_controls_can_stop_an_idea_and_never_help_one(monkeypatch):
    m = two(3, push=.02).research()
    luck = lambda: next(c for c in checks.research(IDEA, m, 100, 1)["checks"] if c["check"] == "luck")
    assert luck()["ok"] and {"days", "names"} <= set(luck())
    monkeypatch.setattr(checks, "right_days", lambda s, m: ({"days": .001, "names": .02}, 0, [0, 0]))
    assert not luck()["ok"]


def test_the_scout_asks_them_once_and_the_judge_never_opens_the_hidden_years_for_them(tmp_path):
    st, m = Store(tmp_path, tmp_path / "page.json"), two(3, push=.02, names=tuple(market.SIDES["mixes"]))
    assert "54 with a reason" in A.scout(st, m, 20)
    st.state["queue"] = [q for q in st.state["queue"] if dated(q["spec"])]
    assert len(st.state["queue"]) == 54 and all(q["island"] == "funds" and q["paper_only"] and q["from"] == "reason" for q in st.state["queue"])
    A.tester(st, m, 1)
    rows = A.history(st, m)
    assert any(A.far(r) == checks.RESEARCH for r in rows) and not any(r in A.unbred(rows) for r in rows)
    st.add("attempts", [{**next(r for r in rows if A.far(r) == checks.RESEARCH), "id": "x", "paper_only": False}])       # even if the mark were lost
    A.judge(st, m)
    assert st.read("sealed") == [] and "reason" not in A.scout(st, m, 20)
    A.trader(st, m)
    A.coach(st, m)
    page.build(st, m)
    assert any(dated(r["spec"]) and r["id"] in st.state["slots"] for r in rows)


def row(s, m, own, z=4.0):
    return {"id": sid(s), "spec": s, "name": "x", "from": "random", "checks": [{"check": "costs", "ok": True}, {"check": "luck", "ok": False, "z": z, "own": own}], "cause": "luck", "market": m.name,
            "version": checks.VERSION, "stats": {"yearly": .1, "sharpe": 1, "worst_drop": -.5}, "sd": .01, "needs": 50, "island": "trend", "round": 1, "attempts": 1, "at": "2020-01-01T"}


def test_new_ones_must_have_decided_well_and_running_ones_get_their_60_days(tmp_path, monkeypatch):
    monkeypatch.setattr(A, "ALIKE", 1.1)
    m, st = market.synthetic(9001, days=2000), Store(tmp_path, tmp_path / "page.json")
    base = {"signal": {"kind": "momentum", "n": 60, "skip": 0, "min": None, "blend": False}, "filter": {"kind": "none", "n": 0}, "exit": {"kind": "none", "x": 0}, "hold": 5, "top": 5, "size": "equal", "pool": "all"}
    specs = [{**base, "signal": {**base["signal"], "n": n}} for n in range(30, 130)]
    drawn = {sid(s) for s in specs if A.seed_of(sid(s)) % A.CONTROL == 0}
    plain = [s for s in specs if sid(s) not in drawn]
    good, bad, old, older = plain[0], plain[1], plain[2], plain[3]
    st.add("attempts", [row(s, m, 1.5 if s == good else 0.2) for s in specs])
    day = [str(d.date()) for d in m.prices.index]
    for s, n in ((old, 59), (older, 60)):
        st.state["slots"][sid(s)] = {"start": day[1900 - n], "state": "live", "since": day[1900 - n], "returns": 0}
        st.add("paper", [{"id": sid(s), "day": d, "w": {}, "r": 0, "b": 0, "s": 0, "spy": 0, "late": False} for d in day[1900 - n:1900]])
    before = len(st.read("paper"))
    A.trader(st, market.Market(m.prices.iloc[:1901], m.name, m.sealed_from, m.groups))
    slots = st.state["slots"]
    assert drawn and set(slots) == drawn | {sid(good), sid(old)} and sid(bad) not in st.state["gone"]
    assert st.state["gone"][sid(older)]["why"] == "made room" and len(st.read("paper")) == before + len(slots)       # nothing written down is lost


def test_the_luck_bar_goes_on_falling_after_ten_thousand_ideas():
    assert checks.bar(1) == .05 and checks.bar(7993) == pytest.approx(1 / 7993) and checks.bar(50_000) == pytest.approx(1 / 50_000) and checks.bar(10 ** 9) == 1e-6
