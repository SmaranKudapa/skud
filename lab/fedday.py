"""Do stocks rise in the day before the American central bank says what it will do?

Written down on 26 December 2026, before any of this was run. Nothing below may be changed after seeing a result.

Why it might work   Eight times a year the Fed announces its interest rate, on days known long before. Lucca and Moench, "The Pre-FOMC Announcement Drift" (Journal of Finance, 2015): from September 1994 to March 2011 the S&P 500 made 0.49% on average
                    in the 24 hours before, most of what stocks earned in those years. Many people don't dare to hold stocks into such news and sell to somebody who is paid for waiting with them.
Why it might not    It has been public since 2011. Kurov, Wolfe and Gilbert, "The Disappearing Pre-FOMC Announcement Drift" (2021), find it gone after 2015. Knox and Vissing-Jorgensen of the Fed (paper 2026-023) still count about 0.16%
                    from April 2011 to 2023, too little to be sure of, and say that 2008 and 2009 made much of the average. Quantseeker (February 2025) finds it flat from 2016 to 2019 and back since. The first study overlaps with our years up to 2011.
Not the same as     auctions.py, longer.py and monthend.py, which follow forced trading in bonds. Nobody is forced here: it is pay for a risk.
Trade               Buy SPY at the last close before the day of the announcement, sell at the close of that day: one day, eight times a year. The study stops at 2 pm, before the news. We only use closing prices, so the two hours after the news are in it.
Which meetings      Only the planned ones, by the Fed's own calendar: called "Meeting", and not marked unscheduled, cancelled, a conference call or a vote in writing. The announcement is on the last day of a meeting,
                    and two meetings on neighbouring days are one.
                    Every year must have eight, and 2020 seven, or the test refuses to run. Idle money earns what short government bills pay.
Costs               0.05% each way.
Checks              costs (double), luck (each day moved by up to 10 days at random, with the bar in ranked.py), SPY, eras. 2003 to 2022.
Hidden years        2023 on, opened once and only on a pass: p <= 1% and the SPY rule again. They hold only about 32 meetings, so even a real effect can miss that.
Also shown          The day before that one, and the day after the announcement.
Could it pass?      Asked beforehand (power.py): at 0.3% a meeting, 61 times in 100 in the research years. At 0.2%, 22.

Dates: federalreserve.gov. Prices: Tiingo, never saved. Bill rates: US Treasury.
"""
import html
import os
import re
import urllib.parse
import urllib.request

import pandas as pd

from skud import bills

from . import clock as C, ranked, timing as T
from .hub import WHO
from .insiders import publish

START, REACH, COST, LATE, FIRST = "2003-01-02", 10, .0005, .01, 2003
PAST = "https://www.federalreserve.gov/monetarypolicy/fomc_historical_year.htm"
NOW = "https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm"
MONTHS = {m: k + 1 for k, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split())}


def read(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=WHO), timeout=60) as r:
        return r.read().decode("utf-8", "replace")


def last_day(year, month, days):
    """("April/May", "30-1") -> 1 May. The last day of a meeting, or None if the text says it wasn't a planned one."""
    if re.search(r"[A-Za-z(]", days):
        return None
    names, numbers = re.findall(r"[A-Za-z]+", month), re.findall(r"\d+", days)
    return pd.Timestamp(year, MONTHS[names[-1][:3].lower()], int(numbers[-1])) if names and numbers else None


def old(page):
    """Planned meetings on a page of one finished year: "April 30-May 1 Meeting - 2013", or "April/May 30-1 Meeting - 2013"."""
    out = []
    for text, year in re.findall(r"<h\d[^>]*>\s*([^<]*?)\s+Meeting\s*-\s*(\d{4})\s*</h\d>", html.unescape(page)):
        m = re.fullmatch(r"([A-Za-z/]+)\s+(\d+)(?:\s*-\s*(?:([A-Z][a-z]+)\s+)?(\d+))?", text)
        if m:
            out.append(last_day(int(year), m[3] or m[1], m[4] or m[2]))
    return out


def new(page):
    """Planned meetings on the page with the calendar of recent years, by blocks of one year each."""
    out, parts = [], re.split(r"(\d{4}) FOMC Meetings", html.unescape(page))
    for year, block in zip(parts[1::2], parts[2::2]):
        for month, days in re.findall(r'fomc-meeting__month[^>]*>\s*(?:<strong>)?([^<]+)<.*?fomc-meeting__date[^>]*>([^<]+)<', block, re.S):
            out.append(last_day(int(year), month, days.strip().rstrip("*")))
    return [x for x in out if x is not None]


def meetings(get=read):
    """The announcement days of all planned meetings since 2003."""
    index = get(PAST)
    links = {int(y): urllib.parse.urljoin(PAST, u) for u, y in re.findall(r'href="([^"]*fomchistorical(\d{4})\.htm)"', index)}
    at = new(get(NOW))
    for y in sorted(links):
        if y >= FIRST:
            at += old(get(links[y]))
    at = sorted(set(at))
    return [d for d, after in zip(at, at[1:] + [None]) if after is None or (after - d).days > 1]          # two days in a row are one meeting (September 2003)


def sound(at, until):
    """Refuses a list with holes in it."""
    n = pd.Series(1, pd.DatetimeIndex(at)).groupby(lambda d: d.year).sum()
    wrong = {y: int(n.get(y, 0)) for y in range(FIRST, until + 1) if n.get(y, 0) != (7 if y == 2020 else 8)}
    if wrong:
        raise SystemExit(f"Not the number of meetings there should be: {wrong}")
    return at


def main():
    key, rates, need = os.environ["TIINGO_KEY"].strip(), bills.rates(), ranked.bar("fedday")
    spy = T.tiingo("spy", key, "2002-06-01")
    at, held = sound(meetings(), spy.index[-1].year), spy.to_frame("spy")
    show = {"day": C.window(spy.index, at, 0, 0, "spy"), "before": C.window(spy.index, at, -1, -1, "spy"), "after": C.window(spy.index, at, 1, 1, "spy")}
    publish("fedday", "The day the Fed speaks", ["Into the announcement", "The day before that", "The day after"], "What SPY did that day, compared with usual",
            lambda o: {**C.judge(show["day"], held, spy, START, REACH, o, cost=COST, cash=rates, late=LATE, need=need), "unit": "meetings", "levels": {k: C.seen(p, held, START) for k, p in show.items()}})


if __name__ == "__main__":
    main()
