"""AQR's themes: buying companies that are cheap, profitable, sound and rising, all at once.

Written down on 24 December 2026, before any of this was run. Nothing below may be changed after seeing a result.

Source              Jensen, Kelly and Pedersen (AQR), "Is There a Replication Crisis in Finance?", Journal of Finance 2023. They sort the patterns that
                    hold up into 13 themes. The measures here are the simplest usual ones, with the direction the literature gives.
Why it might work   Each theme has decades of evidence behind it in many countries, and they tend to pay at different times.
Why it might not    All of it is public, much of the gain comes from tiny companies and from betting against bad ones, and Skud does neither.
Stocks              The 1,000 most traded US companies, as the list stood at the start of each year, the dead ones included (skud/big.py).
Numbers             OpenFundex on Hugging Face (CC-BY 4.0), taken from SEC filings. A report counts from the day after it was filed, and for 15 months.
                    Money flows are the latest quarter as filed. Where the file mixes quarters with part-years, the sign and rank still mostly hold.
Themes              value (book value, earnings, sales and free cash flow against market value), profitability (return on equity, return on assets, gross
                    profit to assets), quality (gross margin, operating margin), investment (slow growth in assets), profit growth (change in return on
                    assets on a year ago), accruals (little profit that isn't cash), low debt (debt to assets), share issues (fewer shares than a year ago),
                    momentum (12 months less the last), low risk (calm over 60 days), size (smaller is better), short-term reversal (fell last month),
                    seasonality (did well in the coming month a year ago).
Score               Each measure is ranked over the list, measures are averaged into their theme, and themes are averaged, each counting the same. A
                    company needs at least 9 of the 13. Nothing is dropped, weighted or turned round after seeing results.
Trade               On the last trading day of each month pick the 50 best. Buy at the NEXT day's close and hold until the next month's picks. 0.05% each way.
Compared with       The average stock on the list that is about as jumpy, that day, as in the formulas test.
Checks              costs (double), luck (daily gain over similar stocks, p <= 1%), SPY, eras (3 of 4). 2017 to 2022.
Hidden years        2023 on, opened once and only on a pass: p <= 1% and the SPY rule again.
Also shown          The 50 worst, and the 50 best by price themes alone (momentum, low risk, size, reversal, seasonality), to see what the reports add.

Careful with one thing: prices are adjusted for later share splits, and splits follow big rises. Market value from adjusted prices would make coming
winners look cheap. So market value uses the price as it was that day, and share counts are corrected for splits since the filing.
"""
import numpy as np
import pandas as pd

from skud import big, bills
from skud.alpaca import keys, sign_in

from . import worldquant as Q
from .hub import calendar, grab
from .insiders import CACHE, SEALED, publish

NAME, PARTS = "datasets/ttchopper/openfundex", ("train", "validation", "test", "recent")
KEEP = ["cik", "filing_date", "period_end_date", "total_assets", "stockholders_equity", "total_debt", "revenue", "gross_profit", "operating_income", "net_income", "operating_cash_flow",
        "free_cash_flow", "shares_outstanding"]
PRICE, LEAST = ("momentum", "risk", "size", "reversal", "season"), 9


def reports():
    CACHE.mkdir(exist_ok=True)
    d = pd.concat([pd.read_parquet(grab(NAME, f"{p}.parquet", CACHE / f"{p}.parquet"), columns=KEEP) for p in PARTS])
    d["filing_date"], d["period_end_date"] = pd.to_datetime(d.filing_date), pd.to_datetime(d.period_end_date)
    return d.dropna(subset=["filing_date", "period_end_date"]).sort_values("filing_date").drop_duplicates(["cik", "period_end_date"])      # as first filed


def owners(cal):
    """Who had each ticker when: (symbol, cik, first day seen) from the earnings calendar, which records it as of each filing."""
    d = cal[["symbol", "cik", "announced_at"]].copy()
    d["cik"] = pd.to_numeric(d.cik, errors="coerce")
    d["day"] = pd.to_datetime(d.announced_at, utc=True).dt.tz_localize(None).dt.normalize()
    return d.dropna().sort_values("day")


