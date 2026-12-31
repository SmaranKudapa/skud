"""Paper bets on tomorrow's weather, at prices really on offer. Nothing is ever bought.

Started on 24 December 2026, because the same idea came close on four years of past questions (heat.py): +2 cents a question after fees on 2,388 bets,
1.7% likely to be luck, where 1% was needed. The rules are the ones tested. Every bet is written down and saved before the day it is about, and never
changed after, so what happens next can't have been fitted to anything.

Questions   Polymarket's "Highest temperature in ..." for US cities. Its documentation offers this data for research and automated systems.
Forecast    The government's blend from this afternoon, for the airport the question names, corrected by how far off it was over the last 365 days
            compared with what these questions settle on: the highest regular hourly reading.
Bet         Once per city and day, between 20:30 and midnight UTC the day before: the answer that looks most too cheap, if by 8 cents or more after fees.
            The price is what 20 questions would really have cost from the offers on the table, and must leave 5 cents.
Fees        Kalshi's 7% rule, which is more than Polymarket asks, so the two tests can be compared.

python -m lab.live   safe to run as often as you like
"""
import io
import json
import re
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from skud.store import ROOT, now

from .proof import behind, proof
from . import bets as B, heat
from .insiders import CACHE

BOOK, SHOWN = ROOT / "data" / "live-bets.json", ROOT / "site" / "bets.json"
CITY = {"nyc": "New York", "chicago": "Chicago", "miami": "Miami", "atlanta": "Atlanta", "dallas": "Dallas", "houston": "Houston", "austin": "Austin", "denver": "Denver", "los-angeles": "Los Angeles",
        "san-francisco": "San Francisco", "seattle": "Seattle"}
GAMMA, CLOB, SIZE = "https://gamma-api.polymarket.com", "https://clob.polymarket.com", 20


def slug(city, day):
    return f"highest-temperature-in-{city}-on-{day.strftime('%B').lower()}-{day.day}-{day.year}"


def event(city, day):
    got = json.loads(heat.get(f"{GAMMA}/events?slug={slug(city, day)}"))
    return got[0] if got else None


def hourly_high(station, first, last):
    """The highest regular hourly reading of each local day, rounded the way the questions do."""
    tz = {"KNYC": "New_York", "KLGA": "New_York", "KMIA": "New_York", "KATL": "New_York", "KORD": "Chicago", "KMDW": "Chicago", "KDAL": "Chicago", "KHOU": "Chicago", "KAUS": "Chicago", "KDEN": "Denver"}.get(station, "Los_Angeles")
    a, b = first, last + pd.Timedelta(days=1)
    t = heat.get(f"{heat.IEM}/cgi-bin/request/asos.py?station={station[1:]}&data=tmpf&year1={a.year}&month1={a.month}&day1={a.day}&year2={b.year}&month2={b.month}&day2={b.day}"
                 f"&tz=America/{tz}&format=onlycomma&latlon=no&missing=empty&trace=empty&report_type=3")
    d = pd.read_csv(io.StringIO(t))
    d["day"] = pd.to_datetime(d.valid.str[:10])
    d = d.dropna(subset=["tmpf"]).groupby("day").tmpf.agg(["max", "count"])
    return np.floor(d["max"][(d["count"] >= 20) & (d.index <= last)] + .5)


def forecast(station, today):
    """Evening forecasts of the last 13 months, the newest one included. Only the newest days are asked for again."""
    f = CACHE / f"evening-{station}.parquet"
    d = pd.read_parquet(f) if f.exists() else None
    start = today - pd.Timedelta(days=400) if d is None else d.runtime.max().tz_convert(None).normalize()
    for a in pd.date_range(start, today, freq="100D"):
        b = min(a + pd.Timedelta(days=100), today + pd.Timedelta(days=1))
        t = heat.get(f"{heat.IEM}/cgi-bin/request/mos.py?station={station}&model=NBS&sts={a:%Y-%m-%d}T00:00Z&ets={b:%Y-%m-%d}T00:00Z&format=csv")
        if "runtime" in t[:200]:
            x = pd.read_csv(io.StringIO(t), low_memory=False)
            x = x[x.runtime.str[11:13].isin(["18", "19"])].reindex(columns=["runtime", "ftime", "txn"]).dropna()
            x["runtime"], x["ftime"], x["txn"] = pd.to_datetime(x.runtime, utc=True), pd.to_datetime(x.ftime, utc=True), x.txn.astype(float)
            d = x if d is None else pd.concat([d, x]).drop_duplicates(["runtime", "ftime"], keep="last")
    CACHE.mkdir(exist_ok=True)
    d.to_parquet(f)
    return heat.highs(d)


def cost(asks, size=SIZE):
    """Average price of `size` questions from the offers on the table, or None if there aren't enough."""
    need, paid = size, 0.0
    for p, n in sorted((float(a["price"]), float(a["size"])) for a in asks):
        k = min(need, n)
        need, paid = need - k, paid + k * p
        if need <= 1e-9:
            return paid / size
    return None


