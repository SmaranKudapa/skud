"""The practice accounts, against a pretend Alpaca."""
import json
import re

import pandas as pd
import pytest

from lab import headlines as H
from skud import lives as L

DAYS = ["2026-12-28", "2026-12-29", "2026-12-30", "2026-12-31", "2027-01-04", "2027-01-05", "2027-01-06"]


class Alpaca:
    def __init__(self):
        self.day, self.time, self.open, self.cash, self.own, self.log, self.price = DAYS[0], "10:05:00", True, 100000.0, {}, [], {"SPY": 600., "AAA": 100., "BBB": 50., "CCC": 20., "TLT": 90.}

    def __call__(self, method, url, body=None):
        if method == "POST":
            p, buy = self.price[body["symbol"]], body["side"] == "buy"
            q = float(body["notional"]) / p if "notional" in body else float(body["qty"])
            assert not any(o["client_order_id"] == body["client_order_id"] for o in self.log), "the same order twice"
            self.own[body["symbol"]] = self.own.get(body["symbol"], 0) + (q if buy else -q)
            self.cash -= (q if buy else -q) * p
            assert self.own[body["symbol"]] > -1e-6 and self.cash > -1e-6
            if self.own[body["symbol"]] < 1e-7:
                del self.own[body["symbol"]]
            self.log.append({"id": str(len(self.log)), "client_order_id": body["client_order_id"], "status": "filled", "filled_qty": str(q), "filled_avg_price": str(p), "filled_at": self.day + "T15:05:00Z", "submitted_at": self.day + "T15:05:00Z"})
            return self.log[-1]
        what = url.split("/v2/")[1].split("?")[0]
        if what == "clock":
            return {"is_open": self.open, "timestamp": f"{self.day}T{self.time}.123-05:00", "next_open": "x"}
        if what == "calendar":
            return [{"date": d, "close": "16:00"} for d in DAYS]
        if what == "orders":
            since = re.search(r"after=([\d-]+)", url)[1]
            return [o for o in self.log if o["submitted_at"][:10] >= since]
        if what == "positions":
            return [{"symbol": s, "qty": str(q), "current_price": str(self.price[s])} for s, q in self.own.items()]
        if what == "account":
            return {"equity": str(self.cash + sum(q * self.price[s] for s, q in self.own.items()))}
        return {s: {"latestTrade": {"p": self.price[s]}} for s in re.search(r"symbols=([^&]+)", url)[1].split("%2C") if s in self.price}


@pytest.fixture
def world():
    a = Alpaca()
    state = {"slots": {"x": {"state": "live"}, "y": {"state": "bench"}}}
    rows = lambda: [{"id": "x", "day": a.day, "w": {"AAA": .5, "SPY": .5}}, {"id": "y", "day": a.day, "w": {"CCC": 1.}}]
    book, b = L.empty(), L.Broker(a, lambda s: None)
    pick = lambda day: [{"symbol": "BBB", "kind": "Earnings", "jump": .05}, {"symbol": "CCC", "kind": "Contract or partner", "jump": .04}] if day == DAYS[0] else []

    def go(day=None, time=None, **price):
        a.day, a.time = day or a.day, time or a.time
        a.price.update(price)
        return L.run(book, b, lambda: (state, rows(), [], {}), pick)
    return a, book, go


def test_three_lives_trade_side_by_side_and_match_alpaca(world):
    a, book, go = world
    go()
    by = {x["how"]: x for x in book["lives"]}
    assert set(by) == {"mix", "full", "skud"} and not by["skud"]["news"] and len(by["full"]["news"]) == 2
    assert by["full"]["cash"] == pytest.approx(16500) and by["mix"]["cash"] == pytest.approx(33000 * .75)
    n = len(a.log); go(); assert len(a.log) == n                                               # news is bought once a day
    go(time="15:20:00")
    h = L.holds(by["skud"])
    assert h["AAA"] * 100 == pytest.approx(33000 * .35, rel=.01) and h["TLT"] * 90 == pytest.approx(33000 * .3, rel=.01)       # three trading days are left, so near misses hold bonds
    assert by["mix"]["shares"]["AAA"] * 100 == pytest.approx(16500 * .35, rel=.02) and not by["full"]["shares"]
    n = len(a.log); go(); assert len(a.log) == n
    assert all(x["cash"] > -1 for x in book["lives"])
    total = {s: sum(L.holds(x).get(s, 0) for x in book["lives"]) for s in a.own}
    assert total == pytest.approx(a.own)
    go(DAYS[1], "15:20:00"); assert by["full"]["news"]                                          # second day
    go(DAYS[2], "15:20:00", BBB=60.); assert not by["full"]["news"] and not by["mix"]["news"]   # third close
    assert [k["gain"] for k in book["picks"]] == [pytest.approx(.2), pytest.approx(0)]
    assert by["full"]["cash"] == pytest.approx(33000 + 8250 * .2)
    p = L.page(book)
    json.dumps(p); assert p["kinds"][0][0] in ("Earnings", "Contract or partner") and p["cost"] == 0 and len(p["ready"]) == 5 and not p["ready"][-1][2]


