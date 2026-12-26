"""How many favourites could be bought in political questions, and in questions whose end is far away? Counts only: no winners, no prices of bets. And the published history of some numbers. Saves nothing."""
import numpy as np
import pandas as pd

from . import airports, bets as B, club, heat
from .later import pages
from .mortgages import series


def numbers():
    for s in "KXCHIPBURRITO KXMCDSBIGMAC KXAZDATACENTERS KXOILRIGS KXTSAD KXTSAXMASPEAKDAY KXAHEMOM".split():
        try:
            m = pages(f"historical/markets?series_ticker={s}", "markets") + pages(f"markets?status=settled&series_ticker={s}", "markets")
            v = {q["event_ticker"]: (q["close_time"][:10], q.get("expiration_value")) for q in m}
            print("LOOK VALUES", s, sorted(v.items(), key=lambda x: x[1])[-14:], flush=True)
        except Exception as e:
            print("LOOK VALUES", s, repr(e)[:200], flush=True)
    try:
        t = pd.concat([airports.read(heat.get(f"https://www.tsa.gov/travel/passenger-volumes/{y}")) for y in (2022, 2023, 2024, 2025)] + [airports.read(heat.get("https://www.tsa.gov/travel/passenger-volumes"))])
        t = t[~t.index.duplicated()].sort_index()
        for y in range(2022, 2027):
            print("LOOK TSA", y, [(d.strftime("%a%d"), int(v / 1000)) for d, v in t[f"{y}-12-08":f"{y + 1}-01-04"].items()], flush=True)
    except Exception as e:
        print("LOOK TSA", repr(e)[:200], flush=True)
    for n in ("CES0500000003", "ICSA", "ICNSA"):
        try:
            x = series(n)
            print("LOOK FRED", n, [(str(d.date()), v) for d, v in x.tail(110 if n != "CES0500000003" else 40).items()], flush=True)
        except Exception as e:
            print("LOOK FRED", n, repr(e)[:200], flush=True)


def date(t):
    try:
        return heat.when(t)
    except ValueError:                                                                          # a district such as 25EFD45, not a date
        return pd.NaT


def favourites():
    kinds = {}
    for x in club.ask("series")["series"]:
        kinds[x["ticker"]] = x.get("category")
    c = B.prepare()
    d = B.daily_look(c)
    m = c.execute(f"SELECT ticker, series, title, open_time, close_time FROM '{B.MARKETS}'").df()
    d = d.merge(m, on="ticker")
    k = lambda s: kinds.get(s) or kinds.get("KX" + s) or "unknown"
    d["kind"] = d.series.map({s: k(s) for s in d.series.unique()})
    print("LOOK kinds of question", d.drop_duplicates("event").kind.value_counts().to_dict())
    print("LOOK unknown", d[d.kind == "unknown"].drop_duplicates("event").series.value_counts().head(60).to_dict())
    d = d[(d["at"] < B.SPLIT) & (d["at"] >= d.open_time + pd.Timedelta(days=1))]
    fair = 1 / (1 + ((1 - d.seen) / d.seen) ** 1.45)
    d["chance"] = fair
    d["ends"] = d.ticker.map({t: date(t) for t in d.ticker.unique()}).astype("datetime64[ns]").dt.tz_localize("UTC")
    d["left"] = (d.ends - d["at"]).dt.total_seconds() / 86400
    yes, no = d.chance - d.seen - B.fee(d.seen), d.seen - d.chance - B.fee(d.seen)
    d["side"], d["edge"] = np.where(yes >= no, "yes", "no"), np.maximum(yes, no)
    p = np.where(d.side == "yes", d.chance, 1 - d.chance)
    d["limit"] = p - B.fee(p) - .02
    d = d[(d.edge >= .05) & ~d.title.str.contains(r"\bsay\b|mention", case=False)]
    pol = d[d.kind.isin(["Politics", "Elections"])]
    far = d[~d.kind.isin(["Politics", "Elections"]) & (d.left >= 14)]
    for name, x in (("politics", pol), ("politics, 2 days or more left", pol[pol.left >= 2]), ("politics, no date in the name", pol[pol.left.isna()]), ("others, 14 days or more", far), ("others, 30 days or more", far[far.left >= 30])):
        x = x.sort_values(["at", "edge"], ascending=[True, False]).drop_duplicates("event")
        f = B.fill(c, x[["ticker", "event", "side", "at", "limit"]], 24)
        print("LOOK COUNT", name, "wanted", len(x), "filled", len(f), "average price", round(float(f.paid.mean()), 3), "different last days", f.closed.dt.date.nunique(), "most on one day", f.closed.dt.date.value_counts().head(3).to_dict(),
              "years", f["at"].dt.year.value_counts().sort_index().to_dict(), "side", f.side.value_counts().to_dict(), "kinds", x[x.event.isin(f.event)].kind.value_counts().head(8).to_dict(), "series", x[x.event.isin(f.event)].series.value_counts().head(15).to_dict(), flush=True)


def main():
    favourites()


if __name__ == "__main__":
    main()
