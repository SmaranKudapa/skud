"""Is it worth following the big speculators in gold, oil, crops and currencies?

Written down on 23 December 2026, before any of this was run. Nothing below may be changed after seeing a result.

Why it might work   Each week the US government publishes how large speculators are betting in every futures market. They follow these markets for a
                    living, and older studies find prices drift the way they lean.
Why it might not    The report is days old when it comes out, everyone reads it, and many say to do the opposite at extremes.
Signal              Speculators' bets on a rise minus bets on a fall, as a share of all contracts, is in the top quarter of its last 3 years.
Markets             Gold, silver, copper, oil, natural gas, corn, soybeans, wheat, euro, yen, pound, Australian and Canadian dollar.
Trade               A report on Tuesday's bets counts as known the next Monday, and is bought at Tuesday's close. Reports held up by government
                    shutdowns or the 2023 outage count as known only after the backlog was cleared. Hold a fund that follows the market while
                    the signal is on. Calmer funds get more of the money, so that none dominates; the rest stays in cash. Costs 0.1% each way.
Checks              costs, luck (the same signals at the wrong time, all markets moved together, p <= 1%), SPY, eras. 2007 to 2022.
Hidden years        2023 on, opened once and only on a pass: p <= 5% and the SPY rule again.
Also shown          What the funds did after speculators leaned up, neither way, or down.

Reports: CFTC, Commitments of Traders. Prices: Tiingo, never saved.
"""
import os
import urllib.parse

import numpy as np
import pandas as pd

from skud import checks, engine as E

from . import timing as T
from .attention import patient
from .insiders import publish

MARKETS = {"gld": "088691", "slv": "084691", "cper": "085692", "uso": "067651", "ung": "023651", "corn": "002602", "soyb": "005602", "weat": "001602",
           "fxe": "099741", "fxy": "097741", "fxb": "096742", "fxa": "232741", "fxc": "090741"}
WEEKS, TOP, LATE, COST, SEALED = 156, .75, 6, 0.001, "2023-01-01"
HELD_UP = [("2013-10-01", "2013-10-29", "2013-11-08"), ("2018-12-24", "2019-03-05", "2019-03-08"), ("2023-01-31", "2023-03-14", "2023-03-20"),
           ("2025-09-30", "2026-01-13", "2026-01-23")]


def lean(rows):
    """Where the speculators' net bet stands within its own last 3 years, 0 to 1, by the day it was known."""
    r = pd.DataFrame(rows)
    net = pd.Series(((r["long"].astype(float) - r["short"].astype(float)) / r["all"].astype(float)).to_numpy(), pd.to_datetime(r.day)).sort_index()
    net = net[~net.index.duplicated()].groupby(pd.Grouper(freq="W-FRI")).tail(1)                 # one a week, though it now comes out twice
    rank = net.rolling(WEEKS, min_periods=WEEKS).rank(pct=True).dropna()
    known = rank.index + pd.Timedelta(days=LATE)
    for a, b, out in HELD_UP:
        known = known.where(~((rank.index >= a) & (rank.index <= b)), pd.Timestamp(out))
    rank.index = known
    return rank[~rank.index.duplicated(keep="last")]


def shares(close):
    """How the money is split: calmer funds get more. Uses only prices from two days before."""
    calm = 1 / close.pct_change(fill_method=None).rolling(60).std()
    calm = calm.where(close.notna()).shift(2)
    return calm.div(calm.sum(axis=1), axis=0).fillna(0)


