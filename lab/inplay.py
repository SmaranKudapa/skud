"""Day trading the day's busiest stocks: do they keep going once they leave their first five minutes?

Written down on 25 December 2026, before any of this was run. Nothing below may be changed after seeing a result.

Why it might work   Zarattini, Barbon and Aziz, "A Profitable Day Trading Strategy For The U.S. Equity Market" (2024): 1,637% from 2016 to 2023, where the same rule on all stocks made 29%. Nearly all of it came from choosing stocks that are far
                    busier than usual that morning, which mostly means news. News takes a while to sink in, and slow money buys all day.
Why it might not    The authors count commissions and no slippage, with a stop so close that every cent matters. A test with rules fixed beforehand (github.com/js3872/Pricing-the-Fill, 2026) priced the fills and lost money from 2020 on.
                    Skud's two tests of such rules on index funds failed (opening.py, breakout.py).
Stocks              The 1,000 most traded US companies, as the list stood at the start of each year, dead ones included. The paper uses all US stocks, so ours are the ones that are cheapest to trade.
Choice              At 9:35: price above $5, at least a million shares a day over the last 14 days, a usual day's range (average true range, 14 days) above $0.50. Of those, the 20 whose first five minutes were busiest compared with their own last
                    14 mornings, and at least as busy as usual.
Trade               First five minutes up: buy when it goes above their high. Down: bet on a fall when it goes below their low. Bets go both ways because the published rule does. The stop is a tenth of the usual day's range away. Out at
                    the close. If the minute of the trade also touches the stop, it counts as stopped. A price that jumps past the order is filled at the worse price.
Money               A twentieth on each, no borrowing (the paper borrows up to 4 times).
Costs               0.05% each way, as for all single stocks here.
Checks              costs, luck (each day's sign drawn at random, with the bar in ranked.py), SPY, eras. 2017 to 2022.
Hidden years        2023 on, opened once and only on a pass: the same luck bar and the SPY rule again. Their prices aren't even fetched before that.
Also shown          Only the buys, and only the bets on a fall.

Prices: Alpaca, minute by minute.
"""
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd

from skud import big
from skud.alpaca import bars, fetch, keys, sign_in

from . import minutes as M, ranked
from .insiders import publish

PICKS, BACK, STOP, COST = 20, 14, .1, .0005


def usual_range(t):
    """Average true range of the 14 days BEFORE each day, as a share of the last close, and the usual number of shares."""
    c = t["close"].shift(1)
    true = np.maximum(t["high"], c) - np.minimum(t["low"], c)
    return (true.rolling(BACK).mean() / t["close"]).shift(1), t["volume"].rolling(BACK).mean().shift(1)


def choose(first, busy, atr, shares):
    """first: this morning's first bar for each name {name: bar}. busy: usual volume of the first five minutes. Gives [(name, side, level, distance to the stop)]."""
    ok = []
    for s, b in first.items():
        usual, reach = busy.get(s, np.nan), atr.get(s, np.nan) * b["o"]
        if b["o"] > 5 and shares.get(s, 0) >= 1e6 and reach > .5 and usual > 0 and b["v"] >= usual and b["c"] != b["o"]:
            side = 1 if b["c"] > b["o"] else -1
            ok.append((b["v"] / usual, s, side, b["h"] if side > 0 else b["l"], STOP * reach))
    return [k[1:] for k in sorted(ok, reverse=True)[:PICKS]]


def trade(o, h, l, c, side, level, dist):
    """One stock's minutes after 9:35. The result before costs, or None if the order was never reached."""
    if side < 0:                                                                            # a bet on a fall is a buy in a mirror
        o, h, l, c, level = -o, -l, -h, -c, -level
    hit = h >= level
    if not hit.any():
        return None
    i = int(np.argmax(hit))
    paid = max(level, o[i])
    stop = paid - dist
    if l[i] <= stop:
        out = stop
    else:
        low = l[i + 1:] <= stop
        out = min(o[i + 1 + int(np.argmax(low))], stop) if low.any() else c[-1]
    return (out - paid) / abs(paid)


