"""Do funds whose published value lags behind the market tell a small owner early enough when to step aside?

Written down on 31 December 2026, before any of this was run on real prices. Nothing below may be changed after seeing a result.

Why it might work   A bond fund must publish a value every evening, though many of its bonds haven't traded for days or weeks. So today's value still holds old prices, and a fall or a rise goes on arriving over the next days. Whoever leaves at such a
                    value is paid too much, and those who stay pay for it. Choi, Kronlund and Oh, "Sitting Bucks" (Journal of Financial Economics, 2022, known to us from summaries): 4,551 US funds from 1998 to 2020, values very stale, returns foreseeable
                    over days and weeks, most of all in a crisis, and it costs those who stay about $1.2 billion a year. A thesis at Aalto (Pirttijarvi, 2021, read) on European funds from 2011 to 2020: in risky company bonds the last five days'
                    moves carry over into the next day with 0.18, 0.12, 0.04, 0.00 and 0.02 of their size, and a little beyond that.
Why it might not    We lose the first and largest of those days, because an order given after tonight's value gets tomorrow's. Funds may have become better at pricing, and holders may not go in and out as they like. A look at one risky fund from 1990 to 2010
                    (CXO Advisory, introduction only) found that six-month trends gave nothing over holding. That is a much slower rule, but it is a no.
Not the same as     The fund mill, which uses funds traded all day long, whose prices aren't stale. The same rule on such funds is shown here as the control.
Funds               Five Fidelity funds that hold what trades rarely, chosen from memory by what they hold and by age: SPHIX and FAGIX (risky company bonds), FFRHX (bank loans), FNMIX (bonds of poorer countries), FHIGX (tax-free bonds). A fifth of the money
                    each, and each is judged by its own values only. To our knowledge they take small amounts today. In the early years they wanted a few thousand dollars, so a $300 account could not have done this then.
A day's move        The change of the published value, without payouts, because these funds pay out monthly what they have earned day by day. Only a payout above 1% of the value lowers it, so only that one is added back.
Signal              The move over the last 10 trading days (as far as the thesis looked), next to its usual size: the standard deviation of daily moves in the last 250 trading days times the square root of 10.
Trade               Sell when the 10-day move is a fall larger than the usual size. Buy back when it is above zero. Seen in the evening, done at the NEXT day's value, so it counts from the day after that. Money that is out earns what short government
                    bills pay. The start is in the fund.
How soon again      Fidelity counts it against you if you sell within 30 days of buying, and until 18 December 2017 some of its funds took 1% from whoever sold within 90 days. So what was bought before that day is kept 91 days, and since then 31 days, for
                    all five. A signal to sell that comes earlier waits, and counts only if it is still there then.
The gain            What was made, payouts included (each spread over the days since the one before, as an owner earns it). Those funds charge nothing for buying and selling. We count the lab's 0.05% each way all the same.
Checks              costs (double), luck (the whole history of all five moved together by every possible stretch, compared with holding each fund as much as the rule did on average, with the shared bar in ranked.py), SPY, eras. 2002 to 2022.
Hidden years        2023 on, opened once and only on a pass: p <= 10% and the SPY rule again. The bar is wider because four years are few, and it comes on top of the first.
Also shown          Everything done one day later. Each fund alone. From 2009 on, the same rule on HYG, EMB and MUB, funds of the same kinds of bonds with a live price, next to the five in the same years. If those do as well, it was a trend and not stale
                    values.
Not blind           Following trends in risky bond funds has had its fans for decades, so the years before 2010 are no surprise to anybody. We have seen no figures for this rule or for these five funds.
Could it pass?      Asked beforehand, on made-up funds only, 25 histories for each strength. If values are as stale as in the thesis it passes all four checks 68 times in 100 (1.3% a year ahead), at four fifths of that 56, at two thirds 28, at half 12,
                    and never with nothing there. Ten days and one usual size were the first numbers tried there and were kept.

Prices: Tiingo, never saved. Bill rates: US Treasury.
"""
import json
import os
import time
import urllib.error
import urllib.request

import numpy as np
import pandas as pd

from skud import bills

from . import clock as C, ranked, timing as T
from .insiders import publish

FUNDS, LIVE = ["sphix", "fagix", "ffrhx", "fnmix", "fhigx"], ["hyg", "emb", "mub"]
START, LATER, FREE, COST, LATE = "2002-01-02", "2009-01-02", pd.Timestamp("2017-12-18"), .0005, .10
SPAN, USUAL, LEAST = 10, 250, 120
NAMES = {"main": "Five funds with stale values", "later": "One day later", "sphix": "Risky bonds", "fagix": "Risky bonds and some shares", "ffrhx": "Bank loans", "fnmix": "Poorer countries", "fhigx": "Tax-free bonds",
         "since": "The five since 2009", "live": "Funds with a live price since 2009"}


