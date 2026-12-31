"""The referee itself: it has to catch a crooked judge and a sleeping one, and leave a straight one alone."""
import json

import numpy as np
import pytest

from lab import fundmill, referee as R
from skud import agents as A


def moved(p, x):
    """The luck check that Skud used until 31 December 2026: the same days, moved about."""
    p, x = p[:, 0], x[:, 0]
    own = p @ x
    return float((1 + sum(np.roll(p, k) @ x >= own for k in range(25, len(p) - 25, 25))) / (1 + (len(p) - 50) // 25))


def test_a_crooked_judge_is_caught(monkeypatch):
    kind = lambda g, truth, k: R.days_judge(g, truth, 7)                                     # one busy day a month
    assert R.trial("days", kind, .01, 300, "")["mark"] == "straight"
    monkeypatch.setattr(fundmill, "luck", moved)
    assert R.trial("days", kind, .01, 300, "")["mark"] == "crooked"


def test_a_sleeping_judge_is_caught_and_chance_alone_is_not():
    assert R.trial("x", lambda g, truth, k: 1.0, .01, 200, "")["mark"] == "asleep"
    fair = lambda g, truth, k: 0.0 if truth else g.random()
    assert all(R.trial(f"x{i}", fair, .01, 400, "")["mark"] == "straight" for i in range(20))
    assert R.more_than_luck(0, 100, .01) == 1 and abs(R.more_than_luck(3, 100, .02) - .3233) < 1e-3


def test_every_judge_runs_and_finds_what_is_there():
    for j in R.JUDGES:
        if j[1] in (R.search_judge, R.team_judge):
            continue
        x = R.trial(*j[:3], 20, j[4])
        assert x["mark"] == "straight", x


def test_it_calls_for_help(monkeypatch, tmp_path):
    (tmp_path / "site").mkdir()
    monkeypatch.setattr(R, "ROOT", tmp_path)
    said = lambda mark: (tmp_path / "site" / "referee.json").write_text(json.dumps({"judges": [{"name": "Odds", "mark": mark}]}))
    said("straight")
    R.alarm()
    said("crooked")
    with pytest.raises(SystemExit, match="Odds is crooked"):
        R.alarm()


def test_paper_exams_for_ever_cost_no_more_than_one():
    text = (R.ROOT / "skud" / "agents.py").read_text(encoding="utf-8")
    assert 'mine = bar / (s["exam"] * (s["exam"] + 1))' in text and sum(1 / (k * (k + 1)) for k in range(1, 100000)) < 1
    r, g, bad = {"stats": {"yearly": .1, "worst_drop": -.5}, "sd": .01}, np.random.default_rng(0), 0
    z = (g.standard_normal((2000, 250)).cumsum(1) / np.sqrt(np.arange(1, 251)))[:, A.MIN_DAYS:]
    assert (z < -2.5).any(1).mean() < .07