def known(rep, own, names, day):
    """Each name's newest report filed before `day`, and the one about a year older."""
    o = own[(own.day <= day) & (own.day > day - pd.Timedelta(days=500)) & own.symbol.isin(names)].drop_duplicates("symbol", keep="last")
    r = rep[(rep.filing_date < day) & (rep.filing_date > day - pd.Timedelta(days=456)) & rep.cik.isin(o.cik)].sort_values("period_end_date").drop_duplicates("cik", keep="last")
    x = o[["symbol", "cik"]].merge(r, on="cik")
    old = rep[(rep.filing_date < day) & rep.cik.isin(x.cik)][["cik", "period_end_date", "total_assets", "net_income", "shares_outstanding", "filing_date"]]
    y = x[["cik", "period_end_date"]].merge(old, on="cik", suffixes=("", "_old"))
    gap = (y.period_end_date - y.period_end_date_old).dt.days
    y = y[(gap > 330) & (gap < 400)].drop_duplicates("cik", keep="last").drop(columns="period_end_date")
    return x.merge(y, on="cik", how="left", suffixes=("", "_old")).drop_duplicates("symbol").set_index("symbol").reindex(names)




def scores(t, raw, rep, own, year, end=SEALED):
    """{month-end day: (score, score from prices alone)} for one year's list. t: that year's tables. raw: unadjusted closes by month."""
    c, out = t["close"], {}
    names, days = list(c.columns), c.index
    last = [g.iloc[-1] for _, g in pd.Series(days, days).groupby([days.year, days.month])]
    calm = c.pct_change(fill_method=None).rolling(60, min_periods=40).std()
    R = lambda s: s.replace([np.inf, -np.inf], np.nan).rank(pct=True)
    for day in last:
        k = days.get_loc(day)
        if day.year != year and not (day.year == year - 1 and day.month == 12) or day >= end or k < 252:
            continue
        month = raw.index[raw.index.to_period("M") == day.to_period("M")]
        if not len(month):
            continue
        x, price = known(rep, own, names, day), raw.loc[month[-1]].reindex(names)
        price = price.where(c.iloc[k].notna())
        by_month = c.groupby(c.index.to_period("M")).last()
        grown = pd.Series(1.0, names)
        for m, who in x.groupby(x.filing_date.dt.to_period("M")).groups.items():
            then = raw.index[raw.index.to_period("M") == m]
            if len(then) and m in by_month.index:
                a = by_month.loc[day.to_period("M")] / price
                b = by_month.loc[m] / raw.loc[then[-1]].reindex(names)
                f = (a / b)[who]
                grown[who] = f.where((f > 1.1) | (f < .9), 1.0).fillna(1.0)
        cap = price * x.shares_outstanding * grown
        cap = cap.where((cap > 1e8) & (cap < 1e13))
        A = x.total_assets.where(x.total_assets > 0)
        roa = x.net_income / A
        theme = {"value": [R(x.stockholders_equity / cap), R(x.net_income / cap), R(x.revenue / cap), R(x.free_cash_flow / cap)],
                 "profitability": [R((x.net_income / x.stockholders_equity).where(x.stockholders_equity > 0)), R(roa), R(x.gross_profit / A)],
                 "quality": [R((x.gross_profit / x.revenue).where(x.revenue > 0)), R((x.operating_income / x.revenue).where(x.revenue > 0))],
                 "investment": [R(-(x.total_assets / x.total_assets_old))], "growth": [R(roa - x.net_income_old / x.total_assets_old)],
                 "accruals": [R(-(x.net_income - x.operating_cash_flow) / A)], "debt": [R(-x.total_debt / A)],
                 "issues": [R(-(x.shares_outstanding / x.shares_outstanding_old).where(lambda v: (v > .67) & (v < 1.5)))],
                 "momentum": [R(c.iloc[k - 21] / c.iloc[k - 252])], "risk": [R(-calm.iloc[k])], "size": [R(-cap)], "reversal": [R(-c.iloc[k] / c.iloc[k - 21])],
                 "season": [R(c.iloc[k - 231] / c.iloc[k - 252])]}
        d = pd.DataFrame({n: pd.concat(v, axis=1).mean(axis=1) for n, v in theme.items()})
        d = d.where(price.notna(), np.nan)
        out[day] = (d.mean(axis=1).where(d.notna().sum(axis=1) >= LEAST), d[list(PRICE)].mean(axis=1).where(d[list(PRICE)].notna().sum(axis=1) >= 4), d.notna().mean())
    return out


