"""Government contractors that hire Washington insiders.

Written down on 25 December 2026, before any of this was run. Nothing below may be changed after seeing a result.

It worked for       Quiver Quantitative, in a tutorial with code (revolving_door_lobbying.py, October 2026): the ten contractors in the S&P 500 whose number of former officials among their lobbyists grew most made 410% from 2017 to
                    2026, against 192% for the average S&P 500 stock.
Careful             That was the best of six versions they tried on the same years, and they say themselves to treat it as an idea, not a strategy. Their prices for the data are a subscription. The source is free.
Why it might work   Former staff of Congress and agencies know how contracts are won. Hiring them costs money, so a company does it when something is at stake.
Data                Every quarterly lobbying report filed with the US House, as filed (disclosurespreview.house.gov): client, lobbyists, the public office each one held before, and the date of signature.
                    Contractors: the 3,000 biggest receivers of US contracts in the calendar year before (USAspending.gov).
Matching            Names, after cutting endings such as Inc. and Corp. They must be the same, or begin with the whole name if that has two words or more. Names of tickers: Alpaca's list, with a few old ones by hand.
                    Companies that are gone are often missing from that list and then can't be picked.
Score               At the end of each quarter: different lobbyists with a former public office on reports signed in the last two quarters, less the same for the two quarters before.
Trade               As they did: wait one more quarter, then hold the ten highest scores above zero among contractors on this year's list of 1,000 stocks, in equal parts, for a quarter.
Also shown          The same among all companies, and the ten contractors whose number fell most.
Everything else     As in ranked.py.
"""
import io
import json
import re
import urllib.request
import zipfile

import numpy as np
import pandas as pd

from skud import alpaca, big

from . import ranked

HOUSE = "https://disclosurespreview.house.gov/data/LD/{}_{}Quarter_XML.zip"
WHO = {"User-Agent": "Skud Research/1.0 (https://github.com/SmaranKudapa/skud)"}
OLD = {"UTX": "United Technologies", "RTN": "Raytheon", "HRS": "Harris", "LLL": "L3 Technologies", "CSRA": "CSRA", "FB": "Facebook", "TWTR": "Twitter", "ANTM": "Anthem", "ABC": "AmerisourceBergen", "ATVI": "Activision Blizzard"}
ENDINGS = {"INC", "INCORPORATED", "CORP", "CORPORATION", "COMPANY", "CO", "COMPANIES", "LTD", "LIMITED", "LLC", "PLC", "LP", "LLP", "NV", "SA", "HOLDINGS", "HOLDING", "GROUP", "COMMON", "STOCK", "CLASS", "A", "B", "C", "ORDINARY",
           "SHARES", "SHARE", "NEW", "THE", "AND", "INTERNATIONAL", "INTL", "DE"}
NONE = {"", "N/A", "NA", "NONE", "NO", "N", "NOT APPLICABLE", "0"}


def plain(name):
    """A company's name without its endings: "The Boeing Company" is BOEING."""
    s = re.split(r"\(| ON BEHALF | F/?K/?A | D/?B/?A | FORMERLY ", re.sub(r"\s+", " ", str(name or "").upper()) + " ")[0]
    w = re.sub(r"[^A-Z0-9 ]", " ", s.replace("'", "").replace(".", "").replace("&AMP;", " ")).split()
    if w and w[0] == "THE":
        w = w[1:]
    while len(w) > 1 and w[-1] in ENDINGS:
        w.pop()
    return " ".join(w)


def matcher(names):
    """names: {ticker: name}. Gives a function from any name to a ticker, or None."""
    own = {}
    for t, n in names.items():
        p = plain(n)
        if len(p) > 2:
            own.setdefault(p, t)

    def find(name):
        w = plain(name).split()
        for k in range(len(w), 0, -1):
            p = " ".join(w[:k])
            if p in own and (k == len(w) or k >= 2):
                return own[p]
        return None
    return find


def report(xml):
    """(client, day signed, {lobbyists who held a public office})."""
    one = lambda tag: (re.search(rf"<{tag}>([^<]*)</{tag}>", xml) or ["", ""])[1].strip()
    people = set()
    for block in re.findall(r"<lobbyist>(.*?)</lobbyist>", xml, re.S):
        get = lambda tag: (re.search(rf"<{tag}>([^<]*)</{tag}>", block) or ["", ""])[1].strip().upper()
        if get("coveredPosition").rstrip(".") not in NONE and get("lobbyistLastName"):
            people.add(get("lobbyistFirstName") + " " + get("lobbyistLastName"))
    return one("clientName"), pd.to_datetime(one("signedDate").split(" ")[0], errors="coerce", format="%m/%d/%Y"), people


