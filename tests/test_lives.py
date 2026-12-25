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
            self.log.append({"id": str(len(self.log)), "client_order_id": body["client_order_id"], "status": "filled", "filled_qty": str(q), "filled_avg_price": str(p), "filled_at": f"{self.day}T{int(self.time[:2]) + 5:02}{self.time[2:]}Z", "submitted_at": self.day + "T15:05:00Z"})
            return self.log[-1]
        what = url.split("/v2/")[1].split("?")[0]
        if what == "clock":
            return {"is_open": self.open, "timestamp": f"{self.day}T{self.time}.123-05:00", "next_open": "x"}
        if what == "calendar":
            return [{"date": d, "close": "16:00"} for d in ["2026-12-24", *DAYS]]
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

    a.picks = [{"symbol": "BBB", "kind": "Earnings", "way": "good"}, {"symbol": "CCC", "kind": "Contract or partner", "way": "good"}, {"symbol": "AAA", "kind": "Analysts", "way": "bad"}, {"symbol": "TLT", "kind": "Luck", "way": "luck"}]

    def listen(day, hour, closed):
        out, a.picks = a.picks, []
        return out, hour < "10:00"

    def go(day=None, time=None, **price):
        a.day, a.time = day or a.day, time or a.time
        a.price.update(price)
        return L.run(book, b, lambda: (state, rows(), [], {}, ["x"]), listen)
    return a, book, go


def test_three_lives_trade_side_by_side_and_match_alpaca(world):
    a, book, go = world
    go()
    by = {x["how"]: x for x in book["lives"]}
    assert set(by) == set(L.NAMES) and sum(x["cash"] for x in book["lives"]) < 90000 and not by["skud"]["news"] and len(by["full"]["news"]) == 2
    assert by["full"]["cash"] == pytest.approx(10000 * .9, rel=.001) and by["mix"]["cash"] == pytest.approx(10000 * .95, rel=.001)
    n = len(a.log); go(time="10:06:00"); assert len(a.log) == n
    go(time="15:20:00")
    h = L.holds(by["skud"])
    assert h["AAA"] * 100 == pytest.approx(10000 * .35, rel=.01) and h["TLT"] * 90 == pytest.approx(10000 * .3, rel=.01)       # three trading days are left, so near misses hold bonds
    assert by["mix"]["shares"]["AAA"] * 100 == pytest.approx(5000 * .35, rel=.02) and not by["full"]["shares"]
    n = len(a.log); go(time="15:55:00"); assert len(a.log) == n                                   # bought today, so kept
    assert all(x["cash"] > -1 for x in book["lives"])
    total = {s: sum(L.holds(x).get(s, 0) for x in book["lives"]) for s in a.own}
    assert total == pytest.approx(a.own)
    go(DAYS[1], "15:20:00", BBB=60.); assert len(by["full"]["news"]) == 2
    go(time="15:52:00"); assert not by["full"]["news"] and not by["mix"]["news"]                  # the next day's close
    assert [k["gain"] for k in book["picks"]] == [pytest.approx(.2), pytest.approx(0)]
    assert by["full"]["cash"] == pytest.approx(10000 + 500 * .2, rel=.001)
    p = L.page(book)
    json.dumps(p); assert p["kinds"][0][0] in ("Earnings", "Contract or partner") and p["cost"] == 0 and len(p["ready"]) == 5 and not p["ready"][-1][2]


def test_news_has_no_fixed_number_of_stocks_and_the_oldest_makes_room(world):
    a, book, go = world
    names = [f"N{i}" for i in range(60)]
    a.price |= {s: 10. for s in names}
    pick = lambda q: [{"symbol": s, "kind": "Earnings", "way": "good"} for s in q]
    a.picks = pick(names[:30]); go(time="09:32:00")
    full = next(x for x in book["lives"] if x["how"] == "full")
    assert [p["symbol"] for p in full["news"]] == names[:10]                                      # overnight news: half the money
    a.picks = pick(names[30:35]); go(time="10:32:00"); assert len(full["news"]) == 15
    a.picks = pick(names[35:45]); go(time="11:02:00")
    held = [p["symbol"] for p in full["news"]]
    assert set(names[35:45]) <= set(held) and "N0" not in held and full["cash"] > -1 and 19 <= len(held) <= 20
    assert any(t["why"] == "room" for t in book["trades"])
    assert {s: sum(L.holds(x).get(s, 0) for x in book["lives"]) for s in a.own} == pytest.approx(a.own)


