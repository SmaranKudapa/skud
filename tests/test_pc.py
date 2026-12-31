"""The background program for your own computer."""
import gzip
import json
import subprocess
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from pc import collect, engine
from skud import due

NOW = datetime(2026, 12, 24, 22, 30, tzinfo=timezone.utc)


class Keys(dict):
    def get(self, *_):
        return {n: "x" for n in engine.KEYS} if self else {n: "" for n in engine.KEYS}


@pytest.fixture
def e(tmp_path, monkeypatch):
    monkeypatch.setattr(engine, "HOME", tmp_path)
    monkeypatch.setattr(engine, "SETTINGS", tmp_path / "settings.json")
    monkeypatch.setattr(engine, "LOG", tmp_path / "log.txt")
    monkeypatch.setattr(engine, "on_battery", lambda: False)
    monkeypatch.setattr(engine, "full_screen", lambda: False)
    x = engine.Engine(Keys(a=1))
    x.did = []
    monkeypatch.setattr(x, "call", lambda args, *a, **k: x.did.append(" ".join(map(str, args))) or "")
    monkeypatch.setattr(x, "beat", lambda on, running=False: x.did.append(f"beat {on}") or setattr(x, "told", on))
    return x


def test_github_only_steps_back_while_the_computer_is_awake_and_ready(tmp_path, monkeypatch):
    monkeypatch.setattr(due, "ROOT", tmp_path)
    (tmp_path / "site").mkdir()
    assert not due.at_home(NOW)
    say = lambda **k: (tmp_path / "site/pc.json").write_text(json.dumps({"on": True, "ready": True, "at": "2026-12-24T22:10:00Z"} | k))
    say()
    assert due.at_home(NOW) and not due.at_home(NOW + timedelta(hours=1))
    say(on=False)
    assert not due.at_home(NOW)
    say(ready=False)
    assert not due.at_home(NOW)


def test_nothing_starts_while_paused_and_github_is_told_once(e):
    e.keep(on=False)
    e.step()                                               # the last time it was on may have ended without a goodbye, so it always says it once
    e.step()
    e.step()
    assert e.did == ["beat False"] and e.doing == "Paused"


def test_a_two_hour_pause_ends_by_itself(e):
    e.keep(on=False, until=time.time() + 60)
    assert e.held().startswith("Paused until")
    e.keep(until=time.time() - 1)
    assert e.held() is None and e.s["on"]


def test_it_rests_on_battery_and_during_games_unless_told_not_to(e, monkeypatch):
    monkeypatch.setattr(engine, "full_screen", lambda: True)
    assert "full screen" in e.held()
    e.keep(games=False)
    monkeypatch.setattr(engine, "on_battery", lambda: True)
    assert "battery" in e.held()
    e.keep(battery=False)
    assert e.held() is None
    e.vault = Keys()
    assert "keys" in e.held()


def test_a_stock_run_does_all_five_steps_and_a_broken_one_is_marked(e, monkeypatch):
    e.s["ready"] = True
    said = {"go": "yes", "ready": "yes"}
    monkeypatch.setattr(e, "says", lambda *a, **k: said)
    monkeypatch.setattr(e, "load", lambda: None)
    monkeypatch.setattr(e, "github", lambda path, body=None: {"total_count": 0})
    monkeypatch.setattr(e, "python", lambda *a, **k: e.did.append(a[-1]))
    e.stocks()
    assert [x for x in e.did if x in engine.AGENTS] == list(engine.AGENTS) and e.s["last"]["stocks"]
    e.did.clear()
    monkeypatch.setattr(e, "github", lambda path, body=None: {"total_count": 1})
    e.stocks()
    assert not [x for x in e.did if x in engine.AGENTS]                    # GitHub is on it

    def broken(*a, **k):
        e.did.append(a[-1])
        if a[-1] == "judge":
            raise RuntimeError("no")
    monkeypatch.setattr(e, "github", lambda path, body=None: {"total_count": 0})
    monkeypatch.setattr(e, "python", broken)
    with pytest.raises(RuntimeError):
        e.stocks()
    assert "stopped" in e.did and "trader" not in e.did


