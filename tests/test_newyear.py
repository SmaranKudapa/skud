"""What must not break when the year changes, and what must not get lost when several jobs save at once."""
import hashlib
import json
import os
import subprocess
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from skud import agents as A, big, engine as E, lives as L, market
from skud.store import Store

ROOT = Path(__file__).parents[1]


def test_the_lot_for_december_is_not_drawn_again_at_new_year():
    picks = [{"idea": "december", "symbol": f"S{i}", "decided": "2026-12-24"} for i in range(400)]
    old, new = (L.near(picks, {}, d, 10) for d in ("2026-12-31", "2027-01-04"))
    assert len(old) == 21 and old == new


def test_the_first_days_of_a_year_ask_for_nothing_from_the_future(tmp_path, monkeypatch):
    asked, today = [], pd.Timestamp("2027-01-01")
    days = [str(d.date()) for d in pd.bdate_range("2025-07-01", "2026-12-31")]

    def pull(host, headers, symbols, start, end, asof, **k):
        asked.append((start, end, asof))
        return {s: [{"t": d, "o": 10, "h": 10, "l": 10, "c": 10, "v": 100, "vw": 10} for d in days if start <= d <= end] for s in symbols[:950]}
    monkeypatch.setattr(big, "pull", pull); monkeypatch.setattr(big, "keys", lambda: ("a", "b")); monkeypatch.setattr(big, "sign_in", lambda *k: ("h", {})); monkeypatch.setattr(big, "CACHE", tmp_path); monkeypatch.setattr(big, "FIRST", 2026)
    for now in ("2027-01-01T07:00:00Z", None):
        got, spy = big.years(today, now)
        assert set(got) == {2026, 2027} and got[2027]["close"].index[-1] == pd.Timestamp("2026-12-31") == spy.index[-1]
    assert all(asof <= "2027-01-01" for _, _, asof in asked), sorted({a for *_, a in asked})


def test_a_finished_year_ends_in_january_whenever_it_is_fetched(tmp_path, monkeypatch):
    ends = []

    def pull(host, headers, symbols, start, end, asof, **k):
        ends.append(end)
        return {s: [{"t": "2026-01-02", "o": 10, "h": 10, "l": 10, "c": 10, "v": 100, "vw": 10}] for s in symbols[:950]}
    monkeypatch.setattr(big, "pull", pull); monkeypatch.setattr(big, "CACHE", tmp_path)
    (tmp_path / "names-2026.json").write_text(json.dumps(["AAA"]))
    big.year(2026, "h", {}, pd.Timestamp("2027-02-06"), "2027-02-06T18:00:00Z")
    assert ends == ["2027-01-31"] and (tmp_path / "2026.npz").exists() and [f.name for f in tmp_path.glob("*.npz")] == ["2026.npz"]


def test_the_new_list_is_kept():
    line = next(x for x in (ROOT / ".github/workflows/run.yml").read_text().splitlines() if "list-${{ hashFiles(" in x)
    assert "names-*.json" in line


def test_leaving_the_list_at_new_year_is_a_sale_like_any_other(tmp_path, monkeypatch):
    """The paper record pays for selling a company that isn't on the new year's list."""
    days = pd.bdate_range("2026-12-21", "2027-01-08")
    flat = lambda names: pd.DataFrame(10., days, names)
    b = big.Big({2026: flat(["OLD", "X"]), 2027: flat(["NEW", "X"])}, pd.Series(0., days), "2023-01-01")
    m = market.Market(pd.DataFrame({"SPY": 100.}, days), "alpaca-test", "2023-01-01"); m.big = b
    st, spec = Store(tmp_path / "d", tmp_path / "p.json"), {"pool": "companies", "signal": {"kind": "momentum", "n": 20}, "filter": {"kind": "none", "n": 0}}
    row = {"id": "a", "spec": spec, "island": "companies", "name": "a", "checks": [], "stats": {"yearly": .1}, "needs": 10}
    monkeypatch.setattr(A, "history", lambda st, m: [row]); monkeypatch.setattr(A, "fit", lambda r: True)

    def recent(s, q, n):
        W = np.zeros((len(days), 2))
        for t, d in enumerate(days):
            W[t, q.names(t).index("OLD" if d.year == 2026 else "NEW")] = 1
        return W[-n:]
    monkeypatch.setattr(A, "recent", recent); monkeypatch.setattr(A.real, "cost", lambda: .001)
    st.state["slots"]["a"] = {"start": "2026-12-28", "state": "live", "since": "2026-12-28", "returns": 0}
    A.trader(st, m)
    got = {r["day"]: (r["b"], r["s"], r["r"]) for r in st.read("paper")}
    assert got["2026-12-30"] == (1, 0, pytest.approx(-.001))
    assert got["2027-01-05"] == (1, 1, pytest.approx(-.002)) and sum(b + s for b, s, _ in got.values()) == 3       # OLD is sold, NEW is bought, and nothing else happens


