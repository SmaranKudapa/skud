"""Price history. Every source returns a Market: a table of daily closes, one column per name.

practice()   real closes for 20 US stocks, 1990-2022, bundled with the skfolio package. These 20 firms were picked
             because they survived, so buy-and-hold looks far too good here. Practice only.
synthetic()  a made-up market with fat tails and calm/wild spells. `edge` plants a real pattern to be found.
alpaca()     split and dividend adjusted closes since 2016 from Alpaca's free plan. Needs two keys. Reads data only.
"""
import base64
import json
import os
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd

ETFS = ["SPY", "QQQ", "IWM", "DIA", "MDY", "EFA", "EEM", "VGK", "EWJ", "FXI", "XLK", "XLF", "XLE", "XLV", "XLI", "XLP",
        "XLY", "XLU", "XLB", "VNQ", "SMH", "IBB", "KRE", "XBI"]
BONDS = ["TLT", "IEF", "SHY", "LQD", "HYG", "TIP"]
GOODS = ["GLD", "SLV", "USO", "DBC"]
# Large today, so chosen with hindsight. The random control only swaps a stock for another stock, a bond fund for another
# bond fund and so on, which removes most of that advantage and stops a plain tilt to stocks from looking like skill.
STOCKS = ["AAPL", "MSFT", "AMZN", "GOOGL", "META", "NVDA", "JPM", "JNJ", "V", "PG", "UNH", "HD", "MA", "BAC", "XOM", "CVX",
          "KO", "PEP", "WMT", "COST", "DIS", "CSCO", "INTC", "PFE", "MRK", "T", "VZ", "NKE", "MCD", "CAT"]


class Market:
    def __init__(self, prices, name, sealed_from, groups=None):
        self.prices = prices.astype(float)
        self.groups = np.zeros(prices.shape[1], int) if groups is None else np.asarray(groups)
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


def _get(url, headers, form=None):
    data = urllib.parse.urlencode(form).encode() if form else None
    with urllib.request.urlopen(urllib.request.Request(url, data, {"User-Agent": "skud/1.0", "Accept": "application/json", **headers}), timeout=60) as f:
        return json.load(f)


class KeysRejected(Exception):
    """Says what looks wrong without ever showing a key."""


def _sign_in(key, secret, get):
    """Alpaca has two kinds of account. Trading accounts send the keys with each request. Broker accounts, sandbox or live,
    swap them for a token that lasts 15 minutes. Returns (price host, headers) for whichever kind these keys are."""
    ways = [("https://data.alpaca.markets", {"APCA-API-KEY-ID": key, "APCA-API-SECRET-KEY": secret}, None),
            ("https://data.sandbox.alpaca.markets", None, "https://authx.sandbox.alpaca.markets/v1/oauth2/token"),
            ("https://data.alpaca.markets", None, "https://authx.alpaca.markets/v1/oauth2/token")]
    basic = {"Authorization": "Basic " + base64.b64encode(f"{key}:{secret}".encode()).decode()}
    ways[2:2] = [("https://data.sandbox.alpaca.markets", basic, None)]          # broker keys from before tokens existed
    said = []
    for host, headers, login in ways:
        try:
            if login:
                t = get(login, {"Content-Type": "application/x-www-form-urlencoded"},
                        {"grant_type": "client_credentials", "client_id": key, "client_secret": secret})
                headers = {"Authorization": f"Bearer {t['access_token']}"}
            get(f"{host}/v2/stocks/bars?symbols=SPY&timeframe=1Day&start=2020-01-02&end=2020-01-10&feed=sip", headers)
            print("Prices from", host)
            return host, headers
        except urllib.error.HTTPError as e:
            if e.code not in (400, 401, 403, 404):
                raise
            try:                                        # Alpaca's own reason, if it gives one; never the keys
                why = json.loads(e.read()).get("message", "")[:80]
            except (ValueError, AttributeError):
                why = ""
            said.append(f"{login or host} answered {e.code} {why}".strip())
    print("; ".join(said))
    raise KeysRejected("Alpaca rejected the keys")


def alpaca(symbols=None, get=_get, now=None):
    key, secret = ((os.environ.get(k) or "").strip().strip("\"'") for k in ("ALPACA_KEY_ID", "ALPACA_SECRET_KEY"))
    if not key or not secret:
        raise KeysRejected("Alpaca keys missing")
    if secret.startswith(("PK", "AK")) and not key.startswith(("PK", "AK")):
        raise KeysRejected("Alpaca keys swapped")
    kind = {s: i for i, g in enumerate((ETFS, BONDS, GOODS, STOCKS)) for s in g}
    symbols = symbols or list(kind)
    now = now or datetime.now(timezone.utc)
    q = {"symbols": ",".join(symbols), "timeframe": "1Day", "start": "2016-01-01", "adjustment": "all", "feed": "sip",
         "limit": 10000, "end": (now - timedelta(minutes=20)).strftime("%Y-%m-%dT%H:%M:%SZ")}   # free plan: 15 min delay
    host, headers = _sign_in(key, secret, get)
    rows, token = {}, None
    while True:
        url = f"{host}/v2/stocks/bars?" + urllib.parse.urlencode({**q, **({"page_token": token} if token else {})})
        page = get(url, headers)
        for s, bars in (page.get("bars") or {}).items():
            rows.setdefault(s, {}).update({b["t"][:10]: b["c"] for b in bars})
        token = page.get("next_page_token")
        if not token:
            break
    df = pd.DataFrame(rows).sort_index()
    df.index = pd.to_datetime(df.index)
    today = pd.Timestamp(now.date())
    if now.hour < 22:                                         # today's bar is unfinished until after the close
        df = df[df.index < today]
    if len(df) < 1000:
        raise SystemExit(f"Alpaca returned only {len(df)} days. Refusing to test on that.")
    have = [s for s in symbols if s in df]
    print(f"{len(have)} of {len(symbols)} names, {len(df)} days, last {df.index[-1].date()}", "SPY", df["SPY"].iloc[-1] if "SPY" in df else "missing")
    return Market(df[have], "alpaca-etf-large", "2023-01-01", [kind.get(s, 0) for s in have])
