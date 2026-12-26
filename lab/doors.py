"""How many favourites could be bought in political questions, old and new? Counts only: no winners, no prices of single bets. Saves nothing."""
import random
import time

import pandas as pd

from . import bets as B, club, favourites as F


def count(name, f):
    print("LOOK COUNT", name, "filled", len(f), "average price", round(float(f.paid.mean()), 3), "last days", f.closed.dt.date.nunique(), "most on one day", f.closed.dt.date.value_counts().head(3).to_dict(),
          "months", f["at"].dt.strftime("%Y").value_counts().sort_index().to_dict(), "side", f.side.value_counts().to_dict(), "kinds", f.ticker.str.split("-").str[0].value_counts().head(20).to_dict(), flush=True)


def main():
    s = F.political()
    c = B.prepare()
    m = c.execute(f"SELECT ticker, event_ticker AS event, series, title, open_time, close_time FROM '{B.MARKETS}'").df()
    m = m[m.series.isin(s) & ~m.title.str.contains(F.WORDS, case=False)]
    d = F.bets(c, m)
    count("archive before July 2025", d[d["at"] < B.SPLIT])
    print("LOOK hidden months, how many", int((d["at"] >= B.SPLIT).sum()))
    big = {x["ticker"] for x in club.ask("series?include_volume=true")["series"] if float(x.get("volume_fp") or x.get("volume") or 0) >= 1000} & s
    print("LOOK series", len(s), "with trading", len(big), flush=True)
    t = time.time()
    ms = F.fetch(big or s)
    print("LOOK new answers", len(ms), "questions", len({x["event_ticker"] for x in ms}), round(time.time() - t), "seconds", flush=True)
    early = [x for x in ms if x.get("can_close_early") and pd.Timestamp(x["close_time"]) < pd.Timestamp(x["latest_expiration_time"]) - pd.Timedelta(days=30)]
    print("LOOK ended more than a month before the latest day", len(early))
    for x in random.Random(1).sample(early, min(12, len(early))) + random.Random(2).sample(ms, min(8, len(ms))):
        print("LOOK dates", x["ticker"], {k: (x.get(k) or "")[:10] for k in ("open_time", "close_time", "expected_expiration_time", "latest_expiration_time", "settlement_ts")}, x.get("title", "")[:80])
    ms = [x for x in ms if not pd.Series([x.get("title") or ""]).str.contains(F.WORDS, case=False)[0]]
    ev = sorted({x["event_ticker"] for x in ms})
    pick = set(random.Random(3).sample(ev, min(500, len(ev))))
    part = [x for x in ms if x["event_ticker"] in pick]
    t = time.time()
    a, b = F.trades(part)
    B.MARKETS, B.HOURS = a, b
    c = B.db()
    m = c.execute(f"SELECT ticker, event_ticker AS event, open_time, close_time FROM '{a}'").df()
    print("LOOK sample", len(pick), "of", len(ev), round(time.time() - t), "seconds")
    count("new months, sample", F.bets(c, m, F.START, F.END))


if __name__ == "__main__":
    main()
