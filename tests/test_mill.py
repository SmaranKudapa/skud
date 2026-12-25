"""The formula mill, on made-up prices."""
import json

import numpy as np
import pandas as pd
import pytest

from lab import line, mill as M


def table(seed=1, n=300, stocks=30):
    g, d = np.random.default_rng(seed), pd.bdate_range("2019-01-01", periods=n)
    c = 50 * np.exp(np.cumsum(g.normal(0, .02, (n, stocks)), 0))
    f = lambda x: pd.DataFrame(x, d, [f"S{i}" for i in range(stocks)])
    return {"open": f(c * g.uniform(.995, 1.005, c.shape)), "high": f(c * g.uniform(1.006, 1.02, c.shape)), "low": f(c * g.uniform(.98, .994, c.shape)), "close": f(c), "volume": f(g.uniform(1e5, 1e6, (n, stocks))), "vwap": f(c * g.uniform(.996, 1.004, c.shape))}


def test_only_arithmetic_and_blocks_and_no_look_ahead():
    for bad in ("__import__('os')", "c.shape", "lag(c, 0)", "lag(c, -5)", "mean(c, 300)", "x + 1", "c[0]", "lag(c, d=3)", "(lambda: 1)()", "'a'", "lag(c, 2.5)", "c ** 9", "c(1)"):
        with pytest.raises((ValueError, SyntaxError)):
            M.check(bad)
    fs = M.lines(M.LIST.read_text(encoding="utf-8"))
    assert len(fs) >= 57 and max(sum(f["way"] == w for f in fs) for w in {f["way"] for f in fs}) <= len(fs) / 3


def test_every_formula_runs_and_none_can_see_tomorrow():
    t = table(); late = {k: d.copy() for k, d in t.items()}
    for d in late.values():
        d.iloc[280:] *= np.random.default_rng(5).uniform(.5, 2, (20, 30))
    with np.errstate(all="ignore"):
        for f in M.lines(M.LIST.read_text(encoding="utf-8")):
            a, b = M.score(f["formula"], t), M.score(f["formula"], late)
            assert np.isfinite(a[260:]).mean() > .5, f["name"]
            assert np.allclose(a[:280], b[:280], equal_nan=True), f["name"]


def test_the_three_steps():
    g = np.random.default_rng(2)
    def book(first, last, edge, seed):
        d = pd.bdate_range(first, min(last, pd.Timestamp("2026-12-01")) - pd.Timedelta(days=1)); x = np.random.default_rng([seed, d[0].year]).normal(edge, .003, len(d))
        return pd.DataFrame({"own": x + .0003, "lead": x, "fee": .0001, "in": 1.}, d)
    real = {"good": (.0012, 1), "copy": (.00115, 1), "luck": (0, 3)}
    looked = []
    def books(fs, a, b):
        looked.append((str(a.date()), [f["name"] for f in fs]))
        return ["it broke" if f["name"] == "bad" else book(a, b, .0006 if f["name"] == "early" and a.year < 2021 else 0 if f["name"] == "early" else real[f["name"]][0], real.get(f["name"], (0, 9))[1]) for f in fs]
    new = [{"name": n, "way": "x", "hold": 5, "formula": "c", "why": "y"} for n in ("copy", "luck", "good", "early", "bad")]
    spy = pd.Series(0.0002 + g.normal(0, .01, 3000), pd.bdate_range("2017-01-01", periods=3000))
    kept = M.grind(new, [], books, spy, {})
    by = {k["name"]: k for k in kept}
    assert by["copy"]["twin"] == "good" and "sorted" not in by["luck"] and by["bad"]["broke"] and by["good"]["exam"]["ok"] and "hidden" in by["good"]
    assert by["early"]["sorted"] and not by["early"]["exam"]["ok"] and "hidden" not in by["early"]
    assert looked[1:] == [("2021-01-01", ["good", "early"]), ("2023-01-01", ["good"])]              # later years are only opened for those that earned it
    s = M.summary(kept); json.dumps(s)
    assert s["tried"] == 4 and s["sorted"] == 2 and s["passed"] == 1 and s["after"] < s["before"]


def test_what_is_waiting(tmp_path):
    for d in ("lab", "data"):
        (tmp_path / d).mkdir()
    (tmp_path / "lab/queue.txt").write_text("# x\na\nb\n"); (tmp_path / "lab/queue-stocks.txt").write_text("s\n"); (tmp_path / "lab/mill.txt").write_text("# n\nf | x | 5 | c | y\n"); (tmp_path / "data/lab-a.json").write_text("{}")
    assert line.waiting(tmp_path) == ([{"id": "s", "lab": "stocks"}, {"id": "b", "lab": "bets"}], True)
    (tmp_path / "data/mill.json").write_text('[{"name": "f"}]'); assert line.waiting(tmp_path)[1] is False