def best(answers, chance):
    """answers: [{answer, yes: cost or None, no: cost or None}]. chance: {answer: of yes}. The same choice as in the test."""
    out = None
    for a in answers:
        for side in ("yes", "no"):
            p = a[side]
            fair = chance[a["answer"]] if side == "yes" else 1 - chance[a["answer"]]
            if p is None or not .05 <= p <= .95 or p > fair - B.fee(fair) - B.KEEP:
                continue
            edge = fair - p - B.fee(p)
            if edge >= B.EDGE and (out is None or edge > out["edge"]):
                out = {"answer": a["answer"], "side": side, "paid": round(p, 4), "chance": round(fair, 4), "edge": round(edge, 4)}
    return out


def decide(city, day, today):
    e = event(city, day)
    if not e:
        return None
    ms = [m for m in e["markets"] if m.get("acceptingOrders") and not m.get("closed")]
    st = re.findall(r"\((K[A-Z]{3})\)", " ".join(m.get("description") or "" for m in e["markets"][:1]))
    if len(ms) < 3 or not st:
        return None
    f = forecast(st[0], today)
    if day not in f.index:
        return None                                                                            # this afternoon's forecast isn't out yet
    h = hourly_high(st[0], today - pd.Timedelta(days=366), today - pd.Timedelta(days=1))
    miss = (h - f).dropna().to_numpy()
    if len(miss) < 120:
        return None
    answers, chance = [], {}
    for m in ms:
        name, (yes, no) = m["groupItemTitle"], json.loads(m["clobTokenIds"])
        lo, hi = heat.span(name)
        if np.isnan(lo):
            return None
        chance[name] = heat.chance(f[day], miss, lo, hi)
        answers.append({"answer": name, **{s: cost(json.loads(heat.get(f"{CLOB}/book?token_id={t}")).get("asks", [])) for s, t in (("yes", yes), ("no", no))}})
    pick = best(answers, chance)
    said = {"city": city, "day": str(day.date()), "station": st[0], "forecast": float(f[day]), "usual": round(float(np.median(miss)), 2), "days": len(miss), "written": now()}
    return said | (pick or {"answer": None})


def settle(book):
    for b in book:
        if b.get("answer") and b.get("won") is None:
            try:
                e = event(b["city"], pd.Timestamp(b["day"]))
            except Exception as x:                                                             # asked again next time
                print("settling", b["city"], type(x).__name__)
                continue
            m = next((m for m in e["markets"] if m["groupItemTitle"] == b["answer"]), None) if e else None
            if m and m.get("closed"):
                p = [float(x) for x in json.loads(m["outcomePrices"])]
                if max(p) == 1:
                    b["won"] = int((p[0] == 1) == (b["side"] == "yes"))
                    b["gain"] = round(b["won"] - b["paid"] - B.fee(b["paid"]), 4)


def summary(book, at=None):
    bets = [b for b in book if b.get("answer")]
    done = [b for b in bets if b.get("won") is not None]
    ahead = [b for b in bets if b.get("won") is None]
    rows = [((b.get("written") or b["day"])[:10], b["day"], b["paid"] + B.fee(b["paid"]), b.get("won")) for b in bets]
    return {"at": now(), "since": "2026-12-24", "looked": len(book), "bets": len(bets), "done": len(done), "won": sum(b["won"] for b in done), "gain": round(float(np.mean([b["gain"] for b in done])), 4) if done else None,
            "proof": proof(rows), "behind": behind(rows),
            "open": [{"city": CITY[b["city"]], "day": b["day"], "answer": b["answer"], "side": b["side"], "paid": b["paid"], "chance": b["chance"]} for b in ahead],
            "last": [{"city": CITY[b["city"]], "day": b["day"], "answer": b["answer"], "side": b["side"], "paid": b["paid"], "won": b["won"], "gain": b["gain"]} for b in done[-12:]][::-1]}


def main():
    t = datetime.now(timezone.utc)
    today = pd.Timestamp(t.date())
    book = json.loads(BOOK.read_text()) if BOOK.exists() else []
    settle(book)
    have = {(b["city"], b["day"]) for b in book}
    if (t.hour, t.minute) >= (20, 30):
        for city in CITY:
            day = today + pd.Timedelta(days=1)
            if (city, str(day.date())) not in have:
                try:
                    b = decide(city, day, today)
                except Exception as e:                                                         # one city's trouble must not stop the others
                    print(city, repr(e)[:200])
                    continue
                if b:
                    book.append(b)
                    print(b, flush=True)
    BOOK.write_text(json.dumps(book, separators=(",", ":")))
    SHOWN.write_text(json.dumps(summary(book), separators=(",", ":")))
    print(SHOWN.read_text()[:3000])


if __name__ == "__main__":
    main()