def test_a_life_that_goes_bad_ends_and_a_new_one_starts_the_next_day(world):
    a, book, go = world
    go()
    full = next(x for x in book["lives"] if x["how"] == "full")
    full["cash"] -= 3100; a.cash -= 3100                                                       # a very bad day
    go(time="14:00:00")
    assert full["ended"] == DAYS[0] and "Lost" in full["why"] and not L.holds(full)
    a.picks = [{"symbol": "AAA", "kind": "Earnings", "way": "good"}]
    go(time="14:30:00"); assert sum(x["how"] == "full" for x in book["lives"]) == 1
    go(DAYS[1], "10:30:00")
    new = [x for x in book["lives"] if x["how"] == "full"]
    assert [x["n"] for x in new] == [1, 2] and new[1]["cash"] == L.START and len(L.page(book)["lives"]) == 10


def test_reset_split_mismatch_and_pause(world):
    a, book, go = world
    go()
    full = next(x for x in book["lives"] if x["how"] == "full")
    a.own["BBB"] *= 2; a.price["BBB"] /= 2
    go(time="13:00:00"); assert not book["trouble"] and full["news"][0]["shares"] == pytest.approx(500 / 25)
    a.own["BBB"] -= 7
    n = len(a.log); go(time="15:20:00"); assert "BBB" in book["trouble"] and len(a.log) == n
    a.own["BBB"] += 7
    book["paused"] = True; go(); assert len(a.log) == n and not book["trouble"]
    a.own.clear(); a.cash = 100000
    go(DAYS[1], "10:30:00"); assert all(x["why"] == "The Alpaca account was reset" for x in book["lives"])
    book["paused"] = False; go(DAYS[2], "10:30:00"); assert sum(not x["ended"] for x in book["lives"]) == 9 and len(book["lives"]) == 18


