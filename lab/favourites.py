"""Prediction markets: in political questions, is the likelier answer too cheap?

Written down on 26 December 2026, before any of this was run. Only the number of bets that could be filled was counted beforehand, never who won. Nothing below may be changed after seeing a result.

Question            Everything Kalshi files under politics and elections, except what somebody will say (tested in words.py and mentions.py).
Research            "Decomposing Crowd Wisdom" (arXiv 2602.19520, 2026) finds political prices pressed towards 50 cents from half a day to more than a month before the end: slopes of 1.5 to 1.8 where 1 is fair. A 70 cent answer a week out came
                    true about 83% of the time. On Polymarket the slope is 1.45. A second count (Tailor, github.com/hrishi-tailor/prediction-market-calibration, 2026), one voice per answer, finds politics the most biased subject on Kalshi, at 1.28.
Why it might be missed   Supporters of both sides bet with their hearts, and holding a 75 cent answer for weeks ties up money for a small gain.
Why it might not    The first study counts trades, so a few huge elections weigh most, and it measures time to an end that nobody knew beforehand. Here each question counts once and only what was known is used. Tailor finds that buying favourites on
                    Kalshi in general gains nothing after costs, and habits.py found little.
Careful             The old months are the ones the studies looked at. The new months (February to December 2026) are mostly not, so they must hold up alone, as in later.py.
Chance              Odds of the last price to the power of 1.45, the figure from the OTHER market place. It is not fitted to anything here.
Moments             17:00 UTC three days after a question opens, then on the first of every month while betting is open.
Bet                 5 cents too cheap after fees, limit leaving 2: with this slope no answer can ever look more than about 7 cents too cheap, so the usual 8 would never bet. In practice that buys answers at about 67 to 91 cents, yes or no alike.
                    One bet per question, filled within a day at a price somebody paid. If nobody sold at that price, it may try again at the next moment.
Left out            Questions whose title names a deadline after the data end. They are only in the data if they ended early, which gives away the answer.
New months          Every second question, drawn by a fixed code from its name, because asking for all takes longer than GitHub allows. The other half stays unseen, for checking a pass.
Luck                Races decided on one night win and lose together, so the check by day counts, not only the one by bet. bets.judge takes the worse of the two.
Everything else     Prices, fees, checks and hidden months as in bets.py and later.py. Private as in later.py.
"""
import json
import re
import tempfile
import zlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from . import bets as B, club, heat
from .later import END, START, USED, hours, pages, verdict

SLOPE, EDGE, KEEP, HOURS_BACK, WAIT = 1.45, .05, .02, 48, 24
ARCHIVE_END = pd.Timestamp("2026-01-29", tz="UTC")
DEADLINE = re.compile(r"\b(?:before|by|until|through|during|in|end of|of)\s+(?:([A-Z][a-z]{2})[a-z]*\.?\s*(\d{1,2})?,?\s*)?(20\d\d)\b(?!\s+[A-Za-z])")
WORDS = r"\bsay\b|\bsays\b|\bsaid\b|mention"


def deadline(title):
    """The last day a title such as 'before Jan 1, 2027' or 'in 2026?' leaves for an answer, or None. 'The 2026 primary' names an election, not a deadline."""
    out = []
    for month, day, year in DEADLINE.findall(title or ""):
        try:
            first = pd.Timestamp(f"{day or 1} {month or 'Jan'} {year}", tz="UTC")
        except ValueError:
            continue
        out.append(first if day else first + (pd.offsets.MonthEnd(1) if month else pd.offsets.YearEnd(1)))
    return max(out, default=None)


def usable(title, end):
    d = deadline(title)
    return not re.search(WORDS, title or "", re.I) and (d is None or d <= end)


def half(event):
    return zlib.crc32(event.encode()) % 2 == 0


def political():
    """Series that Kalshi files under politics or elections, under their old names too, and those with any real trading."""
    s = {x["ticker"]: float(x.get("volume_fp") or x.get("volume") or 0) for x in club.ask("series?include_volume=true")["series"] if x.get("category") in ("Politics", "Elections") and "MENTION" not in x["ticker"]}
    return set(s) | {x[2:] for x in s if x.startswith("KX")}, {x for x, v in s.items() if v >= 1000}


def stretched(seen, slope=SLOPE):
    """The chance, if prices of political questions are pressed towards 50 cents."""
    x = np.asarray(seen, float)
    return 1 / (1 + ((1 - x) / x) ** slope)


def looks(opened, closed, first=None, last=None):
    """17:00 UTC three days after a question opened, then on the first of every month, for as long as betting was open."""
    day = opened.normalize()
    at = [day + pd.Timedelta(days=3)] + list(pd.date_range(day + pd.Timedelta(days=4), max(closed, day + pd.Timedelta(days=4)), freq="MS"))
    return [t for t in (d + pd.Timedelta(hours=17) for d in at) if t < closed and (first is None or t >= first) and (last is None or t < last)]


