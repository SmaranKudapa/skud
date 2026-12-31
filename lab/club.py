"""Paper bets on Kalshi's questions, at prices really on offer. Nothing is ever bought: this only reads prices, which takes no account and no key.

Started on 24 December 2026 with the three ideas that did best on past questions but had too few of them to be sure (rain.py, airports.py, mortgages.py). The rules are
the ones tested, with the exceptions written here.

Rain       Kalshi no longer asks about New York alone. It now asks every day about some eighty cities, and a trace of rain no longer counts. So the same method runs in
           the twenty cities below, each with its own two years of forecasts and reports, with a trace counted as dry. One bet per city and day, 22:00 to midnight UTC.
Airports   Unchanged. One bet a week, from Thursday 17:00 UTC for a day.
Mortgages  Unchanged. One bet a week, from Wednesday 21:00 UTC for 16 hours, once Tuesday's yield is out.
Heat       Since 25 December 2026. Tomorrow's highest temperature in eight cities, with the rules of heat.py, which came close on past questions. One bet per city and day, 20:30 to midnight UTC. live.py does the same on Polymarket.
Lives      The same chances are then handed to stakes.py, which bets pretend money on them in six ways, and at the end of the round to climb.py, which tries to get as far as it can from $5.
Forecasts  Since 25 December 2026. Once a day a forecaster answers a dozen questions drawn by lot (ask.py), without seeing a price. Research finds AI about as good as the price and rarely better, so its answer counts for half
           and the price for the other half. Only what then looks 8 cents too cheap after fees is bet on, within a day of the answer. For every answer, bet or not, it is kept who was closer.
Price      What 20 questions would really have cost from the offers on the table, 8 cents too cheap after fees, leaving at least 5.

Private    Kalshi lets members use its data for their own trading, not pass it on. So prices and single bets are never printed or published. They are kept encrypted in the
           runner's cache, and only totals are shown. If the cache is ever lost, counting goes on from the totals.

python -m lab.club   safe to run as often as you like
"""
import base64
import gzip
import hashlib
import io
import json
import os
import re
import time
from datetime import datetime, timezone
from urllib.error import HTTPError

import numpy as np
import pandas as pd
from cryptography.fernet import Fernet, InvalidToken

from skud.store import ROOT, now

from .proof import OPEN, behind, proof
from . import airports, ask as A, bets as B, climb as C, heat, live, mortgages, rain, stakes as S
from .insiders import CACHE

API, SHOWN, FEW = "https://external-api.kalshi.com/trade-api/v2", ROOT / "site" / "club.json", 5
IDEAS = {"rain": "Rain tomorrow, 20 cities", "airports": "Airport passengers this week", "mortgages": "Mortgage rate this week", "heat": "Highest temperature, 8 cities", "forecasts": "Our own forecasts"}
CITY = "NYC BOS PHL DCA ATL MIA TPA MSY HOU DFW AUS SAT ORD DTW MSP DEN SEA SFO LAX PDX".split()
DAY, HOUR = pd.Timedelta(days=1), pd.Timedelta(hours=1)


# ---- the private ledger

class Box(Fernet):
    """Packs before it locks. Locked text can't be packed any more, not by git either: a book saved 35 times a day would have filled gigabytes within months. Books from before are still read."""
    def encrypt(self, data):
        return super().encrypt(gzip.compress(data, mtime=0))

    def decrypt(self, token, ttl=None):
        x = super().decrypt(token, ttl)
        return gzip.decompress(x) if x[:2] == b"\x1f\x8b" else x


def box():
    return Box(base64.urlsafe_b64encode(hashlib.sha256(b"skud ledger " + os.environ["TIINGO_KEY"].encode()).digest()))


def load(file, shown):
    if file.exists():
        try:
            return json.loads(box().decrypt(file.read_bytes()))
        except InvalidToken:                                                                  # the Tiingo key was changed, and with it the lock
            print("The ledger can't be opened any more, so counting goes on from the totals", flush=True)
    old = json.loads(shown.read_text())["ideas"] if shown.exists() else []
    return {"base": {x["id"]: {k: x[k] for k in ("bets", "done", "won", "gain")} for x in old}, "bets": []}