def held(t, picks, year, end=None):
    """Daily results of holding each month's picks until the next month's. picks: {day: names}."""
    c = t["close"] if end is None else t["close"][t["close"].index < end]
    days, W = c.index, np.zeros(c.shape)
    at = sorted(picks)
    for a, b in zip(at, [*at[1:], None]):
        i, j = days.get_loc(a), days.get_loc(b) if b is not None else len(days)
        w = c.columns.isin(picks[a]) / max(len(picks[a]), 1)
        W[i:j] = w
    # the last picks of a year's list are handed over to the next list at the end of December
    stop = days.searchsorted(max(at)) if max(at).month == 12 and max(at).year == year else len(days)
    W[stop:] = 0
    return Q.daily(c, W, year)


def main():
    years, spy = big.years()
    rep, own, rates = reports(), owners(calendar("earnings")), bills.rates()
    host, headers = sign_in(*keys())
    raws = {}
    for y, t in years.items():
        f = CACHE / f"raw-{y}.pkl"
        if not f.exists() or y >= big.today().year - 1:
            got = big.pull(host, headers, list(t["close"].columns), f"{max(y - 2, 2016)}-01-01", str(t["close"].index[-1].date()), f"{y - 1}-12-31", timeframe="1Month", adjustment="raw")
            big.table(got, "c").to_pickle(f)
        raws[y] = pd.read_pickle(f)
    print(len(rep), "reports,", own.symbol.nunique(), "tickers matched to companies")

    def test(keep, end, p, opened=None):
        best, price, worst, cover = [], [], [], []
        for y, t in years.items():
            if not keep(y):
                continue
            s = scores(t, raws[y], rep, own, y, end)
            cover += [v[2] for v in s.values()]
            top = lambda k, up: {d: list(v[k].dropna().sort_values(ascending=not up).index[:Q.PICK]) for d, v in s.items() if v[k].notna().sum() >= 4 * Q.PICK}
            for box, pick in ((best, top(0, True)), (price, top(1, True)), (worst, top(0, False))):
                if pick:
                    box.append(held(t, pick, y, end if end == SEALED else None))
        join = [(lambda d: d[d.index >= d.index[d["in"] > 0][0]])(Q.join(b)) for b in (best, price, worst)]
        res, x, s = Q.judge(join[0], spy, rates, p)
        return res, x, s, join, pd.concat(cover, axis=1).mean(axis=1)

    def run(opened):
        res, x, s, join, cover = test(lambda y: y < SEALED.year, SEALED, .01)
        print("share of the list with each theme:", cover.round(2).to_dict())
        pts = np.linspace(0, len(x) - 1, 90).astype(int)
        line = lambda q: [round(float(k), 4) for k in np.cumprod(1 + q)[pts]]
        res |= {"levels": {k: {"n": len(d), "ahead": float(d.lead.mean() * 252)} for k, d in zip(("best", "price", "worst"), join)}, "unit": "days", "from": str(join[0].index[0].date()),
                "fees": float(join[0].fee.mean() * 252), "line": line(x), "spy_line": line(s), "sealed": opened}
        if all(k["ok"] for k in res["checks"]) and opened is None:
            r = test(lambda y: y >= SEALED.year, pd.Timestamp("2100-01-01"), .01)[0]
            res["sealed"] = {**r, "ok": bool(r["checks"][1]["ok"] and r["checks"][2]["ok"])}
        return res
    publish("themes", "AQR's 13 themes together", ["50 best", "50 best, prices only", "50 worst"], "Gain over similar stocks per year, before fees", run)


if __name__ == "__main__":
    main()