# ---------- saving

@pytest.fixture
def repo(tmp_path):
    """A pretend GitHub with a data branch, and two checkouts of it."""
    if os.name == "nt":
        pytest.skip("needs sh")
    sh = lambda where, *a: subprocess.run(a, cwd=where, check=True, capture_output=True, text=True).stdout
    sh(tmp_path, "git", "init", "-q", "--bare", "-b", "main", "hub")
    sh(tmp_path, "git", "clone", "-q", "hub", "seed")
    s = tmp_path / "seed"
    sh(s, "git", "config", "user.name", "x"); sh(s, "git", "config", "user.email", "x@x")
    (s / "data").mkdir(); (s / "site").mkdir(); (s / "pc").mkdir()
    for f in ("save.sh", "load.sh", "pc/put.sh"):
        (s / f).write_text((ROOT / f).read_text()); (s / f).chmod(0o755)
    for f in ("data/proof.json", "site/vercel.json", "site/comps.json"):
        (s / f).write_text("{}")
    sh(s, "git", "add", "-A"); sh(s, "git", "commit", "-qm", "code"); sh(s, "git", "push", "-q", "origin", "HEAD:main")
    old = ["data/state.json", "data/attempts.jsonl", "data/words.bin", "data/ruler.json", "data/lives.json", "site/data.json", "site/metac.json", "site/signal.json", "site/replay-stocks.json"]
    for f in old:
        (s / f).write_text("old")
    sh(s, "git", "add", "-A"); sh(s, "git", "commit", "-qm", "data"); sh(s, "git", "push", "-q", "origin", "HEAD:data")
    for w in ("run", "other"):
        sh(tmp_path, "git", "clone", "-q", "-b", "main", "hub", w); sh(tmp_path / w, "./load.sh")
    return tmp_path, sh, lambda f: sh(tmp_path / "hub", "git", "show", f"data:{f}")


def test_a_run_never_puts_back_old_results_of_other_jobs(repo):
    at, sh, on_hub = repo
    others = ["data/words.bin", "data/ruler.json", "data/lives.json", "data/something-new.json", "site/metac.json", "site/signal.json", "site/replay-stocks.json"]
    for f in others:
        (at / "other" / f).write_text("new")
    sh(at / "other", "pc/put.sh", "Others", *others)                          # while the run is going on
    mine = ["data/state.json", "data/attempts.jsonl", "data/attempts.2.jsonl", "data/health.json", "data/bills.json", "site/data.json", "site/crowd.json"]
    for f in mine:
        (at / "run" / f).write_text("run")
    sh(at / "run", "./save.sh", "Tester")
    assert {f: on_hub(f) for f in others} == dict.fromkeys(others, "new") and {f: on_hub(f) for f in mine} == dict.fromkeys(mine, "run") and on_hub("data/proof.json") == "{}"
    (at / "run" / "data/state.json").write_text("run 2")
    sh(at / "run", "./save.sh", "Judge"); assert on_hub("data/state.json") == "run 2"


def test_everything_the_store_writes_counts_as_the_runs_own():
    import re
    ours = re.search(r"ours='([^']+)'", (ROOT / "save.sh").read_text())[1]
    names = {n for f in (ROOT / "skud").glob("*.py") if f.name != "lives.py" for n in re.findall(r'(?:\.add|\.read|files)\("(\w+)"', f.read_text())}
    assert {"attempts", "sealed", "paper", "teams", "lessons"} <= names
    assert all(re.search(ours, f"data/{n}.jsonl") for n in names) and all(re.search(ours, f) for f in ("data/state.json", "data/health.json", "data/bills.json", "site/data.json", "site/crowd.json"))
    assert not any(re.search(ours, f) for f in ("data/words.bin", "data/lives.json", "site/live.json", "site/metac.json", "data/lab-heat.json", "data/stakes.bin"))


def test_the_log_of_answers_is_never_started_over_by_mistake():
    text = (ROOT / ".github/workflows/metac.yml").read_text()
    assert "raw.githubusercontent" not in text and "FETCH_HEAD:site/metac.json" in text



def test_jobs_that_test_the_lab_have_what_the_lab_needs():
    """The lab needs three packages that aren't in requirements.txt. On 31 December 2026 the tests failed after every push because one job left them out."""
    import re
    for f in (ROOT / ".github/workflows").glob("*.yml"):
        text = f.read_text(encoding="utf-8")
        for line in text.splitlines():
            tests = re.findall(r"tests/test_\w+\.py", line) if "pytest" in line else []
            if any(re.search(r"^\s*from lab(\.\w+)? import.*\b(club|stakes|bets|heat|live)\b", (ROOT / t).read_text(encoding="utf-8"), re.M) for t in tests):
                have = line if "pip install" in line else text
                assert all(p in have for p in ("pyarrow", "duckdb", "cryptography")), (f.name, tests)