def save(file, book):
    file.parent.mkdir(exist_ok=True)
    file.write_bytes(box().encrypt(json.dumps(book).encode()))


def when(b):
    """The day a bet belongs to."""
    m = re.search(r"\d{4}-\d\d-\d\d", f"{b['key']}")
    return m[0] if m else str(b["key"])


def known(b):
    """The day the answer was known. Older bets have no such note: weather is known on the day it is about, the rest counts as known last."""
    return min(b.get("settled") or OPEN, when(b) if b["idea"] in ("rain", "heat") else OPEN)


def closer(book):
    """Who was closer to what happened, the forecaster or the price: the average squared miss of each. Smaller is better."""
    s = [x for x in book.get("said", []) if x.get("yes") is not None]
    miss = lambda k: round(sum((x[k] - x["yes"]) ** 2 for x in s) / len(s), 4) if len(s) >= 20 else None
    tens = {}
    for x in s:
        tens.setdefault(min(int(x["ours"] * 10), 9), []).append(x)
    bins = [[round(sum(x["ours"] for x in v) / len(v), 3), round(sum(x["yes"] for x in v) / len(v), 3), len(v)] for _, v in sorted(tens.items())] if len(s) >= FEW else None      # for the track record (track.py)
    return {"said": len(book.get("said", [])), "done": len(s), "ours": miss("ours"), "price": miss("price"), **({"bins": bins} if bins else {})}


def totals(book):
    out = []
    for id, name in IDEAS.items():
        mine, base = [b for b in book["bets"] if b["idea"] == id], book["base"].get(id) or {"bets": 0, "done": 0, "won": 0, "gain": None}
        done = [b for b in mine if b.get("won") is not None]
        lost = base["gain"] is None and base["done"] > 0                                   # those gains were never shown, so they can't be counted
        n, won = len(done) + base["done"] * (not lost), sum(b["won"] for b in done) + (base["won"] or 0) * (not lost)
        gain = (sum(b["gain"] for b in done) + (base["gain"] or 0) * base["done"]) / n if n else 0
        rows = [((b.get("written") or when(b))[:10], known(b), b["paid"] + B.fee(b["paid"]), b.get("won")) for b in mine if b.get("answer")]
        out.append({"id": id, "name": name, "bets": len(mine) + base["bets"], "done": n, "won": won if n >= FEW else None, "gain": round(gain, 4) if n >= FEW else None,
                    "proof": proof(rows) if len(done) >= FEW else None, "behind": behind(rows)})
    return {"at": now(), "since": "2026-12-24", "ideas": out, "closer": closer(book), "read": book.get("read", {})}


# ---- reading Kalshi

def ask(path):
    return json.loads(heat.get(f"{API}/{path}"))


def questions(series):
    out, cursor = [], ""
    while True:
        d = ask(f"markets?series_ticker={series}&status=open&limit=1000&cursor={cursor}")
        out, cursor = out + d["markets"], d.get("cursor")
        if not cursor:
            return out


def table(ticker):
    """Everything on offer now, each side: [(price, contracts)]. The book lists bids, and a bid for no at 30 cents is an offer of yes at 70."""
    b = ask(f"markets/{ticker}/orderbook")["orderbook_fp"]
    turn = lambda bids: [(round(1 - float(p), 4), float(n)) for p, n in bids or []]
    return {"yes": turn(b.get("no_dollars")), "no": turn(b.get("yes_dollars"))}


def offers(ticker):
    """What 20 questions would cost now, each side."""
    return {side: live.cost([{"price": p, "size": n} for p, n in there]) for side, there in table(ticker).items()}


def bet(idea, key, chance):
    """chance: {ticker: of yes}. The best answer, if any is good enough."""
    got = live.best([{"answer": t, **offers(t)} for t in chance], chance)
    return {"idea": idea, "key": key, "written": now(), "all": chance} | (got or {"answer": None})


# ---- the three ideas. Each gives (key, function that makes the bet) for what can be decided now.