def split(raw):
    """raw: close, divCash, splitFactor by day. Returns the daily move of the value, and the daily gain of an owner."""
    c, paid, parts = raw.close.astype(float), raw.divCash.astype(float).fillna(0), raw.splitFactor.astype(float).fillna(1)
    before = c.shift()
    big = paid > .01 * before
    move = ((c * parts + paid.where(big, 0)) / before - 1).fillna(0)
    small, earned, last = (paid / before).where(~big, 0).fillna(0).to_numpy(), np.zeros(len(c)), 0
    for t in np.flatnonzero(small > 0):
        first = max(last + 1, t - 30)                                                             # after a gap in the payouts only the last month and a half earns this one
        earned[first:t + 1] += small[t] / (t + 1 - first)
        last = t
    return move, move + earned


def stay(move, days):
    """1 on the days whose gain is earned. move: daily moves of one fund's value on `days`."""
    m = move.reindex(days).fillna(0)
    ten, usual = m.rolling(SPAN).sum().to_numpy(), (m.rolling(USUAL, min_periods=LEAST).std() * SPAN ** .5).to_numpy()
    out, on, free = np.ones(len(days)), True, days[0]
    for t in range(len(days) - 1):
        if on and ten[t] < -usual[t] and days[t + 1] >= free:
            on = False
        elif not on and ten[t] > 0:
            on, bought = True, days[t + 1]
            free = bought + pd.Timedelta(days=91 if bought < FREE else 31)
        out[t + 2:t + 3] = on
    return pd.Series(out, days)


def book(moves, days, late=0):
    """Equal parts, each fund by its own values. late: days lost on top."""
    return pd.DataFrame({k: stay(m, days).shift(late).fillna(1) for k, m in moves.items()}) / len(moves)


def experiment(funds, live, spy, cash, need, opened=None):
    """funds, live: {name: (moves, gains)} from split. spy: closes. cash: rates from skud.bills."""
    def table(some):
        first = max(m.index[0] for m, _ in some.values())
        days = spy.index[(spy.index >= first) & (spy.index <= min(m.index[-1] for m, _ in some.values()))]
        close = pd.DataFrame({k: (1 + g.reindex(days).fillna(0)).cumprod() for k, (_, g) in some.items()})
        return days, close, {k: m for k, (m, _) in some.items()}

    def ahead(some, start, late=0):
        days, close, moves = table(some)
        pos = book(moves, days, late)
        keep = (days >= pd.Timestamp(start)) & (days < C.SEALED)
        p, r = pos[keep].to_numpy(), close.pct_change().fillna(0)[keep].to_numpy() - bills.daily(cash, days[keep])[:, None]
        steps = np.diff(p, axis=0)
        return {"n": int((steps < 0).sum()), "ahead": float((((p - p.mean(0)) * r).sum() - np.abs(steps).sum() * COST) / len(p) * 252)}

    days, close, moves = table(funds)
    if days[0] > pd.Timestamp(START) - pd.Timedelta(days=180):
        raise SystemExit(f"A fund's prices only begin on {days[0].date()}, too late for this test.")
    res = C.judge(book(moves, days), close, spy, pd.Timestamp(START), None, opened, COST, cash, LATE, need)
    levels = {"main": ahead(funds, START), "later": ahead(funds, START, 1)} | {k: ahead({k: v}, START) for k, v in funds.items()}
    if live:
        levels |= {"since": ahead(funds, LATER), "live": ahead(live, LATER)}
    return res | {"levels": levels, "unit": "sales"}


def fetch(symbol, key):
    """Values and payouts since 2000. A free account gets 50 requests an hour and other tests ask too, so a refusal is waited out."""
    ask = urllib.request.Request(f"https://api.tiingo.com/tiingo/daily/{symbol}/prices?startDate=2000-01-01&columns=date,close,divCash,splitFactor", headers={"Authorization": f"Token {key}"})
    for _ in range(12):
        try:
            with urllib.request.urlopen(ask, timeout=120) as f:
                got = pd.DataFrame(json.load(f))
            got.index = pd.DatetimeIndex([pd.Timestamp(x[:10]) for x in got.pop("date")])
            return got.sort_index()
        except urllib.error.HTTPError as e:
            if e.code != 429:
                raise
        time.sleep(900)
    raise SystemExit("Tiingo stayed busy for three hours. Trying again with the next run.")


def main():
    key = os.environ["TIINGO_KEY"].strip()
    raw = {s: fetch(s, key) for s in FUNDS + LIVE}
    for s, x in raw.items():
        early = x[x.index < C.SEALED]                                                              # the check looks at no hidden year
        print("CHECK", s, "from", early.index[0].date(), "| payouts a year", round((early.divCash > 0).sum() / max(len(early) / 252, 1), 1), "| days that moved over 8%", int((split(early)[0].abs() > .08).sum()), flush=True)
    got = {s: split(x) for s, x in raw.items()}
    spy = T.tiingo("spy", key, "2000-01-01")
    publish("stale", "Funds with yesterday's prices", list(NAMES.values()), "Gain a year over holding the same funds as much on average, after fees",
            lambda opened: experiment({s: got[s] for s in FUNDS}, {s: got[s] for s in LIVE}, spy, bills.rates(), ranked.bar("stale"), opened))


if __name__ == "__main__":
    main()