# ---------- bets

def test_fair_bets_that_win_early_and_lose_late_are_no_proof():
    """'Will it happen within 30 days?' at a fair price. Those that happen are settled at once, the others only at the end."""
    import random
    from datetime import date, timedelta
    from lab.proof import SURE, proof
    fooled = 0
    for seed in range(200):
        g, seen = random.Random(seed), 0
        bets = [(date(2027, 1, 1) + timedelta(days=d), g.random() < .3, g.randint(1, 30)) for d in range(60) for _ in range(3)]
        for today in range(5, 95, 5):
            t = date(2027, 1, 1) + timedelta(days=today)
            seen = max(seen, proof((str(d), str(d + timedelta(days=n if yes else 30)), .3, None if t < d + timedelta(days=n if yes else 30) else int(yes)) for d, yes, n in bets if d <= t))
        fooled += seen >= SURE
    assert fooled <= 4, fooled
    assert proof([("2027-01-01", "2027-01-01", .5, 1), ("2027-01-02", "9999", .5, None)]) < 1 < proof([("2027-01-01", "2027-01-01", .5, 1)]) == 1.25 and proof([]) == 1      # what is staked on an open bet is gone until its answer is known


def test_a_question_is_never_bet_on_twice_when_the_other_ledger_is_older():
    from lab import stakes as S
    b, look = {"lives": []}, lambda t: {"yes": [(.40, 1e6)], "no": [(.62, 1e6)]}
    S.begin(b, "2027-01-01")
    for _ in range(2):
        S.take(b, "rain", "NYC 2027-01-02", {"A": .8, "B": .57}, {"A": .8, "B": .57}, look, "2027-01-01")
    assert {x["how"]: len(x["bets"]) for x in b["lives"]} == {"weather": 1, "forecaster": 0, "careful": 1, "full": 2, "favourite": 0, "monkey": 1}


def test_last_years_airport_page_may_be_missing_in_january(monkeypatch):
    from datetime import datetime, timezone
    from urllib.error import HTTPError
    from lab import club
    days = pd.date_range("2024-01-01", "2027-01-06")
    n = pd.Series(2.5e6 + 3e5 * np.sin(np.arange(len(days)) * 2 * np.pi / 7) + np.random.default_rng(0).normal(0, 3e4, len(days)), days)
    page = lambda s: "".join(f"<td>{d.month}/{d.day}/{d.year}</td><td>{v:,.0f}</td>" for d, v in s.items())

    def get(url, main=n[n.index >= "2026-01-01"]):
        y = url.rsplit("/", 1)[1]
        if y == "2026":
            raise HTTPError(url, 404, "", {}, None)
        return page(main) if not y.isdigit() else page(n[n.index.year == int(y)])
    monkeypatch.setattr(club.heat, "get", get)
    monkeypatch.setattr(club, "questions", lambda s: [{"ticker": "KXTSAW-27JAN10-A2.50", "yes_sub_title": "Above 2,500,000".replace("2,500,000", "2.5 million")}])
    monkeypatch.setattr(club, "offers", lambda t: {"yes": .5, "no": .5})
    t = datetime(2027, 1, 7, 18, tzinfo=timezone.utc)
    (key, make), = club.airports_now(t)
    assert key == "2027-01-10" and make() is not None
    monkeypatch.setattr(club.heat, "get", lambda url: get(url, n[n.index >= "2027-01-01"]))
    (key, make), = club.airports_now(t)
    assert make() is None                                                                     # days are missing: no bet, and no guess from half the numbers


def test_an_answer_whose_reasons_are_refused_still_gets_into_the_log(tmp_path, monkeypatch):
    from metac import talk as K

    def call(path, body=None):
        if "comments" in path:
            raise RuntimeError("Metaculus answered 500")
        return {}
    monkeypatch.setattr(K, "call", call); monkeypatch.setattr(K, "SHOWN", tmp_path / "metac.json")
    (tmp_path / "q.json").write_text(json.dumps([{"id": 6, "post": 8, "title": "Q", "type": "binary", "closes": "2027-02-01T12:00:00Z", "place": "minibench"}]))
    (tmp_path / "a.json").write_text(json.dumps({"6": {"why": "x" * 50, "chance": .2}}))
    K.main(["send", str(tmp_path / "q.json"), str(tmp_path / "a.json")])
    assert [x["id"] for x in json.loads((tmp_path / "metac.json").read_text())["done"]] == [6]
