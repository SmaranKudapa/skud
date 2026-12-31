"""The track record: predictions written down before anybody can know, then scored in public. "When Skud says 70%, does it happen 70% of the time?"

Started on 30 December 2026. Anybody can look: every prediction goes to data/track.jsonl on the public data branch the evening before, where GitHub shows when it arrived, and every line carries a fingerprint of the one before it, so that none can be changed, taken out or slipped in later without
breaking all that follow. python -m lab.track check   goes through the whole chain. Answers go into a file of their own.

Rain       Will it rain tomorrow, in twenty cities. The chance of rain.py: of the past two years' days with a similar forecast from the weather service, how often it rained. A trace is dry.
Heat       Will tomorrow's highest temperature in eight cities be above a number, drawn by lot within four degrees of the forecast, so that all chances come up. The chance of heat.py, from the past year's misses.
Markets    Will a price close more than so much away from today's, up or down, on the next trading day: 1% for four funds, 2% for eight companies. From how much it has moved lately. Which way it will go isn't asked, because nothing here can tell.
Usual      Beside every chance stands what somebody would say who only knows the past: how often it rained or was that warm at this time of year, how often the price moved that much in two years. Being right is easy where the usual is right as well. What counts is the miss
           (average squared distance between chance and what happened, smaller is better) beside the miss of the usual.
World      The forecaster's answers to Kalshi's questions (ask.py) are in data/forecasts.json the same way, without fingerprints. Only their totals are shown, as with everything from Kalshi.
Late       Weather is only written down from 22:00 to midnight UTC of the day before, markets from 22:15 UTC on a trading day. What would be late is left out for good.

Forecasts and reports: Iowa State University's archive of the National Weather Service. Prices: Tiingo, never saved: only whether it happened.
"""
import hashlib
import json
import os
import random
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from skud.store import ROOT, now

BOOK, KNOWN, SHOWN = ROOT / "data" / "track.jsonl", ROOT / "data" / "track-answers.json", ROOT / "site" / "track.json"
PAGE, CHART = ROOT / "data" / "track.md", ROOT / "data" / "track.svg"
DAY, BINS = pd.Timedelta(days=1), 10
PRICES = {**dict.fromkeys("spy qqq tlt gld".split(), .01), **dict.fromkeys("aapl nvda tsla amzn jpm xom jnj ko".split(), .02)}
NAMES = {"rain": "Rain", "heat": "Heat", "markets": "Markets", "world": "World questions"}


# ---- the chain