def test_a_life_that_goes_bad_ends_and_a_new_one_starts_the_next_day(world):
    a, book, go = world
    go()
    go(DAYS[1], "13:00:00", BBB=44.)                                                           # 12% down: only that one is sold
    full = book["lives"][1]
    assert [p["symbol"] for p in full["news"]] == ["CCC"] and not full["ended"]
    go(DAYS[1], "13:30:00", CCC=17.9)
    full["cash"] -= 10000; a.cash -= 10000                                                     # a very bad day
    go(DAYS[1], "14:00:00")
    assert full["ended"] == DAYS[1] and "Lost" in full["why"] and not L.holds(full)
    assert sum(x["how"] == "full" for x in book["lives"]) == 1
    go(DAYS[2], "10:30:00")
    new = [x for x in book["lives"] if x["how"] == "full"]
    assert [x["n"] for x in new] == [1, 2] and new[1]["cash"] == L.START and len(L.page(book)["lives"]) == 4


def test_reset_split_mismatch_and_pause(world):
    a, book, go = world
    go()
    a.own["BBB"] *= 2; a.price["BBB"] /= 2
    go(time="13:00:00"); assert not book["trouble"] and book["lives"][1]["news"][0]["shares"] == pytest.approx(8250 / 25)
    a.own["BBB"] -= 7
    n = len(a.log); go(time="15:20:00"); assert "BBB" in book["trouble"] and len(a.log) == n
    a.own["BBB"] += 7
    book["paused"] = True; go(); assert len(a.log) == n and not book["trouble"]
    a.own.clear(); a.cash = 100000
    go(DAYS[1], "10:30:00"); assert all(x["why"] == "The Alpaca account was reset" for x in book["lives"])
    book["paused"] = False; go(DAYS[2], "10:30:00"); assert sum(not x["ended"] for x in book["lives"]) == 3 and len(book["lives"]) == 6


def test_only_the_paper_address_can_be_reached(monkeypatch):
    b = L.Broker()
    monkeypatch.setattr(L.urllib.request, "urlopen", lambda *a, **k: pytest.fail("went out"))
    for m, u in (("POST", "https://api.alpaca.markets/v2/orders"), ("GET", "https://api.alpaca.markets/v2/account"), ("POST", "https://data.alpaca.markets/v2/x"), ("DELETE", "https://paper-api.alpaca.markets.evil.com/v2/")):
        with pytest.raises(RuntimeError):
            b.http(m, u, {})


def test_closed_market_and_stale_research(world):
    a, book, go = world
    a.open = False
    assert go() == "Market closed" and not a.log
    assert L.plan({"slots": {"x": {"state": "live"}}}, [{"id": "x", "day": "2026-12-01", "w": {"A": 1}}], [], {}, "2026-12-28", 5) is None
    w = L.near([{"idea": "december", "symbol": f"S{i}"} for i in range(300)] + [{"idea": "monthend", "symbol": "SPY", "decided": "2026-12-23"}], {}, "2026-12-28", 3)
    assert len(w) == 22 and sum(w.values()) == pytest.approx(1) and w["TLT"] == w["SPY"] == pytest.approx(.35)


def test_headlines():
    x = lambda t, s=("A",): {"symbols": list(s), "headline": t}
    assert H.useful(x("Acme Raises FY26 Guidance")) and not H.useful(x("Acme shares are trading higher")) and not H.useful(x("Good", "AB")) and not H.useful(x("Why Acme Stock Is Surging"))
    assert H.kind(["Acme Q3 EPS $1.10 Beats Estimate"]) == "Earnings" and H.kind(["FDA approval for Acme"]) == "Drug trial or approval" and H.kind(["Hello"]) == "Something else"
    ok = {"price": 20, "busy": 1e8, "jump": .06, "usual": .02}
    S = {"A": ok, "B": {**ok, "jump": .1}, "C": {**ok, "jump": .3}, "D": {**ok, "busy": 1e6}, "E": ok, "F": {**ok, "usual": .07}}
    news = [{"symbol": s, "title": t} for s, t in (("A", "good"), ("B", "good"), ("B", "bad"), ("C", "good"), ("D", "good"), ("E", "to be acquired, good"), ("F", "good"), ("Z", "good"))]
    assert [p["symbol"] for p in H.pick(S, news, lambda t: [1 if "good" in k else -1 for k in t])] == ["A"]


def test_this_mornings_picks_use_only_what_was_known(monkeypatch):
    asked = []
    def bars(get, host, head, symbols, timeframe, start, end, **q):
        asked.append((timeframe, end))
        if "BAD" in symbols:
            raise H.urllib.error.HTTPError("u", 400, "", {}, None)
        days = [{"t": f"{d.date()}T05:00:00Z", "c": 100 + i % 2, "v": 1e6} for i, d in enumerate(pd.bdate_range(end="2026-12-21", periods=25))]
        return {s: days if timeframe == "1Day" else [{"o": 104, "c": 106}] for s in symbols.split(",")}, 1
    monkeypatch.setattr(H, "bars", bars); monkeypatch.setenv("ALPACA_NEWS_ID", "x"); monkeypatch.setenv("ALPACA_NEWS_SECRET", "y")
    seen = {}
    monkeypatch.setattr(H, "stories", lambda host, head, a, b: seen.update(a=a, b=b) or [{"symbol": s, "title": "good"} for s in ("GOOD", "BAD", "BTCUSD")])
    monkeypatch.setattr(H, "reader", lambda: lambda t: [1.] * len(t))
    assert [p["symbol"] for p in H.today("2026-12-22")] == ["GOOD"]
    assert seen == {"a": "2026-12-21T21:00:00Z", "b": "2026-12-22T14:45:00Z"} and all(e < "2026-12-22T05:00:00Z" for f, e in asked if f == "1Day")
