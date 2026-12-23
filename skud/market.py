"""Price history. Every source returns a Market: a table of daily closes, one column per name.

practice()   real closes for 20 US stocks, 1990-2022, bundled with the skfolio package. These 20 firms were picked
             because they survived, so buy-and-hold looks far too good here. Practice only.
synthetic()  a made-up market with fat tails and calm/wild spells. `edge` plants a real pattern to be found.
alpaca()     split and dividend adjusted closes since 2016 from Alpaca's free plan. Needs two keys. Reads data only.
"""
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd

from .alpaca import bars, fetch, keys, sign_in

ETFS = ["SPY", "QQQ", "IWM", "DIA", "MDY", "EFA", "EEM", "VGK", "EWJ", "FXI", "XLK", "XLF", "XLE", "XLV", "XLI", "XLP",
        "XLY", "XLU", "XLB", "VNQ", "SMH", "IBB", "KRE", "XBI", "EWG", "EWU", "EWC", "EWA", "EWZ", "EWY", "EWT", "INDA"]
BONDS = ["TLT", "IEF", "SHY", "LQD", "HYG", "TIP"]
GOODS = ["GLD", "SLV", "USO", "DBC"]
# Large today, so chosen with hindsight. The random control only swaps a stock for another stock, a bond fund for another
# bond fund and so on, which removes most of that advantage and stops a plain tilt to stocks from looking like skill.
STOCKS = ["AAPL", "MSFT", "AMZN", "GOOGL", "META", "NVDA", "JPM", "JNJ", "V", "PG", "UNH", "HD", "MA", "BAC", "XOM", "CVX",
          "KO", "PEP", "WMT", "COST", "DIS", "CSCO", "INTC", "PFE", "MRK", "T", "VZ", "NKE", "MCD", "CAT"]

# Some published strategies only choose among one kind of thing.
POOLS = {"sectors": ["XLK", "XLF", "XLE", "XLV", "XLI", "XLP", "XLY", "XLU", "XLB", "VNQ"],
         "countries": ["SPY", "VGK", "EWJ", "FXI", "EEM", "EWG", "EWU", "EWC", "EWA", "EWZ", "EWY", "EWT", "INDA"],
         "classes": ["SPY", "IWM", "EFA", "EEM", "VNQ", "TLT", "IEF", "LQD", "GLD", "DBC"], "stocks": STOCKS,
         "funds": ["SPY", "QQQ", "IWM", "DIA", "XLF", "XLE", "XLV", "EEM", "GLD", "TLT"]}


class Market:
    def __init__(self, prices, name, sealed_from, groups=None, note=None):
        self.prices = prices.astype(float)
        self.groups = np.zeros(prices.shape[1], int) if groups is None else np.asarray(groups)
        self.note = note or {}
        self.name, self.sealed_from = name, pd.Timestamp(sealed_from)
        self.returns = np.nan_to_num(self.prices.pct_change(fill_method=None).to_numpy())
        self.cache = {}

    def research(self):
        """The same market with the sealed years physically removed, so nothing upstream can read them."""
        return Market(self.prices[self.prices.index < self.sealed_from], self.name, self.sealed_from, self.groups)


def practice():
    from skfolio.datasets import load_sp500_dataset
    return Market(load_sp500_dataset(), "practice-20-stocks", "2016-01-01")


def synthetic(seed, days=5000, names=20, edge_bps=0.0):
    """Random market. With edge_bps > 0, names that rose over the last 60 days drift up by about that much a day per
    standard deviation of strength, and names that fell drift down."""
    g = np.random.default_rng(seed)
    vol = np.empty(days)
    vol[0] = 1.0
    shock = g.standard_normal(days)
    for t in range(1, days):
        vol[t] = np.exp(0.98 * np.log(vol[t - 1]) + 0.08 * shock[t])
    beta = g.uniform(0.6, 1.4, names)
    own = g.uniform(0.008, 0.02, names)
    r = 0.0003 + (0.009 * vol * g.standard_t(5, days) * 0.775)[:, None] * beta + own * g.standard_t(5, (days, names)) * 0.775
    if edge_bps:
        logs = np.zeros((days + 1, names))
        for t in range(days):
            if t >= 62:
                past = logs[t - 1] - logs[t - 61]
                r[t] += edge_bps / 1e4 * (past - past.mean()) / (past.std() + 1e-12)
            logs[t + 1] = logs[t] + np.log1p(np.clip(r[t], -0.5, 1.0))
    p = 100 * np.cumprod(1 + np.clip(r, -0.5, 1.0), axis=0)
    idx = pd.bdate_range("2000-01-03", periods=days)
    return Market(pd.DataFrame(p, idx, [f"S{i:02d}" for i in range(names)]), f"synthetic-{seed}-{edge_bps:g}", idx[int(days * 0.75)])


def inspect(df):
    """Bad prices make fake profits. A few names with no price today keep their last one and are listed. Anything stranger, such as a
    share split the feed got wrong, stops the run before it can reach the paper results."""
    old = [c for c in df if pd.isna(df[c].iloc[-1])]
    if len(old) > 3:
        raise SystemExit(f"No new price for {len(old)} names, such as {', '.join(old[:3])}. Waiting for the next run.")
    df = df.copy()
    df[old] = df[old].ffill(limit=3)
    move = df.pct_change(fill_method=None).iloc[-3:].abs().max()
    odd = [c for c in df if move[c] > 0.4]
    if odd:
        raise SystemExit(f"{', '.join(odd)} moved over 40% in a day. That is usually a data mistake, so nothing was tested or traded.")
    return df, old


def alpaca(symbols=None, get=fetch, now=None):
    key, secret = keys()
    kind = {s: i for i, g in enumerate((ETFS, BONDS, GOODS, STOCKS)) for s in g}
    symbols = symbols or list(kind)
    now = now or datetime.now(timezone.utc)
    host, headers = sign_in(key, secret, get)
    got, pages = bars(get, host, headers, symbols=",".join(symbols), timeframe="1Day", start="2016-01-01", adjustment="all",
                      end=(now - timedelta(minutes=20)).strftime("%Y-%m-%dT%H:%M:%SZ"))                      # free plan: 15 min delay
    rows = {s: {b["t"][:10]: b["c"] for b in v} for s, v in got.items()}
    df = pd.DataFrame(rows).sort_index()
    df.index = pd.to_datetime(df.index)
    today = pd.Timestamp(now.date())
    if now.hour < 22:                                         # today's bar is unfinished until after the close
        df = df[df.index < today]
    if len(df) < 1000:
        raise SystemExit(f"Alpaca returned only {len(df)} days. Refusing to test on that.")
    df, old = inspect(df)
    have = [s for s in symbols if s in df]
    print(f"{len(have)} of {len(symbols)} names, {len(df)} days, last {df.index[-1].date()}", "SPY", df["SPY"].iloc[-1] if "SPY" in df else "missing")
    note = {"names": len(have), "wanted": len(symbols), "days": len(df), "last": str(df.index[-1].date()), "requests": pages + 1,
            "missing": [s for s in symbols if s not in df], "old": old, "source": host.split("//")[1]}
    return Market(df[have], "alpaca-etf-large", "2023-01-01", [kind.get(s, 0) for s in have], note)
