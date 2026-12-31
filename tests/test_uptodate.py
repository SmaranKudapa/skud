"""The watch over results that stop being updated without a sound."""
import gzip
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from skud import uptodate as U

ROOT = Path(__file__).parents[1]
NOW = datetime(2027, 6, 16, 15, tzinfo=timezone.utc)                 # a Wednesday


@pytest.fixture
def fine(tmp_path):
    """A data branch on which everything is new."""
    (tmp_path / "data").mkdir(); (tmp_path / "site").mkdir()
    at = (NOW - timedelta(hours=5)).isoformat()
    put = lambda f, x: (tmp_path / f).write_text(x if isinstance(x, str) else json.dumps(x), encoding="utf-8")
    for f in U.FILES:
        put(f, {"at": at})
    put("site/club.json", {"at": at, "read": dict.fromkeys(("rain", "heat", "airports", "mortgages"), "2027-06-16")})
    put("site/labs.json", {"at": at, "stocks": {"round": {"at": "2027-06-15"}}, "bets": {"round": {"at": "2027-06-15"}}})
    put("data/paper.jsonl", '{"day":"2027-01-05"}\n'); put("data/paper.2.jsonl", '{"day":"2027-06-15"}\n')
    put("data/live-bets.json", [{"day": "2027-06-17"}]); put("data/forecasts.json", [{"written": at}]); put("data/bills.json", {"2027-04-30": 4, "2027-05-31": 4})
    put("data/track.jsonl", "".join(json.dumps({"subject": s, "at": at}) + "\n" for s in ("rain", "heat", "markets")))
    (tmp_path / "data/record-2027-06.jsonl.gz").write_bytes(gzip.compress(json.dumps({"at": at, "jobs": {str(k): 1 for k in range(40)}, "apps": {}, "ships": {}, "flyers": []}).encode()))
    put("data/lab-new.json", {"at": at, "follow": {"began": at}}); put("data/lab-old.json", {"at": "2026-12-30T00:00:00Z"})
    return tmp_path, put


def test_quiet_when_all_is_new(fine):
    assert U.Look(fine[0], NOW).all() == []


def test_everything_is_missed_when_all_stands_still(fine):
    said = "\n".join(U.Look(fine[0], NOW + timedelta(days=100)).all())
    assert all(f in said for f, (most, *_) in U.FILES.items() if most < 100) and all(x in said for x in ("Prices on paper", "tomorrow's heat", "happens, rain", "airports", "Forecasts", "Round of research, bets", "today, ships", "On trial, new", "government bills"))
    assert "lab-old" not in said and "On trial, old" not in said and "januaryfunds" not in said


def test_one_part_that_stops_is_seen_although_its_file_is_new(fine):
    at, put = fine
    hit = lambda: U.Look(at, NOW).all()
    put("site/club.json", {"at": NOW.isoformat(), "read": {"heat": "2027-06-16", "airports": "2027-06-10", "mortgages": "2027-06-10"}})
    assert len(b := hit()) == 1 and "rain" in b[0]
    put("site/club.json", {"at": NOW.isoformat(), "read": dict.fromkeys(("rain", "heat", "airports", "mortgages"), "2027-06-16")})
    (at / "data/record-2027-06.jsonl.gz").write_bytes(gzip.compress(json.dumps({"at": NOW.isoformat(), "jobs": {"A": 1}, "apps": {}, "ships": {}}).encode()))
    assert [x.split(":")[0] for x in hit()] == ["Written down today, jobs", "Written down today, flyers"]


def test_a_file_that_is_gone_or_broken_does_not_hide_the_rest(fine):
    at, put = fine
    (at / "data/forecasts.json").unlink(); put("data/track.jsonl", "<html>"); (at / "site/watch.json").unlink(); put("site/lives.json", {"at": NOW.isoformat(), "trouble": "Stopped"})
    b = U.Look(at, NOW).all()
    assert len(b) == 4 and any("site/watch.json: nothing there" in x for x in b) and any("stand still" in x for x in b)


def test_whatever_passes_everything_must_be_attacked(fine):
    at, put = fine
    put("data/mill.json", [{"name": n, "at": "2027-06-01T00:00:00Z", "hidden": {"ok": n != "c"}} for n in "abc"]); put("data/breaker-mill.json", [{"name": "a"}])
    b = U.Look(at, NOW).all()
    assert len(b) == 1 and b[0].startswith("Passed everything and was never attacked, mill: b")


def test_weekends_and_holidays_are_no_alarm():
    friday = "2027-05-28T20:52:00Z"                                  # Monday the 31st is a holiday
    assert U.age(friday, datetime(2027, 6, 1, 14, tzinfo=timezone.utc), True) < 2 < U.age(friday, datetime(2027, 6, 2, 14, tzinfo=timezone.utc), True)


def test_a_trial_with_its_answer_is_over(fine):
    at, put = fine
    put("site/words-2027.json", {"at": "2027-03-01T00:00:00Z", "over": "no"})
    assert U.Look(at, NOW).all() == []


def test_the_list_names_workflows_that_exist():
    for f, (_, who, *_) in U.FILES.items():
        assert (ROOT / ".github/workflows" / re.match(r"[\w-]+\.yml", who)[0]).exists(), f


def test_the_two_counts_of_new_months_are_allowed_to_fail_loudly():
    text = (ROOT / ".github/workflows/lab.yml").read_text(encoding="utf-8")
    assert "continue-on-error: ${{ inputs.what != 'monthend_live' && inputs.what != 'januaryfunds_live' }}" in text