def test_missed_github_jobs_are_started_once(e, monkeypatch):
    old = {("record", 20, "2026-12-24")}
    n = engine.due_nudge(NOW, old)
    assert engine.due_nudge(NOW, set())[0] == "record" and n[:2] == ("bets", 21) and engine.due_nudge(NOW, old | {("bets", 21, "2026-12-24")}) is None
    asked, runs = [], []
    monkeypatch.setattr(e, "github", lambda path, body=None: asked.append(body) or {"workflow_runs": runs})
    e.nudge(*n)
    assert asked == [None, {"ref": "main"}] and ("bets", 21, "2026-12-24") in e.nudged
    asked.clear()
    runs.append({"status": "completed", "created_at": "2026-12-24T21:50:00Z"})
    e.nudge(*n)
    assert asked == [None]
    runs[:] = [{"status": "in_progress", "created_at": "2026-12-24T17:00:00Z"}]
    e.nudge(*n)
    assert asked == [None, None]


def test_prices_are_added_to_one_file_a_day_and_one_dead_link_stops_nothing(tmp_path):
    def get(url):
        if "KXTSAW" in url:
            raise OSError
        return {"markets": [{"ticker": "A", "yes_bid_dollars": "0.40", "secret": 1}]} if "kalshi" in url else {"x": 1}
    for _ in range(2):
        collect.main(tmp_path, get, lambda s: None)
    rows = [json.loads(x) for f in tmp_path.glob("*.gz") for x in gzip.open(f, "rt")]
    assert len(rows) == 2 * (len(collect.SERIES) - 1 + len(collect.OTHERS)) and rows[0]["prices"][0][:2] == ["A", "0.40"] and "secret" not in str(rows)


def test_saving_one_file_leaves_the_rest_of_the_branch_alone(tmp_path):
    git = lambda *a, at: subprocess.run(["git", "-c", "user.name=a", "-c", "user.email=a@b", *a], cwd=at, check=True, capture_output=True, text=True).stdout
    git("init", "-q", "--bare", "far", at=tmp_path)
    git("clone", "-q", "far", "near", at=tmp_path)
    near = tmp_path / "near"
    (near / "site").mkdir()
    (near / "site/data.json").write_text("1")
    git("add", ".", at=near)
    git("commit", "-qm", "x", at=near)
    git("push", "-q", "origin", "HEAD:refs/heads/data", at=near)
    (near / "site/data.json").write_text("changed here")
    (near / "site/pc.json").write_text("2")
    put = Path(engine.ROOT / "pc/put.sh").read_text()
    (near / "put.sh").write_text(put, newline="\n")
    for _ in range(2):
        subprocess.run([engine.Engine.find_sh(None), "put.sh", "Computer", "site/pc.json"], cwd=near, check=True, capture_output=True)
    far = tmp_path / "far"
    assert git("show", "data:site/data.json", at=far) == "1" and git("show", "data:site/pc.json", at=far) == "2"
    assert git("rev-list", "--count", "data", at=far).strip() == "2"                                                    # the second time nothing had changed


def test_the_key_check_says_what_is_wrong_and_never_the_key(monkeypatch):
    import urllib.error
    from pc import check
    for n, v in (("ALPACA_KEY_ID", "PKsecret1"), ("ALPACA_SECRET_KEY", "secret2"), ("TIINGO_KEY", "secret3")):
        monkeypatch.setenv(n, v)

    def no(code):
        def get(url, headers, form=None, tries=8):
            raise urllib.error.HTTPError(url, code, "x", {}, None)
        return get
    yes = lambda url, headers, form=None, tries=8: {}
    assert check.try_tiingo(yes) == "works" and check.try_alpaca(yes) == "works"
    said = [check.try_tiingo(no(401)), check.try_tiingo(no(429)), check.try_alpaca(no(401))]
    assert "again" in said[0] and "hour" in said[1] and "not accepted" in said[2] and "secret1" not in str(said) and "secret2" not in str(said)
    monkeypatch.setenv("ALPACA_KEY_ID", "abc")
    monkeypatch.setenv("ALPACA_SECRET_KEY", "PKabc")
    assert "swapped" in check.try_alpaca(yes)