def filings(first, last, find):
    """Rows of ticker, day, lobbyist for every report between two quarters."""
    rows = []
    for q in pd.period_range(first, last, freq="Q"):
        url = HOUSE.format(q.year, ("1st", "2nd", "3rd", "4th")[q.quarter - 1])
        with urllib.request.urlopen(urllib.request.Request(url, headers=WHO), timeout=600) as r:
            z = zipfile.ZipFile(io.BytesIO(r.read()))
        n = 0
        for f in z.namelist():
            if f.endswith(".xml"):
                client, day, people = report(z.read(f).decode("utf-8", "replace"))
                t = find(client.replace("&amp;", "&")) if people and not pd.isna(day) else None
                if t:
                    n += 1
                    rows += [(t, day, p) for p in people]
        print("CHECK", q, len(z.namelist()), "reports,", n, "matched", flush=True)
    return pd.DataFrame(rows, columns=["ticker", "day", "who"])


def scores(f, end):
    """Growth in connected lobbyists by the end of a quarter, from reports signed by then."""
    mid, start = end - pd.offsets.QuarterEnd(2), end - pd.offsets.QuarterEnd(4)
    count = lambda a, b: f[(f.day > a) & (f.day <= b)].groupby("ticker").who.nunique()
    return count(mid, end).sub(count(start, mid), fill_value=0)


def contractors(year, find):
    out = set()
    for page in range(1, 31):
        q = {"filters": {"time_period": [{"start_date": f"{year}-01-01", "end_date": f"{year}-12-31"}], "award_type_codes": ["A", "B", "C", "D"]}, "limit": 100, "page": page}
        with urllib.request.urlopen(urllib.request.Request("https://api.usaspending.gov/api/v2/search/spending_by_category/recipient/", json.dumps(q).encode(), {**WHO, "Content-Type": "application/json"}), timeout=180) as r:
            got = json.loads(r.read())["results"]
        out |= {find(g["name"]) for g in got}
        if len(got) < 100:
            break
    return out - {None}


def company_names():
    host, head = alpaca.sign_in(*alpaca.keys())
    base = "https://broker-api.sandbox.alpaca.markets/v1/assets" if "sandbox" in host else "https://paper-api.alpaca.markets/v2/assets"
    out = {}
    for state in ("inactive", "active"):
        out |= {a["symbol"]: a["name"] for a in alpaca.fetch(f"{base}?status={state}&asset_class=us_equity", head) if a.get("name")}
    return out | OLD


def maker(f, gov):
    """gov: {year: contractors in it}."""
    def make(years, y):
        c = years[y]["close"]
        a, b = ranked.span(c.index, y)
        out = {k: np.zeros(c.shape) for k in ("best", "all", "fell")}
        for q in pd.period_range(f"{y}Q1", f"{y}Q4", freq="Q"):
            end = (q - 2).end_time.normalize()                                                   # scored then, traded a quarter later
            s = scores(f, end).reindex(c.columns).dropna().sort_values(ascending=False, kind="stable")
            who = s[s.index.isin(gov[y - 1])]
            i = (c.index.to_period("Q") == q) & (np.arange(len(c)) >= a) & (np.arange(len(c)) < b)
            for k, p in (("best", who[who > 0].index[:10]), ("all", s[s > 0].index[:10]), ("fell", who[who < 0].index[::-1][:10])):
                if len(p):
                    out[k][np.ix_(i, c.columns.isin(p))] = 1 / len(p)
        return out
    return make


def main():
    names = company_names()
    years, _ = big.years()
    listed = {s for t in years.values() for s in t["close"].columns}
    find = matcher({t: n for t, n in names.items() if t in listed})
    print("CHECK names for", sum(t in names for t in listed), "of", len(listed), "stocks")
    last = pd.Period(big.today(), "Q") - 1
    f = filings("2015Q3", last, find)
    gov = {y: contractors(y, find) for y in range(min(years) - 1, max(years))}
    print("CHECK contractors by year", {y: len(v) for y, v in gov.items()})
    ranked.run("revolving", "Contractors hiring Washington insiders", {"best": "Contractors, more insiders", "all": "Any company, more insiders", "fell": "Contractors, fewer insiders"}, maker(f, gov))


if __name__ == "__main__":
    main()
