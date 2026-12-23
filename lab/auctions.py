"""Do government bonds bounce after the government has sold a big batch of new ones?

Written down on 23 December 2026, before any of this was run. Nothing below may be changed after seeing a result.

Why it might work   Banks must buy new government debt at auction, so they sell bonds beforehand to make room. Studies found prices dip before
                    auctions and recover within days, although the dates are public.
Why it might not    The effect is small, and in recent work it is mostly over within hours.
Signal              An auction of 10-year or 30-year government debt, about two a month. Dates are announced a week ahead.
Trade               Buy TLT, a fund of long government bonds, at the close of auction day. Hold 5 trading days. Costs 0.1% each way.
Checks              costs, luck (each spell moved by up to 10 days at random, p <= 1%), SPY, eras. 2003 to 2022.
Hidden years        2023 on, opened once and only on a pass: p <= 5% and the SPY rule again.
Also shown          The five days up to and including the auction.

Auctions: US Treasury, Fiscal Data. Prices: Tiingo, never saved.
"""
import os
import re
import urllib.parse

import pandas as pd

from . import clock as C, timing as T
from .attention import patient
from .insiders import publish

START, REACH = "2003-01-02", 10


def auctions():
    q = {"fields": "security_type,security_term,auction_date", "filter": "security_type:in:(Note,Bond),auction_date:gte:2003-01-01", "sort": "auction_date", "page[size]": 5000}
    got = patient("https://api.fiscaldata.treasury.gov/services/api/fiscal_service/v1/accounting/od/auctions_query?" + urllib.parse.urlencode(q))["data"]
    return sorted({pd.Timestamp(a["auction_date"]) for a in got if long(a["security_term"])})


def long(term):
    """10-year and 30-year debt, new or topped up ("9-Year 10-Month")."""
    m = re.match(r"(\d+)-Year(?: (\d+)-Month)?$", term)
    return bool(m) and round(int(m[1]) + int(m[2] or 0) / 12) in (10, 30)


def main():
    key, at = os.environ["TIINGO_KEY"].strip(), auctions()
    tlt, spy = T.tiingo("tlt", key, "2002-01-01").to_frame("tlt"), T.tiingo("spy", key, "2002-01-01")
    print(len(at), "auctions,", at[0].date(), "to", at[-1].date())
    after, before = C.window(tlt.index, at, 1, 5, "tlt"), C.window(tlt.index, at, -4, 0, "tlt")
    publish("auctions", "Government debt auctions", ["Before the auction", "After it"], "What long government bonds did, compared with usual",
            lambda o: {**C.judge(after, tlt, spy, START, REACH, o), "unit": "spells", "levels": {"before": C.seen(before, tlt, START), "after": C.seen(after, tlt, START)}})


if __name__ == "__main__":
    main()
