"""Past bids and offers: the right hour, nothing from later, and an empty book is no price."""
import io
import json
import re
import urllib.error

import numpy as np
import pandas as pd
import pytest

from lab import offers as O

T = int(pd.Timestamp("2026-03-02 12:00", tz="UTC").timestamp())


def candle(hour, bid, ask, low=None, high=None, live=False):
    n = (lambda x: x + "_dollars") if live else (lambda x: x)
    side = lambda last, lo, hi: {n("close"): f"{last:.4f}", n("low"): f"{lo:.4f}", n("high"): f"{hi:.4f}", n("open"): f"{last:.4f}"}
    return {"end_period_ts": T + hour * 3600, "yes_bid": side(bid, bid if low is None else low, bid), "yes_ask": side(ask, ask, ask if high is None else high)}


@pytest.fixture
def kalshi(monkeypatch):
    old, new = {}, {}

    def get(url):
        ticker = re.search(r"markets/([^/]+)/candlesticks", url)[1]
        a, b = (int(re.search(k + r"=(\d+)", url)[1]) for k in ("start_ts", "end_ts"))
        assert (b - a) / 3600 <= 5000
        book = old if "/historical/" in url else new
        if ticker not in book:
            raise urllib.error.HTTPError(url, 404, "not found", None, io.BytesIO())
        return json.dumps({"candlesticks": [c for c in book[ticker] if a <= c["end_period_ts"] <= b]})
    monkeypatch.setattr(O.heat, "get", get)
    monkeypatch.setattr(O, "PAUSE", 0)
    return old, new


def ask(*rows):
    return O.at(pd.DataFrame([{"ticker": t, "at": pd.Timestamp(T, unit="s", tz="UTC") + pd.Timedelta(minutes=m)} for t, m in rows]))


def test_the_right_hour_from_both_places(kalshi):
    old, new = kalshi
    old["A-1"] = [candle(-5, .40, .44), candle(0, .41, .45), candle(1, .50, .55, low=.38, high=.56)]
    new["B-1"] = [candle(-5, .20, .23, live=True)]
    d = ask(("A-1", 25), ("B-1", 0), ("A-1", -60)).set_index(["ticker", "at"]).reset_index()
    assert d.yes_bid.tolist() == [.41, .20, .40] and d.yes_ask.tolist() == [.45, .23, .44]                # 12:25 is looked at as 12:00; quiet hours keep their offers
    assert d.gap.tolist() == pytest.approx([.04, .03, .04])
    assert d.yes_pay.tolist() == pytest.approx([.56, .23, .45]) and d.no_pay.tolist() == pytest.approx([.62, .80, .60])
    assert d.quoted[1] == pd.Timestamp("2026-03-02 07:00", tz="UTC")


def test_the_future_changes_nothing(kalshi):
    old, _ = kalshi
    old["A-1"] = [candle(-1, .40, .44), candle(1, .41, .45), candle(2, .10, .90)]
    a = ask(("A-1", 0))
    old["A-1"] = old["A-1"][:2] + [candle(2, .97, .99), candle(3, .01, .02)]
    pd.testing.assert_frame_equal(a, ask(("A-1", 0)))
    old["A-1"] = [candle(-1, .40, .44), candle(1, .80, .95)]
    b = ask(("A-1", 0))
    assert b.yes_bid[0] == .40 and b.yes_ask[0] == .44 and b.gap[0] == pytest.approx(.04) and b.yes_pay[0] == .95       # only what a bet costs knows the next hour


def test_an_empty_book_is_no_price(kalshi):
    old, _ = kalshi
    old["E-1"] = [candle(-1, 0, 1)]
    old["E-2"] = [candle(-1, .30, .34), candle(1, .30, .34, low=0)]                                             # the bids were gone for a moment
    old["E-3"] = [candle(5, .30, .34)]                                                                              # opened later
    old["E-4"] = [candle(-24 * 31, .30, .34)]                                                                       # too long ago
    d = ask(("E-1", 0), ("E-2", 0), ("E-3", 0), ("E-4", 0))
    assert d.gap.isna().tolist() == [True, False, True, True] and np.isnan(d.no_pay[1]) and d.yes_pay[1] == .34
    assert d.quoted.isna().tolist() == [False, False, True, True]


def test_long_spans_and_unknown_questions(kalshi):
    old, _ = kalshi
    old["L-1"] = [candle(-24 * 700, .10, .12), candle(0, .20, .22)]
    assert ask(("L-1", 0), ("L-1", -60 * 24 * 699)).yes_bid.tolist() == [.20, .10]
    with pytest.raises(LookupError):
        ask(("NO-1", 0))
    with pytest.raises(ValueError):
        O.at(pd.DataFrame({"ticker": ["L-1"], "at": [pd.Timestamp.now(tz="UTC")]}))
    assert len(O.at(pd.DataFrame({"ticker": [], "at": []}))) == 0