def test_a_short_rest_is_not_worth_telling_github(e, monkeypatch):
    e.told, rest = True, [True]
    monkeypatch.setattr(engine, "full_screen", lambda: rest[0])
    e.step()
    assert e.did == [] and "full screen" in e.doing
    e.since -= engine.SHORT + 1
    e.step()
    assert e.did == ["beat False"]
    e.keep(on=False)
    e.told, e.since = True, None
    e.step()
    assert e.did == ["beat False"] * 2                       # a pause by hand is told at once


def test_new_code_alone_never_starts_the_agents_and_a_silent_failure_at_home_is_noticed(tmp_path, monkeypatch):
    monkeypatch.setattr(due, "ROOT", tmp_path)
    (tmp_path / "site").mkdir()
    done, late = NOW, NOW + timedelta(hours=9)                                                    # 22:30, after the run of 22:17. Then 7:30
    assert not due.go("push", done, NOW, False, False) and not due.go("schedule", done, NOW, False, False) and due.go("workflow_dispatch", done, NOW, False, False)
    assert due.go("push", done, late, False, False)
    say = lambda t, **k: (tmp_path / "site/pc.json").write_text(json.dumps({"on": True, "ready": True, "at": t.strftime("%Y-%m-%dT%H:%M:%SZ")} | k))
    say(late)
    assert not due.go("schedule", done, late, False, False) and due.go(None, done, late, False, True)      # GitHub leaves it to the computer, the computer does it
    later = NOW + timedelta(hours=10, minutes=30)                                                  # 9:00 and the run of 7:17 still isn't done
    say(later)
    assert due.go("schedule", done, later, False, False)
    say(later, running=True)
    assert not due.go("schedule", done, later, False, False)


def test_a_run_that_was_overtaken_is_dropped(tmp_path):
    def git(*a, at):
        return subprocess.run(["git", "-c", "user.name=a", "-c", "user.email=a@b", *a], cwd=at, check=True, capture_output=True, text=True).stdout
    sh = lambda *a, at: subprocess.run([engine.Engine.find_sh(None), *a], cwd=at, capture_output=True, text=True)
    git("init", "-q", "--bare", "far", at=tmp_path)
    git("clone", "-q", "far", "one", at=tmp_path)
    one, two = tmp_path / "one", tmp_path / "two"
    for d in ("data", "site"):
        (one / d).mkdir()
    for f in ("load.sh", "save.sh"):
        (one / f).write_text((engine.ROOT / f).read_text(encoding="utf-8"), encoding="utf-8", newline="\n")
    for f in ("data/proof.json", "data/state.json", "site/vercel.json", "site/comps.json", "site/live.json", "site/pc.json"):
        (one / f).write_text("0")
    git("add", ".", at=one)
    git("commit", "-qm", "x", at=one)
    git("push", "-q", "origin", "HEAD:refs/heads/data", "HEAD:refs/heads/main", at=one)
    git("clone", "-q", "-b", "main", "far", "two", at=tmp_path)
    for d in (one, two):
        assert sh("load.sh", at=d).returncode == 0
    (one / "data/state.json").write_text("1")
    assert sh("save.sh", "Scout", at=one).returncode == 0
    (one / "data/state.json").write_text("2")
    (one / "site/live.json").write_text("old")                                                     # live prices belong to whoever fetched them last
    assert sh("save.sh", "Tester", at=one).returncode == 0
    (two / "data/state.json").write_text("9")
    r = sh("save.sh", "Scout", at=two)
    assert r.returncode == 3 and "dropped" in r.stdout
    assert git("show", "data:data/state.json", at=tmp_path / "far") == "2" and git("show", "data:site/live.json", at=tmp_path / "far") == "0"