def stamp(line, before):
    body = json.dumps({k: line[k] for k in sorted(line) if k not in ("before", "print")}, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256((before + body).encode()).hexdigest()[:20]


def read(file=None):
    f = file or BOOK
    return [json.loads(x) for x in f.read_text(encoding="utf-8").splitlines() if x] if f.exists() else []


def add(book, new):
    """Appends predictions that aren't there yet. Nothing that is there is ever touched."""
    have = {x["id"] for x in book}
    for x in new:
        if x["id"] not in have and .0 <= x["chance"] <= 1:
            before = book[-1]["print"] if book else ""
            line = {**x, "at": x.get("at") or now()}
            book.append({**line, "before": before, "print": stamp(line, before)})
            have.add(x["id"])
    return book


def broken(book):
    """The first line that doesn't fit the one before it, or None."""
    before = ""
    for k, x in enumerate(book):
        if x["before"] != before or x["print"] != stamp(x, before):
            return k
        before = x["print"]
    return None


# ---- predictions

def near(s, day, width=20):
    """Past days at about this time of the year."""
    off = np.abs((s.index.dayofyear.to_numpy() - day.dayofyear + 182) % 365 - 182)
    return s[(off <= width) & (s.index < day)]


def clip(p):
    return round(float(np.clip(p, .01, .99)), 3)


def rains(today):
    from . import club, rain
    day = today + DAY
    for city in club.CITY:
        def make(city=city):
            f, r = club.wet_history("K" + city, today), club.rained("K" + city, today)
            past = pd.concat([f.rename("f"), r.rename("r")], axis=1).dropna()
            past = past[(past.index < today) & (past.index >= day - rain.SPAN * DAY)]
            if day in f.index and len(past) >= 200:
                usual = near(r, day)
                return {"chance": clip(rain.chance(f[day], past.f.to_numpy(), (past.r > 0).to_numpy(float))), "usual": clip(((usual > 0).sum() + 1) / (len(usual) + 2)), "ask": f"Rain in {city} on {day.date()}"}
        yield f"rain {city} {day.date()}", make


def highs(station, today):
    from . import heat
    rows = [r for y in range(today.year - 2, today.year + 1) for r in json.loads(heat.get(f"{heat.IEM}/json/cli.py?station={station}&year={y}"))["results"]]
    d = pd.DataFrame(rows).drop_duplicates("valid", keep="last")
    return pd.Series(pd.to_numeric(d.high, errors="coerce").to_numpy(), pd.to_datetime(d.valid)).dropna()


def heats(today):
    from . import heat, live
    day = today + DAY
    for short, station in heat.CITY.items():
        def make(short=short, station=station):
            f, h = live.forecast(station, today), highs(station, today)
            miss = (h - f).dropna()
            miss = miss[(miss.index < today) & (miss.index >= today - 366 * DAY)].to_numpy()
            if day in f.index and len(miss) >= 120:
                over = int(round(f[day])) + random.Random(f"{short} {day.date()}").randint(-4, 4)
                usual = near(h, day)
                return {"chance": clip(heat.chance(f[day], miss, over + 1, 200)), "usual": clip(((usual > over).sum() + 1) / (len(usual) + 2)), "ask": f"Above {over}°F in {short} on {day.date()}", "over": over}
        yield f"heat {short} {day.date()}", make


def move(close, size):
    """Chance that the next close is more than `size` away: past moves, measured in what was usual just before each, put on today's usual."""
    r = close.pct_change().dropna()
    usual = np.sqrt((r ** 2).ewm(span=20).mean())
    z = (r / usual.shift(1)).iloc[-500:].dropna().abs()
    return float((z * usual.iloc[-1] > size).mean()), float((r.iloc[-500:].abs() > size).mean())


def moves(today, prices):
    for s, size in PRICES.items():
        def make(s=s, size=size):
            c = prices(s)
            if c.index[-1] == today and len(c) > 520:                                             # today's close must be in
                ours, usual = move(c, size)
                return {"chance": clip(ours), "usual": clip(usual), "ask": f"{s.upper()} moves more than {size:.0%} on the trading day after {today.date()}", "from": str(today.date())}
        yield f"markets {s.upper()} {today.date()}", make


def predict(book, t, prices, minutes=15):
    """A slow source may cost its own predictions but never the others: the quick ones come first, three are asked at a time, and after `minutes` no new one is begun. What was fetched is kept, so the next round gets further."""
    today, have, new, began = pd.Timestamp(t.date()), {x["id"] for x in book}, [], time.monotonic()
    todo = [] if t.hour < 22 else ([("markets", moves(today, prices))] if (t.hour, t.minute) >= (22, 15) and today.dayofweek < 5 else []) + [("heat", heats(today)), ("rain", rains(today))]

    def work(job):
        id, make = job
        if time.monotonic() - began > minutes * 60:
            return id, "late"
        try:
            return id, make()
        except Exception as e:                                                                     # one source's trouble mustn't stop the rest
            print(id, type(e).__name__, flush=True)
            return id, "trouble"
    for subject, items in todo:
        with ThreadPoolExecutor(3) as pool:
            got = list(pool.map(work, [(i, m) for i, m in items if i not in have]))
        for id, x in got:
            if isinstance(x, dict) and np.isfinite(x["chance"]) and np.isfinite(x["usual"]) and datetime.now(timezone.utc).date() == t.date():
                new.append({"id": id, "subject": subject, **x})
        print(subject, "new:", sum(x["subject"] == subject for x in new), "trouble:", sum(x == "trouble" for _, x in got if isinstance(x, str)), "no time left:", sum(x == "late" for _, x in got if isinstance(x, str)), flush=True)
    return new


# ---- answers

def answer(book, known, today, prices):
    from . import club, heat
    rainy, hot = {}, {}
    for x in book:
        if x["id"] in known:
            continue
        subject, what, day = x["id"].split(" ")
        day = pd.Timestamp(day)
        try:
            if subject == "rain" and day < today:
                if what not in rainy:
                    rainy[what] = club.rained("K" + what, today)
                if day in rainy[what].index:
                    known[x["id"]] = int(rainy[what][day] > 0)
            elif subject == "heat" and day < today:
                if what not in hot:
                    hot[what] = highs(heat.CITY[what], today)
                if day in hot[what].index:
                    known[x["id"]] = int(hot[what][day] > x["over"])
            elif subject == "markets" and day < today:
                c = prices(what.lower())
                after = c.index[c.index > day]
                if len(after) and day in c.index:
                    known[x["id"]] = int(abs(c[after[0]] / c[day] - 1) > PRICES[what.lower()])
        except Exception as e:
            print(x["id"], "no answer yet:", type(e).__name__, flush=True)
    return known


# ---- the score

def score(rows):
    """rows: (chance, usual, happened)"""
    a = np.array(rows, float).reshape(-1, 3)
    if not len(a):
        return {"done": 0, "bins": []}
    k = np.minimum((a[:, 0] * BINS).astype(int), BINS - 1)
    miss = lambda c: float(((a[:, c] - a[:, 2]) ** 2).mean())
    ours, usual = miss(0), miss(1)
    return {"done": len(a), "miss": round(ours, 4), "usual": round(usual, 4), "better": round(1 - ours / usual, 3) if usual else None, "bins": [[round(float(a[k == b, 0].mean()), 3), round(float(a[k == b, 2].mean()), 3), int((k == b).sum())] for b in range(BINS) if (k == b).any()]}


def summary(book, known, world=None):
    by = lambda keep: score([(x["chance"], x["usual"], known[x["id"]]) for x in book if x["id"] in known and keep(x)])
    subjects = [{"id": s, "name": NAMES[s], "said": sum(x["subject"] == s for x in book), **by(lambda x, s=s: x["subject"] == s)} for s in ("rain", "heat", "markets")]
    if world and world.get("bins"):
        subjects.append({"id": "world", "name": NAMES["world"], "said": world["said"], "done": world["done"], "miss": world["ours"], "usual": None, "better": None, "bins": world["bins"]})
    return {"at": now(), "since": book[0]["at"][:10] if book else None, "said": len(book), "whole": broken(book) is None, "print": book[-1]["print"] if book else None, "all": by(lambda x: True), "subjects": subjects,
            "last": [{"ask": x["ask"], "chance": x["chance"], "yes": known.get(x["id"])} for x in book[-60:][::-1]][:12]}


def chart(s):
    """One dot for each tenth of the scale. On the line is perfect."""
    dots = "".join(f'<circle cx="{40 + 320 * p:.1f}" cy="{360 - 320 * y:.1f}" r="{min(22, 3 + n ** .5):.1f}" fill="#777" fill-opacity=".55"/>' for p, y, n in s["all"]["bins"])
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 400" width="400" font-family="system-ui,sans-serif" font-size="12" fill="#888"><path d="M40 40V360H360" fill="none" stroke="#888"/><path d="M40 360L360 40" stroke="#888" stroke-dasharray="4 5"/>{dots}<text x="200" y="388" text-anchor="middle">What it said</text><text transform="translate(18 200)rotate(-90)" text-anchor="middle">What happened</text></svg>\n'


def page(s):
    a, pct = s["all"], lambda v: "too early" if v is None else f"{v:+.0%}"
    rows = "\n".join(f"| {x['name']} | {x['said']} | {x['done']} | {pct(x['better']) if x['done'] >= 30 else 'too early'} |" for x in s["subjects"] if x["id"] != "world")
    said = "\n".join(f"| {x['ask']} | {x['chance']:.0%} | {'waiting' if x['yes'] is None else 'yes' if x['yes'] else 'no'} |" for x in s["last"])
    return f"""# Skud's track record

Predictions written down the evening before, then scored. {s['said']} so far since {s['since'] or 'today'}, {a['done']} answered.

![Of the times it said 70%, how often did it happen? On the dashed line is perfect.](track.svg)

| | Predicted | Answered | Better than knowing only the past |
|---|---|---|---|
{rows}

"Better" compares the average squared miss with that of somebody who only knows how often it usually happens. Below 0 is worse. Fewer than 30 answers say nothing.

| Newest | Chance | Happened |
|---|---|---|
{said}

**Can it be checked?** Every line of [track.jsonl](track.jsonl) holds a fingerprint of the line before it, so no prediction can be changed or taken out later without breaking all that follow, and the history of this branch shows when each one arrived. The newest is `{s['print'] or 'none yet'}`. `python -m lab.track check` goes through all of them. The rules are in [lab/track.py](https://github.com/SmaranKudapa/skud/blob/main/lab/track.py).
"""


def main(t=None):
    from . import timing as T
    t = t or datetime.now(timezone.utc)
    today, kept = pd.Timestamp(t.date()), {}

    def prices(s):
        if s not in kept:
            kept[s] = T.tiingo(s, os.environ["TIINGO_KEY"].strip(), str((today - 1100 * DAY).date()))
        return kept[s]
    book, known = read(), json.loads(KNOWN.read_text(encoding="utf-8")) if KNOWN.exists() else {}
    if (k := broken(book)) is not None:
        raise SystemExit(f"The chain is broken at line {k + 1}. Nothing is added.")
    known = answer(book, known, today, prices)
    n = len(book)
    book = add(book, predict(book, t, prices))
    if len(book) > n or not BOOK.exists():
        with BOOK.open("a", encoding="utf-8") as f:
            f.write("".join(json.dumps(x, separators=(",", ":"), ensure_ascii=False) + "\n" for x in book[n:]))
    KNOWN.write_text(json.dumps(known, separators=(",", ":"), sort_keys=True), encoding="utf-8")
    club = ROOT / "site" / "club.json"
    s = summary(book, known, (json.loads(club.read_text(encoding="utf-8")) if club.exists() else {}).get("closer"))
    SHOWN.write_text(json.dumps(s, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    CHART.write_text(chart(s), encoding="utf-8")
    PAGE.write_text(page(s), encoding="utf-8")
    print(len(book) - n, "new predictions,", len(known), "answered")


if __name__ == "__main__":
    if sys.argv[1:] == ["check"]:
        b = read()
        k = broken(b)
        print(len(b), "predictions,", "the chain is whole" if k is None else f"broken at line {k + 1}")
        sys.exit(k is not None)
    main()