def test_the_watch_goes_on_until_the_close_and_survives_a_bad_minute(world, monkeypatch):
    a, book, _ = world
    clock, said = [0.], []
    def sleep(s):
        clock[0] += s
        h, m = divmod(15 * 60 + 50 + int(clock[0] // 60), 60); a.time = f"{h}:{m:02}:00"; a.open = h < 16
    a.time = "15:50:00"
    monkeypatch.setattr(L, "save", lambda *k: said.append(a.time)); monkeypatch.setattr(L, "latest", lambda: ({"slots": {}}, [], [], {}, []))
    real, bad = L.run, [1]
    def run(*k):
        if bad.pop() if bad else 0: raise OSError("network")
        return real(*k)
    monkeypatch.setattr(L, "run", run)
    a_clock = a.__class__.__call__
    monkeypatch.setattr(a.__class__, "__call__", lambda self, m, u, body=None: {**a_clock(self, m, u, body), "timestamp": f"{self.day}T{self.time}-05:00", "next_open": "2026-12-29T09:30:00-05:00"} if u.endswith("/clock") else a_clock(self, m, u, body))
    assert L.watch(book, L.Broker(a, lambda s: None), lambda *k: ([], False), sleep=sleep, clock=lambda: clock[0], online=False) is False
    assert said and 9 * 60 <= clock[0] <= 11 * 60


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
    assert L.plan({"slots": {"x": {"state": "live"}}}, [{"id": "x", "day": "2026-12-01", "w": {"A": 1}}], [], {}, [], "2026-12-28", 5) is None
    w = L.near([{"idea": "december", "symbol": f"S{i}"} for i in range(300)] + [{"idea": "monthend", "symbol": "SPY", "decided": "2026-12-23"}], {}, "2026-12-28", 3)
    assert len(w) == 22 and sum(w.values()) == pytest.approx(1) and w["TLT"] == w["SPY"] == pytest.approx(.35)


def test_headlines():
    x = lambda t, s=("A",): {"symbols": list(s), "headline": t}
    assert H.useful(x("Acme Raises FY26 Guidance")) and not H.useful(x("Acme shares are trading higher")) and not H.useful(x("Good", "AB")) and not H.useful(x("Why Acme Stock Is Surging"))
    assert H.kind(["Acme Q3 EPS $1.10 Beats Estimate"]) == "Earnings" and H.kind(["FDA approval for Acme"]) == "Drug trial or approval" and H.kind(["Hello"]) == "Something else"


def test_the_listener_gives_each_headline_once_and_uses_only_what_was_known(monkeypatch):
    asked, news = [], [("GOOD", "good"), ("GOOD", "best"), ("BAD", "good"), ("BTCUSD", "good"), ("THIN", "good"), ("DEAL", "to be acquired, good"), ("MEH", "meh"), ("SAD", "awful")]
    def bars(get, host, head, symbols, timeframe, start, end, **q):
        asked.append(end)
        if "BAD" in symbols:
            raise H.urllib.error.HTTPError("u", 400, "", {}, None)
        return {s: [{"c": 100, "v": 10 if s == "THIN" else 1e6}] * 25 for s in symbols.split(",")}, 1
    spans = []
    monkeypatch.setattr(H, "bars", bars); monkeypatch.setenv("ALPACA_NEWS_ID", "x"); monkeypatch.setenv("ALPACA_NEWS_SECRET", "y")
    monkeypatch.setattr(H, "stories", lambda host, head, a, b: spans.append(a) or [{"symbol": s, "title": t} for s, t in news])
    monkeypatch.setattr(H, "reader", lambda: lambda t: [{"best": .97, "meh": .3, "awful": -.95}.get(k, .92) for k in t])
    at = [H.datetime(2026, 12, 28, 14, 31, tzinfo=H.timezone.utc)]
    ear = H.Listener(lambda: at[0])
    got, night = ear("2026-12-28", "09:31", "2026-12-24T13:00")
    luck = [k for k in got if k["way"] == "luck"]
    assert len(luck) == 1 and night and [(k["symbol"], k["mark"], k["way"]) for k in got if k not in luck] == [("GOOD", .97, "good"), ("SAD", .95, "bad")] and spans == ["2026-12-24T17:47:00Z"] and set(asked) == {"2026-12-27T23:00:00Z"}
    at[0] += H.timedelta(minutes=1); news.append(("MEH", "good"))
    got, night = ear("2026-12-28", "09:32", "2026-12-24T13:00")
    assert not night and [k["symbol"] for k in got if k["way"] != "luck"] == ["MEH"] and spans[1] == "2026-12-28T14:28:00Z"



def test_quick_news_goes_after_half_an_hour_and_each_way_reads_its_own_headlines(world):
    a, book, go = world
    go()
    by = {x["how"]: x for x in book["lives"]}
    assert {h: sorted(p["symbol"] for p in by[h]["news"]) for h in ("full", "quick", "bad", "monkey", "mix")} == {"full": ["BBB", "CCC"], "quick": ["BBB", "CCC"], "bad": ["AAA"], "monkey": ["TLT"], "mix": ["BBB", "CCC"]}
    go(DAYS[0], "11:00:00")
    assert not by["quick"]["news"] and len(by["full"]["news"]) == 2
    go(time="15:20:00")
    share = lambda h, s: L.holds(by[h]).get(s, 0) * a.price[s] / 10000
    assert share("near", "TLT") == pytest.approx(1, abs=.01) and share("steady", "SPY") == pytest.approx(.75, abs=.01) and share("top", "AAA") == pytest.approx(.5, abs=.01)
    assert {s: sum(L.holds(x).get(s, 0) for x in book["lives"]) for s in a.own} == pytest.approx(a.own)


def test_every_order_costs_a_little_more_than_alpaca_says(world):
    a, book, go = world
    go()
    spent = 100000 - a.cash
    assert 90000 - sum(x["cash"] for x in book["lives"]) == pytest.approx(spent * (1 + L.EXTRA))