def clock(day, hhmm):
    return pd.Timestamp(f"{day.date()} {hhmm}", tz="America/New_York").tz_convert("UTC").strftime("%Y-%m-%dT%H:%M:%SZ")


class Door:
    """Prices for as long as it takes. A login only lasts 15 minutes, so a new one is fetched every 10."""
    def __init__(self, enter=lambda: sign_in(*keys()), time=time.monotonic):
        self.enter, self.time, self.lock, self.at = enter, time, threading.Lock(), None

    def bars(self, **q):
        with self.lock:
            if self.at is None or self.time() - self.at > 600:
                self.key, self.at = self.enter(), self.time()
            key = self.key
        return bars(fetch, *key, **q)[0]


def mornings(door, names, days, asof):
    """The first five minutes of every name, for each day: {day: {name: bar}}."""
    def one(d):
        out = {}
        for i in range(0, len(names), 500):
            got = door.bars(symbols=",".join(names[i:i + 500]), timeframe="5Min", start=clock(d, "09:30"), end=clock(d, "09:34"), asof=asof, adjustment="raw")
            out |= {s: v[0] for s, v in got.items() if v}
        return d, out
    with ThreadPoolExecutor(4) as x:
        return dict(x.map(one, days))


def year(door, t, y):
    """Each day's results in year y: both ways, only buys, only bets on a fall, and how much was traded."""
    names, asof = list(t["close"].columns), f"{y - 1}-12-31"
    on = [d for d in t["close"].index if d.year == y]
    before = [d for d in t["close"].index if d.year < y][-BACK:]
    first = mornings(door, names, before + on, asof)
    v = pd.DataFrame({d: {s: b["v"] for s, b in f.items()} for d, f in first.items()}).T.sort_index()
    busy, (atr, shares) = v.rolling(BACK, min_periods=10).mean().shift(1), usual_range(t)

    def one(d):
        want = choose(first[d], busy.loc[d].to_dict() if d in busy.index else {}, atr.loc[d].to_dict(), shares.loc[d].to_dict())
        row = {"both": 0.0, "buy": 0.0, "fall": 0.0, "n": 0, "nbuy": 0}
        if want:
            got = door.bars(symbols=",".join(k[0] for k in want), timeframe="1Min", start=clock(d, "09:35"), end=clock(d, "15:59"), asof=asof, adjustment="raw")
            for s, side, level, dist in want:
                b = got.get(s)
                r = trade(*(np.array([k[f] for k in b], float) for f in "ohlc"), side, level, dist) if b else None
                if r is not None:
                    row["both"] += r / PICKS
                    row["buy" if side > 0 else "fall"] += r / PICKS
                    row["n"] += 1
                    row["nbuy"] += side > 0
        return d, row
    with ThreadPoolExecutor(4) as x:
        out = pd.DataFrame(dict(x.map(one, on))).T
    print(y, len(out), "days,", round(out.n.mean(), 1), "trades a day", flush=True)
    return out


def main():
    years, spy = big.years()
    door = Door()
    d = pd.concat([year(door, years[y], y) for y in years if y < M.SEALED.year])
    need = ranked.bar("inplay")
    turn = lambda d, k: 2 * d[k] / PICKS

    def test(opened):
        res = M.judge(d.both, turn(d, "n"), spy, opened if opened is not None else {}, COST, need)
        if opened is None:
            res["sealed"] = None
            if all(k["ok"] for k in res["checks"]):
                late = pd.concat([d] + [year(door, years[y], y) for y in years if y >= M.SEALED.year])
                res = M.judge(late.both, turn(late, "n"), spy, None, COST, need)
        falls = d.assign(n=d.n - d.nbuy)
        return {**res, "unit": "days", "levels": {"0": M.seen(d.both, turn(d, "n"), COST), "1": M.seen(d.buy, turn(d, "nbuy"), COST), "2": M.seen(d.fall, turn(falls, "n"), COST)},
                "before_costs": round(float(d.both.sum() / d.n.sum() * PICKS), 6), "trades": int(d.n.sum())}
    publish("inplay", "Day trading the busiest stocks", ["Both ways", "Only buying", "Only bets on a fall"], "Average result of a day, after costs", test)


if __name__ == "__main__":
    main()