def wet_history(station, today):
    """Two years of evening forecasts of the chance of rain. Only the newest days are asked for again."""
    f = CACHE / f"wet-{station}.parquet"
    d = pd.read_parquet(f) if f.exists() else None
    start = today - 762 * DAY if d is None else d.runtime.max().tz_convert(None).normalize()
    for a in pd.date_range(start, today, freq="150D"):
        t = heat.get(f"{heat.IEM}/cgi-bin/request/mos.py?station={station}&model=NBS&sts={a:%Y-%m-%d}T00:00Z&ets={min(a + 150 * DAY, today + DAY):%Y-%m-%d}T00:00Z&format=csv")
        if "runtime" in t[:200]:
            x = pd.read_csv(io.StringIO(t), low_memory=False)
            x = x[x.runtime.str[11:13].isin(["18", "19"])].reindex(columns=["runtime", "ftime", "p12"]).dropna()
            x["runtime"], x["ftime"], x["p12"] = pd.to_datetime(x.runtime, utc=True), pd.to_datetime(x.ftime, utc=True), x.p12.astype(float)
            d = x if d is None else pd.concat([d, x]).drop_duplicates(["runtime", "ftime"], keep="last")
    CACHE.mkdir(exist_ok=True)
    d.to_parquet(f)
    return rain.wet(d)


def warm(today):
    """Two years of forecasts for twenty cities take a quarter of an hour, or more, so they are fetched before the evening, 20 minutes' worth a run, and kept."""
    began = time.monotonic()
    for c in CITY:
        if time.monotonic() - began > 1200:
            print("history: the rest next time", flush=True)
            break
        if not (CACHE / f"wet-K{c}.parquet").exists():
            try:
                wet_history("K" + c, today)
            except Exception as e:
                print("history", c, type(e).__name__, flush=True)


def rained(station, today):
    rows = [r for y in range(today.year - 2, today.year + 1) for r in json.loads(heat.get(f"{heat.IEM}/json/cli.py?station={station}&year={y}"))["results"]]
    if not rows:
        return pd.Series(dtype=float)
    d = pd.DataFrame(rows).drop_duplicates("valid", keep="last")
    return pd.Series(pd.to_numeric(d.precip.replace("T", 0), errors="coerce").to_numpy(), pd.to_datetime(d.valid)).dropna()


def place(m):
    """The weather station a question names: 'at Central Park (KNYC)' or 'at CLINYC'."""
    s = re.search(r"\(K([A-Z]{3})\)|CLI([A-Z]{3})\b", m.get("rules_primary", ""))
    return (s[1] or s[2]) if s else None


def rain_now(t):
    today = pd.Timestamp(t.date())
    day = today + DAY
    if t.hour < 22:
        return
    for m in questions("KXRAIN"):
        city = place(m)
        if city in CITY and heat.when(m["ticker"]) == day and not float(m.get("floor_strike") or 0):
            def make(m=m, city=city):
                f = wet_history("K" + city, today)
                r = rained("K" + city, today)
                past = pd.concat([f.rename("f"), r.rename("r")], axis=1).dropna()
                past = past[(past.index < today) & (past.index >= day - rain.SPAN * DAY)]
                if day in f.index and len(past) >= 200:
                    return bet("rain", f"{city} {day.date()}", {m["ticker"]: rain.chance(f[day], past.f.to_numpy(), (past.r > 0).to_numpy(float))})
            yield f"{city} {day.date()}", make


def heat_now(t):
    today = pd.Timestamp(t.date())
    day = today + DAY
    if (t.hour, t.minute) < (20, 30):
        return
    for short, station in heat.CITY.items():
        def make(short=short, station=station):
            f = live.forecast(station, today)
            if day not in f.index:
                return None                                                                    # this afternoon's forecast isn't out yet
            rows = [r for y in (today.year - 1, today.year) for r in json.loads(heat.get(f"{heat.IEM}/json/cli.py?station={station}&year={y}"))["results"]]
            d = pd.DataFrame(rows).drop_duplicates("valid", keep="last")
            high = pd.Series(pd.to_numeric(d.high, errors="coerce").to_numpy(), pd.to_datetime(d.valid))
            miss = (high - f).dropna()
            miss = miss[(miss.index < today) & (miss.index >= today - 366 * DAY)].to_numpy()
            qs = [(m["ticker"], *heat.span(m["yes_sub_title"])) for m in questions(f"KXHIGH{short}") if heat.when(m["ticker"]) == day]
            qs = [q for q in qs if not np.isnan(q[1])]
            if len(miss) >= 120 and qs:
                return bet("heat", f"{short} {day.date()}", {q: heat.chance(f[day], miss, lo, hi) for q, lo, hi in qs})
        yield f"{short} {day.date()}", make