def judge(ranks, close, spy, opened=None):
    """ranks: {fund: lean}. close: the funds' prices. spy: closes."""
    days = close.index.intersection(spy.index)
    close = close.loc[days]
    on = pd.DataFrame({f: T.position(ranks[f] >= TOP, days) for f in close}, days)
    R, W, s = close.pct_change(fill_method=None).fillna(0), shares(close), spy[days].pct_change().fillna(0)
    start = days[(W > 0).sum(axis=1) >= 5][0]

    def test(keep, limit):
        pos, r, w = on[keep].to_numpy(), R[keep].to_numpy(), W[keep].to_numpy()
        x = w * (r - np.average(r, axis=0, weights=np.maximum(w > 0, 1e-12)))                      # each fund's usual drift is not knowledge
        gain, n = (pos * x).sum(1), len(x)
        moved = [float((np.roll(pos, k, axis=0) * x).sum()) for k in range(125, n - 125)]
        p = (1 + sum(m >= gain.sum() for m in moved)) / (1 + len(moved))
        fee = np.abs(np.diff(pos * w, axis=0, prepend=0)).sum(1) * COST
        own = (pos * w * r).sum(1) - fee
        ok, said = checks.beats_spy(own, s[keep].to_numpy())
        two = E.stats(own - fee)["yearly"]
        good = sum(q.mean() > 0 for q in np.array_split(gain, 4))
        return {"checks": [{"check": "costs", "ok": bool(two > 0), "got": two}, {"check": "luck", "ok": bool(p <= limit), "got": float(p)}, {"check": "spy", "ok": ok, **said},
                           {"check": "eras", "ok": bool(good >= 3), "got": int(good)}], "stats": E.stats(own), "spy": E.stats(s[keep].to_numpy()), "held": float(pos.mean())}
    res = {**test((days >= start) & (days < SEALED), .01), "sealed": opened, "from": str(start.date())}
    if all(c["ok"] for c in res["checks"]) and opened is None:
        r = test(days >= SEALED, .05)
        res["sealed"] = {**r, "ok": bool(r["checks"][1]["ok"] and r["checks"][2]["ok"])}
    return res


def after(ranks, close, ahead=20):
    """For looking only: the next four weeks after each lean, less that fund's usual four weeks."""
    c = close[close.index < SEALED]
    got = {"Leaning up": [], "Neither": [], "Leaning down": []}
    for f in c:
        p = c[f].dropna()
        move = p.shift(-1 - ahead) / p.shift(-1) - 1
        k = ranks[f][ranks[f].index < SEALED]
        at = k.index.map(lambda d: p.index.searchsorted(d, side="right") - 1)
        ok = np.asarray(at) >= 0
        v, k = (move - move.mean()).to_numpy()[np.asarray(at)[ok]], k.to_numpy()[ok]
        for name, q in (("Leaning up", k >= TOP), ("Neither", (k > 1 - TOP) & (k < TOP)), ("Leaning down", k <= 1 - TOP)):
            got[name] += list(v[q & np.isfinite(v)])
    return {n: {"n": len(v), "ahead": float(np.mean(v)) if v else 0.0} for n, v in got.items()}


def main():
    key, ranks, price = os.environ["TIINGO_KEY"].strip(), {}, {}
    for fund, code in MARKETS.items():
        ask = {"$select": "report_date_as_yyyy_mm_dd as day,noncomm_positions_long_all as long,noncomm_positions_short_all as short,open_interest_all as all",
               "$where": f"cftc_contract_market_code='{code}' and report_date_as_yyyy_mm_dd>='2003-01-01'", "$order": "report_date_as_yyyy_mm_dd", "$limit": 5000}
        ranks[fund] = lean(patient("https://publicreporting.cftc.gov/resource/6dca-aqww.json?" + urllib.parse.urlencode(ask)))
        price[fund] = T.tiingo(fund, key)
        print(fund, "bets known from", ranks[fund].index[0].date(), "| prices from", price[fund].index[0].date(), "to", price[fund].index[-1].date(), flush=True)
    close, spy = pd.DataFrame(price).sort_index(), T.tiingo("spy", key)
    seen = after(ranks, close)
    publish("bettors", "Following the big speculators", list(seen), "What the funds did over the next four weeks, compared with usual",
            lambda opened: {**judge(ranks, close, spy, opened), "levels": seen, "unit": "reports"})


if __name__ == "__main__":
    main()
