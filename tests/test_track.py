"""The track record: nothing can be changed afterwards, nothing is late, and the score is right."""
import json
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import pytest

from lab import club, heat, live, track as T


def line(k, p=.5, u=.5):
    return {"id": f"rain X {k}", "subject": "rain", "chance": p, "usual": u, "ask": f"q{k}", "at": "2027-01-01T22:30:00Z"}


def test_the_chain_shows_every_change():
    b = T.add([], [line(k) for k in range(6)])
    assert T.broken(b) is None and T.broken(json.loads(json.dumps(b))) is None and len(T.add(list(b), [line(3, .9)])) == 6      # said is said
    changed = json.loads(json.dumps(b)); changed[2]["chance"] = .9
    assert T.broken(changed) == 2 and T.broken(b[:2] + b[3:]) == 2 and T.broken([*b[:3], {**line(9), "before": b[2]["print"], "print": "x"}, *b[3:]]) == 3
    assert T.broken([{**b[0], "at": "2026-01-01T00:00:00Z"}, *b[1:]]) == 0


def test_score():
    g = np.random.default_rng(0)
    p = g.uniform(0, 1, 20000)
    s = T.score(np.c_[p, np.full(20000, .5), g.random(20000) < p])
    assert all(abs(a - b) < .04 for a, b, _ in s["bins"]) and len(s["bins"]) == 10 and abs(s["miss"] - 1 / 6) < .01 and abs(s["better"] - 1 / 3) < .03
    assert T.score([])["done"] == 0


def test_moves_are_about_as_likely_as_it_says():
    g, said, did = np.random.default_rng(1), [], []
    v = np.zeros(4000)                                                                       # calm and wild stretches of some weeks, as in real prices
    for k in range(1, 4000):
        v[k] = .97 * v[k - 1] + g.normal(0, .15)
    vol = .008 * np.exp(v)
    c = pd.Series(100 * np.cumprod(1 + g.normal(0, 1, 4000) * vol), pd.bdate_range("2010-01-01", periods=4000))
    for k in range(700, 3990, 9):
        said.append(T.move(c.iloc[:k], .01)); did.append(abs(c.iloc[k] / c.iloc[k - 1] - 1) > .01)
    said = np.array(said)
    assert abs(said[:, 0].mean() - np.mean(did)) < .06 and ((said[:, 0] - did) ** 2).mean() < ((said[:, 1] - did) ** 2).mean()


@pytest.fixture
def weather(monkeypatch):
    days = pd.date_range("2025-01-01", "2027-02-10")
    g = np.random.default_rng(2)
    wet = pd.Series(g.integers(0, 100, len(days)).astype(float), days)
    high = pd.Series(50 + g.normal(0, 5, len(days)), days)
    monkeypatch.setattr(club, "wet_history", lambda s, today: wet[: today + T.DAY])
    monkeypatch.setattr(club, "rained", lambda s, today: (wet[: today - T.DAY] > 50).astype(float))
    monkeypatch.setattr(live, "forecast", lambda s, today: high[: today + T.DAY])
    monkeypatch.setattr(T, "highs", lambda s, today: (high[: today - T.DAY] + 1).round())
    c = pd.Series(100 * np.cumprod(1 + g.normal(0, .01, 700)), pd.bdate_range(end="2027-02-05", periods=700))
    return lambda s: c


def test_only_in_time_and_scored_once_known(weather, monkeypatch):
    class Clock(datetime):
        at = datetime(2027, 2, 1, 22, 30, tzinfo=timezone.utc)

        @classmethod
        def now(cls, tz=None):
            return cls.at
    monkeypatch.setattr(T, "datetime", Clock)
    upto = lambda day: lambda s: weather(s)[:day]
    assert T.predict([], datetime(2027, 2, 1, 21, 59, tzinfo=timezone.utc), upto("2027-02-01")) == []                    # too early
    new = T.predict([], Clock.at, upto("2027-02-01"))
    assert {s: sum(x["subject"] == s for x in new) for s in ("rain", "heat", "markets")} == {"rain": 20, "heat": 8, "markets": 12}
    assert not [x for x in T.predict([], Clock.at, upto("2027-01-29")) if x["subject"] == "markets"]                     # today's close isn't in yet
    book = T.add([], new)
    assert T.predict(book, Clock.at, upto("2027-02-01")) == []
    Clock.at = datetime(2027, 2, 2, 0, 1, tzinfo=timezone.utc)
    assert T.predict([], datetime(2027, 2, 1, 23, 59, tzinfo=timezone.utc), upto("2027-02-01")) == []                    # midnight has passed while it worked
    assert T.answer(book, {}, pd.Timestamp("2027-02-01"), upto("2027-02-01")) == {}
    known = T.answer(book, {}, pd.Timestamp("2027-02-04"), upto("2027-02-03"))
    assert len(known) == 40 and set(known.values()) <= {0, 1}
    s = T.summary(book, known, {"said": 35, "done": 6, "ours": None, "bins": [[.3, .2, 6]]})
    json.dumps(s)
    assert s["all"]["done"] == 40 and s["whole"] and len(s["subjects"]) == 4 and s["subjects"][0]["better"] > .5 and "track.svg" in T.page(s) and T.chart(s).startswith("<svg")


def test_the_forecasters_totals():
    said = [{"ours": .3, "price": .4, "yes": k % 2} for k in range(8)]
    assert club.closer({"said": said[:4]}).get("bins") is None and club.closer({"said": said})["bins"] == [[.3, .5, 8]]


def test_a_slow_source_costs_only_its_own(weather, monkeypatch):
    def slow(s, today):
        raise TimeoutError
    monkeypatch.setattr(club, "wet_history", slow)
    t = datetime.now(timezone.utc).replace(hour=22, minute=30)
    monkeypatch.setattr(T, "moves", lambda today, prices: [("markets A", lambda: {"chance": .5, "usual": .5, "ask": "q"})]); monkeypatch.setattr(T, "heats", lambda today: [("heat A", lambda: {"chance": .5, "usual": .5, "ask": "q"})])
    assert {x["subject"] for x in T.predict([], t, None)} >= {"heat"} and not [x for x in T.predict([], t, None) if x["subject"] == "rain"]
    assert T.predict([], t, None, minutes=-1) == []                                                 # no time left: nothing is begun, nothing breaks