def airports_now(t):
    at = pd.Timestamp(t).tz_convert(None)
    thursday = at.normalize() - pd.Timedelta(days=(at.day_of_week - 3) % 7) + 17 * HOUR
    if not thursday <= at < thursday + DAY:
        return
    sunday = thursday.normalize() + 3 * DAY

    def make():
        page = "https://www.tsa.gov/travel/passenger-volumes"
        def year(y):
            try:
                return airports.read(heat.get(f"{page}/{y}"))
            except HTTPError as e:
                if e.code != 404 or y != at.year - 1:
                    raise
                return pd.Series(dtype=float)                                                  # early in January last year has no page of its own yet and may still be on the main one. If days are missing, guess() says so
        s = pd.concat([year(y) for y in range(at.year - 3, at.year)] + [airports.read(heat.get(page))])
        s = s[~s.index.duplicated()].sort_index()
        weeks = pd.date_range(sunday - 54 * 7 * DAY, sunday, freq="W-SUN")
        g = pd.Series({w: airports.guess(s, w) for w in weeks})
        true = pd.Series({w: s.reindex(pd.date_range(w - 6 * DAY, w)).mean(skipna=False) for w in weeks})
        miss = ((true - g) / g).dropna()
        miss = miss[(miss.index + 2 * DAY < thursday) & (miss.index + 2 * DAY >= thursday - 364 * DAY)]
        if len(miss) < 40 or np.isnan(g[sunday]):
            return None
        x = g[sunday] * (1 + miss.to_numpy())
        qs = [m for m in questions("KXTSAW") if heat.when(m["ticker"]) == sunday and "bove" in m["yes_sub_title"]]
        line = lambda m: float(m["yes_sub_title"].replace(",", "").split()[1]) * 1e6
        return bet("airports", str(sunday.date()), {m["ticker"]: float(B.bell((x - line(m)) / (.3 * x.std())).mean()) for m in qs}) if qs else None
    yield str(sunday.date()), make


def mortgages_now(t):
    at = pd.Timestamp(t).tz_convert(None)
    wednesday = at.normalize() - pd.Timedelta(days=(at.day_of_week - 2) % 7) + 21 * HOUR
    if not wednesday <= at < wednesday + 16 * HOUR:
        return
    thursday = wednesday.normalize() + DAY

    def make():
        rate, y = mortgages.series("MORTGAGE30US"), mortgages.series("DGS10")
        if y.index.max() < thursday - 2 * DAY or rate.index.max() >= thursday - 2 * DAY:       # Tuesday's yield isn't out, or the answer already is
            return None
        g = mortgages.guesses(mortgages.moves(pd.concat([rate, pd.Series({thursday: rate.iloc[-1]})]), y))
        miss = (rate - g.reindex(rate.index)).dropna()
        miss = miss[(miss.index >= wednesday - 364 * DAY)].to_numpy()
        qs = [m for m in questions("KX30YMORTW") if heat.when(m["ticker"]) == thursday and "bove" in m["yes_sub_title"]]
        if len(miss) < 40 or not qs:
            return None
        x, line = g[thursday] + miss, lambda m: float(re.search(r"([\d.]+)%", m["yes_sub_title"])[1])
        return bet("mortgages", str(thursday.date()), {m["ticker"]: float(B.bell((x - line(m) - .005) / (.3 * x.std())).mean()) for m in qs})
    yield str(thursday.date()), make


