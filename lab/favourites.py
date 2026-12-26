"""DRAFT"""
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from . import bets as B, club, heat
from .later import END, START, USED, hours, pages, verdict

SLOPE, EDGE, KEEP, HOURS_BACK, WAIT = 1.45, .05, .02, 48, 24
WORDS = r"\bsay\b|\bsays\b|\bsaid\b|mention"


def political():
    """Series that Kalshi files under politics or elections, under their old names too."""
    s = {x["ticker"] for x in club.ask("series")["series"] if x.get("category") in ("Politics", "Elections") and "MENTION" not in x["ticker"]}
    return s | {x[2:] for x in s if x.startswith("KX")}


def stretched(seen, slope=SLOPE):
    """The chance, if prices of political questions are pressed towards 50 cents."""
    x = np.asarray(seen, float)
    return 1 / (1 + ((1 - x) / x) ** slope)


def looks(opened, closed, first=None, last=None):
    """17:00 UTC three days after a question opened, then on the first of every month, for as long as betting was open."""
    day = opened.normalize()
    all_ = [day + pd.Timedelta(days=3)] + list(pd.date_range(day + pd.Timedelta(days=4), max(closed, day + pd.Timedelta(days=4)), freq="MS"))
    all_ = [d + pd.Timedelta(hours=17) for d in all_]
    return [t for t in all_ if t < closed and (first is None or t >= first) and (last is None or t < last)]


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
    """Answers settled since the archive ended, and their trades around each look only. Written to a folder that is thrown away."""
    def ask(s):
        return [m for p in ("historical/markets?", "markets?status=settled&") for m in pages(f"{p}series_ticker={s}", "markets")
                if m.get("result") in ("yes", "no") and START <= pd.Timestamp(m["close_time"]) < END and float(m.get("volume_fp") or 0) >= 20]
    with ThreadPoolExecutor(4) as pool:
        ms = list({m["ticker"]: m for got in pool.map(ask, sorted(series)) for m in got}.values())
    return ms


def trades(ms):
    import json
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