def wanted(seen):
    """seen: ticker, event, at, seen. One bet per question and look: the answer that looks cheapest."""
    d = seen[(seen.seen >= .05) & (seen.seen <= .95)].copy()
    d["chance"] = stretched(d.seen)
    yes, no = d.chance - d.seen - B.fee(d.seen), d.seen - d.chance - B.fee(d.seen)
    d["side"], d["edge"] = np.where(yes >= no, "yes", "no"), np.maximum(yes, no)
    fair = np.where(d.side == "yes", d.chance, 1 - d.chance)
    d["limit"] = fair - B.fee(fair) - KEEP
    return d[d.edge >= EDGE].sort_values(["at", "edge", "ticker"], ascending=[True, False, True]).drop_duplicates(["event", "at"])


def bets(c, m, first=None, last=None):
    """m: ticker, event, open_time, close_time. The first bet of each question that somebody filled."""
    rows = [(t, e, at) for t, e, o, z in m[["ticker", "event", "open_time", "close_time"]].itertuples(index=False) for at in looks(o, z, first, last)]
    t = pd.DataFrame(rows, columns=["ticker", "event", "at"])
    d = B.fill(c, wanted(t.merge(B.last_price(c, t, HOURS_BACK), on=["ticker", "at"])), WAIT)
    return d.sort_values("at").drop_duplicates("event")


def fetch(series):
    """Answers settled since the archive ended."""
    def ask(s):
        return [m for p in ("historical/markets?", "markets?status=settled&") for m in pages(f"{p}series_ticker={s}", "markets")
                if m.get("result") in ("yes", "no") and START <= pd.Timestamp(m["close_time"]) < END and float(m.get("volume_fp") or 0) >= 20]
    with ThreadPoolExecutor(5) as pool:
        return list({m["ticker"]: m for got in pool.map(ask, sorted(series)) for m in got}.values())


def trades(ms):
    """Their trades around each look, no others. Written to a folder that is thrown away."""
    moved = pd.Timestamp(json.loads(heat.get(f"{club.API}/historical/cutoff"))["trades_created_ts"])

    def ask(w):
        t, a, b = w
        where = (["historical/trades"] if a < moved else []) + (["markets/trades"] if b >= moved else [])
        return [{k: x.get(k) for k in USED} for p in where for x in pages(f"{p}?ticker={t}&min_ts={int(a.timestamp())}&max_ts={int(b.timestamp())}", "trades")]
    want = [(m["ticker"], at - pd.Timedelta(hours=HOURS_BACK), at + pd.Timedelta(hours=WAIT)) for m in ms for at in looks(pd.Timestamp(m["open_time"]), pd.Timestamp(m["close_time"]), START, END)]
    print("looks to fetch", len(want), flush=True)
    with ThreadPoolExecutor(5) as pool:
        got = [x for g in pool.map(ask, want) for x in g]
    where = Path(tempfile.mkdtemp())
    stamp = lambda k: pd.to_datetime([m[k] for m in ms], utc=True, format="ISO8601")
    pd.DataFrame({"ticker": [m["ticker"] for m in ms], "event_ticker": [m["event_ticker"] for m in ms], "series": [m["ticker"].split("-")[0] for m in ms], "title": [m.get("title") or "" for m in ms],
                  "yes_sub_title": [m.get("yes_sub_title") or "" for m in ms], "result": [m["result"] for m in ms], "open_time": stamp("open_time"), "close_time": stamp("close_time"),
                  "volume": [float(m["volume_fp"]) for m in ms]}).to_parquet(where / "markets.parquet")
    hours(got).to_parquet(where / "hours.parquet")
    return where / "markets.parquet", where / "hours.parquet"


def main():
    every, traded = political()
    c = B.prepare()
    m = c.execute(f"SELECT ticker, event_ticker AS event, series, title, open_time, close_time FROM '{B.MARKETS}'").df()
    m = m[m.series.isin(every)]
    old = bets(c, m[[usable(t, ARCHIVE_END) for t in m.title]])
    print("CHECK old months:", len(m), "answers,", int((old["at"] < B.SPLIT).sum()), "research bets", flush=True)
    ms = fetch(traded)
    mine = [x for x in ms if half(x["event_ticker"]) and usable(x.get("title"), END)]
    print("CHECK new months:", len(ms), "answers,", len(mine), "of them used,", len({x["event_ticker"] for x in mine}), "questions", flush=True)
    was = B.MARKETS, B.HOURS
    B.MARKETS, B.HOURS = trades(mine)
    try:
        c = B.db()
        new = bets(c, c.execute(f"SELECT ticker, event_ticker AS event, open_time, close_time FROM '{B.MARKETS}'").df(), START, END)
    finally:
        B.MARKETS, B.HOURS = was
    print("CHECK new bets", len(new), "| last days", new.closed.dt.date.nunique(), "| on no", int((new.side == "no").sum()), flush=True)
    verdict("favourites", "The likelier answer in politics", old, new)


if __name__ == "__main__":
    main()
