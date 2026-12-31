"""The ledger of used data: it must count every look once, know what is a part of what, and warn when a docstring claims time that others have opened."""
import json

import pytest

from lab import ledger as L

GOT, HAND = L.book()


def row(id="a", kind="k", data=("SPY",), first="2023-01", last="2026-12", stage="opened", n=1, same=()):
    return {"id": id, "lab": "stocks", "kind": kind, "data": list(data), "from": first, "to": last, "stage": stage, "n": n, "note": "", "same": list(same)}


def test_what_is_a_part_of_what():
    assert L.alike("kalshi", "kalshi/words") and L.alike("kalshi/words", "kalshi") and L.alike("spy", "SPY") and L.alike("all-funds", "TLT")
    assert not L.alike("kalshi/words", "kalshi/weather") and not L.alike("SPY/minutes", "SPY") and not L.alike("kalshi/transport/airports", "kalshi/transport/airports-daily")
    assert not L.alike("all-funds", "VFINX") and not L.alike("all-funds", "kalshi") and not L.alike("all-funds", "SPY/minutes")


def test_only_the_time_asked_for_counts():
    rows = [row(), row("b", first="2003-01", last="2022-12", stage="known"), row("c", data=["TLT"])]
    assert [r["id"] for r in L.seen(rows, ["SPY"], "2023-01", "2026-12")] == ["a"]
    assert [r["id"] for r in L.seen(rows, ["SPY"], "2022-12", "2023-01")] == ["a", "b"]
    assert L.related(rows, ["SPY", "TLT"], "k", "2023-01", "2026-12") == {"a": 1, "c": 1} and L.related(rows, ["SPY"], "other", "2023-01", "2026-12") == {}


def test_an_idea_with_several_stretches_counts_once_and_mill_lines_add_up():
    rows = [row(), row(first="2026-02"), row("fundmill", n=3), row("fundmill", n=2, data=["SPY", "TLT"])]
    assert L.related(rows, ["SPY"], "k", "2023-01", "2026-12") == {"a": 1, "fundmill": 5}


def test_the_bar():
    assert L.bar(0) == .05 and L.bar(8) == pytest.approx(.01) and L.bar(2, .01) == pytest.approx(.005) and L.bar(9) < L.bar(8)


def test_words_for_time():
    assert L.when("2023") == ("2023-01", "2023-12") and L.when("2023-2026") == ("2023-01", "2026-12") and L.when("2025-07..2026-01") == ("2025-07", "2026-01") and L.when("2025-07") == ("2025-07", "2025-07")
    assert L.when("SPY") is None and L.when("2025-13") is None
    with pytest.raises(ValueError):
        L.when("2026-2023")


def test_the_mills_are_counted_by_step():
    made = {"fundmill": [{"funds": "spy+tlt", "first": {"z": 1}}, {"funds": "spy+tlt", "first": {"z": 3}, "exam": {"z": 1}}, {"funds": "gld", "few": "too few"}],
            "centurymill": [{"first": {}, "exam": {}, "hidden": {}}], "oddsmill": [{"rule": "(soccer == 1)", "first": {}, "exam": {"why": "too few"}}]}
    rows, gone = L.mills(made.get)
    n = {(r["id"], r["from"], r["stage"]): r["n"] for r in rows}
    assert n == {("fundmill", "2003-01", "known"): 2, ("fundmill", "2013-01", "known"): 1, ("centurymill", "1928-01", "known"): 1, ("centurymill", "1968-01", "known"): 1, ("centurymill", "2000-01", "opened"): 1, ("oddsmill", "2001-01", "known"): 1}
    assert set(gone) == set(L.MILLS) - set(made) and rows[0]["data"] == ["SPY", "TLT"]


def test_the_groups_are_those_of_the_mills():
    from lab import pickmill
    assert {k: v.lower().split() for k, v in L.GROUPS.items()} == pickmill.GROUPS


