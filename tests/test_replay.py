"""Lives started on many past days."""
import numpy as np
import pandas as pd
import pytest

from lab import climb as C, replay as R, stakes as S


def test_a_life_that_has_lost_30_percent_stays_there():
    e, over = R.live([[.1, .1], [-.31, .9], [-.2, -.2]])
    assert e == pytest.approx([12100, 6900, 6400]) and list(over) == [False, True, True]


def test_windows_and_weeks():
    r = np.arange(300) / 1e6
    w = R.windows(r)
    assert w.shape == (10, 252) and w[1, 0] == r[5]
    x = R.weeks(r, np.random.default_rng(0), 50)
    assert x.shape == (50, 252) and np.allclose(np.diff(x[:, :5], axis=1), 1e-6)


def test_the_average_says_how_far_off_it_may_be():
    s = R.say([9000, 11000] * 50, 4, 10000)
    assert s["average"] == 10000 and s["give"] == 1000 and s["ahead"] == .5 and s["over"] is None


def bars(day, prices):
    return pd.DataFrame({"open": prices, "close": prices}, pd.date_range(f"{day} 09:30", periods=len(prices), freq="min", tz="America/New_York"))


def test_a_news_life_follows_the_rules():
    dates, t = ["2026-05-04", "2026-05-05", "2026-05-06"], pd.Timestamp("2026-05-04 10:00", tz="America/New_York")
    minute = {("2026-05-04", "A"): bars("2026-05-04", [10.] * 60 + [11.] * 330), ("2026-05-05", "A"): bars("2026-05-05", [12.] * 390), ("2026-05-04", "B"): bars("2026-05-04", [10.] * 390), ("2026-05-05", "B"): bars("2026-05-05", [5.] * 390)}
    c, n = R.follow([("A", t, .95), ("B", t, -.95)], minute, dates)
    assert n == {"2026-05-04": 1} and c["2026-05-04"] == pytest.approx(9500 + 500 * .999 * 1.1) and c["2026-05-05"] == c["2026-05-06"] == pytest.approx(9500 + 500 * .999 * 1.2 * .999)
    q, _ = R.follow([("A", t, .95)], minute, dates, True, True)
    assert q["2026-05-05"] == pytest.approx(9500 + 500 * .999 * 1.1 * .999)      # half an hour later, at 10:30, it stood at 11
    b, _ = R.follow([("A", t, .95), ("B", t, -.95)], minute, dates, False)
    assert b["2026-05-05"] == pytest.approx(9500 + 500 * .999 * .5 * .999)
    night = [(s, pd.Timestamp("2026-05-04 09:31", tz="America/New_York"), .95) for s in [f"N{i}" for i in range(30)]]
    _, n = R.follow(night, {(d, s): bars(d, [10.] * 390) for d in dates for s, _, _ in night}, dates)
    assert n["2026-05-04"] <= 10                                             # overnight news may only use half


def test_bets_run_with_the_live_code_and_know_nothing_early():
    days = [str(x.date()) for x in pd.date_range("2024-01-01", periods=5)]
    asked = {days[0]: [("rain", "a", {"T": .8})]}
    tables = {"T": {"yes": [(.4, 10)], "no": []}}
    lives, five = R.three_months(days[0], days, asked, tables, {"T": ("yes", days[2])})
    assert lives["weather"][0] == pytest.approx(10000 + 10 - 4 - .17) and lives["forecaster"][0] == 10000 and lives["full"][2] == 1
    assert five["all-value"][0] == pytest.approx(5 + 10 - 4 - .17) and five["all-long"][0] == 5 and set(five) == set(C.WAYS) and set(lives) == set(S.NAMES)


def test_a_side_nobody_bought_still_has_a_price():
    d = R.both(pd.DataFrame({"yes": [.40, -1, .30], "no": [.64, .55, -1], "n": [5, 5, 5]}))
    assert list(d.yes) == [.40, .49, .30] and list(d.no) == [.64, .55, .74]