def forecasts_now(t):
    for f in A.said():
        if 0 <= (t - datetime.fromisoformat(f["written"])).total_seconds() < 86400:
            def make(f=f):
                m = ask(f"markets/{f['ticker']}")["market"]
                price = (float(m["yes_bid_dollars"]) + float(m["yes_ask_dollars"])) / 2
                return bet("forecasts", f["written"][:10] + " " + f["ticker"], {f["ticker"]: (f["chance"] + price) / 2}) | {"own": {f["ticker"]: f["chance"]}, "said": {"ticker": f["ticker"], "ours": f["chance"], "price": round(price, 4)}}
            yield f["ticker"], make


def result(ticker):
    """yes, no, or None when it isn't known. Kalshi moves old questions to another address, and one that can't be found must not stop the rest."""
    for path in (f"markets/{ticker}", f"historical/markets/{ticker}"):
        try:
            return ask(path)["market"].get("result")
        except Exception as e:
            print("settling:", type(e).__name__, flush=True)


def settle(book):
    for s in book.get("said", []):
        if s.get("yes") is None:
            r = result(s["ticker"])
            if r in ("yes", "no"):
                s["yes"] = int(r == "yes")
    for b in book["bets"]:
        if b.get("won") is None:
            r = result(b["answer"])
            if r in ("yes", "no"):
                b["won"], b["settled"] = int(r == b["side"]), now()[:10]
                b["gain"] = round(b["won"] - b["paid"] - B.fee(b["paid"]), 4)


def main(t=None):
    t, file = t or datetime.now(timezone.utc), CACHE / "club.bin"
    book = load(file, SHOWN)
    settle(book)
    day, lives = str(t.date()), S.load(box())
    S.settle(lives, result, day)
    C.settle(lives, result, day)
    S.begin(lives, day)
    C.begin(lives, day)
    if t.hour < 22:
        warm(pd.Timestamp(t.date()))
    looked, found = set(map(tuple, book.setdefault("looked", []))), []
    for idea, todo in (("rain", rain_now), ("airports", airports_now), ("mortgages", mortgages_now), ("heat", heat_now), ("forecasts", forecasts_now)):
        tried = made = trouble = 0
        try:
            for key, make in todo(t):
                if (idea, key) in looked:
                    continue
                tried += 1
                try:
                    b = make()
                except Exception as e:                                                       # one city's trouble must not stop the others
                    trouble += 1
                    print(idea, type(e).__name__, flush=True)
                    continue
                if b:
                    looked.add((idea, key))
                    chance, own = b.pop("all", {}), b.pop("own", None)
                    tables = {}

                    def look(ticker, tables=tables):
                        tables[ticker] = table(ticker)
                        return tables[ticker]
                    found.append((idea, key, own or chance, tables))
                    try:
                        S.take(lives, idea, key, chance, own or chance, look, day)
                    except Exception as e:
                        print(idea, "lives:", type(e).__name__, flush=True)
                    if "said" in b:
                        book.setdefault("said", []).append(b.pop("said"))
                    if b["answer"]:
                        book["bets"].append(b)
                        made += 1
        except Exception as e:
            print(idea, "could not be asked:", type(e).__name__)
        if tried > trouble:                                                                      # skud/uptodate.py sounds the alarm when this day gets old
            book.setdefault("read", {})[idea] = day
        print(f"{idea}: looked at {tried}, {made} bets, {trouble} errors", flush=True)
    try:
        C.play(lives, found, table, day)
    except Exception as e:                                                                       # must not cost the other bets
        print("climb:", type(e).__name__, flush=True)
    book["looked"] = sorted(looked)[-3000:]
    save(file, book)
    SHOWN.write_text(json.dumps(totals(book), separators=(",", ":")))
    S.mark(lives, day)
    done = json.loads((ROOT / "site" / "questions.json").read_text()) if (ROOT / "site" / "questions.json").exists() else []
    S.save(lives, box(), passed=sum(bool((x.get("sealed") or {}).get("ok")) and not x.get("stopped") for x in done), tested=len(done), closer=closer(book))
    C.save(lives)
    print(SHOWN.read_text(), S.SHOWN.read_text())


if __name__ == "__main__":
    main()