def test_a_claim_on_opened_years_is_warned_about():
    rows = [row("old"), row("older", kind="k"), row("far", kind="z")]
    entry = {"id": "new", "kind": "k", "data": ["SPY"], "same_days_as": ["old"]}
    got = " | ".join(L.check("Hidden years        2023 on, opened once and only on a pass.", "new", rows, entry))
    assert "opened by 2 of the same kind (k): old, older" in got and "2.5%" in got and "other kinds: far" in got and "same days as old" in got
    got = " | ".join(L.check("Nobody here has looked at 2020 to 2024.", "new", rows, entry | {"same_days_as": []}))
    assert "It says nobody looked, but 2020-01 to 2024-12" in got


def test_untouched_years_and_an_ideas_own_look_give_no_warning():
    entry = {"id": "new", "kind": "k", "data": ["VFINX"]}
    assert L.check("Nobody here has looked at 1987 to 2002.", "new", [row(), row("new", data=["VFINX"])], entry) == []


def test_an_idea_without_a_line_is_guessed_from_its_text():
    got = L.check("Rule as in old.py, on SPY.\nHidden years   2023 on", "new", [row("old")])
    assert "no line" in got[0] and "opened by 1 of the same kind" in got[1]
    assert L.check("Something about cheese.", "new", [row()])[1].startswith("No data")


def test_the_real_book():
    assert len({e["id"] for e in GOT["entries"]}) == len(GOT["entries"]) and all(e["lab"] in ("stocks", "bets") and e["data"] and e["kind"] for e in GOT["entries"])
    known = {e["id"] for e in GOT["entries"]}
    assert all(x in known for e in GOT["entries"] for x in e.get("same_days_as", []))
    month = L.related(HAND, ["SPY", "TLT"], "month-end and rebalancing", "2023-01", "2026-12")
    assert {"monthend", "longer", "drift"} <= set(month) and L.related(HAND, ["VFINX"], "month-end and rebalancing", "1980-01", "2002-12") == {}
    assert sum(r["n"] for r in HAND if r["id"].startswith("bots-") and r["stage"] == "opened") == 26
    kinds = {e["kind"] for e in GOT["entries"]} | {m[1] for m in L.MILLS.values()}
    assert all(not x["kind"] or x["kind"] in kinds for x in GOT["free"])


def test_a_missing_line_and_a_forgotten_opening_are_named(tmp_path):
    (tmp_path / "lab").mkdir()
    (tmp_path / "lab" / "families.json").write_text(json.dumps({"stocks": {"x": ["a", "b"]}}))
    got = {"entries": [{"id": "a", "looks": [["2003-01", "2022-12", "known"]]}]}
    assert set(L.missing(got, {"lab-a": {"sealed": {"ok": False}}}.get, tmp_path)) == {"a: its hidden time was opened, the line doesn't say so", "b: no line"}


def test_a_bad_line_is_refused(tmp_path):
    for look in (["2023", "2026-12", "opened"], ["2026-12", "2023-01", "opened"], ["2023-01", "2026-12", "seen"]):
        f = tmp_path / "l.json"
        f.write_text(json.dumps({"entries": [{"id": "a", "lab": "stocks", "kind": "k", "data": ["SPY"], "looks": [look]}]}))
        with pytest.raises(ValueError):
            L.book(f)


def test_leaning_on_eight_old_results_makes_five_percent_kinder_and_the_rule_mends_it():
    import numpy as np
    from statistics import NormalDist
    g, B, cut = np.random.default_rng(3), 200_000, NormalDist().inv_cdf
    old = .4 ** .5 * g.standard_normal((B, 1)) + .6 ** .5 * g.standard_normal((B, 8))
    new = .6 * old.max(1) + .8 * g.standard_normal(B)
    assert .13 < (new > cut(.95)).mean() < .16 and (new > cut(1 - L.bar(8))).mean() < .045
