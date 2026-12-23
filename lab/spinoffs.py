"""Do companies that were split off from a bigger one do well once the unwanted shares have been sold?

Written down on 23 December 2026, before any of this was run. Nothing below may be changed after seeing a result.

Why it might work   Shareholders of the parent are handed stock they never chose, and many sell it at once. Several studies find that split-off
                    companies do better than similar ones for a year or more after.
Why it might not    Books have been written about it, and one careful study found the gain rests on a few big winners.
Signal              A company filed Form 10-12B (registering shares that already have owners, as in a spin-off), and its shares started trading
                    within 400 days. A few companies leaving bankruptcy use the same form and are included.
Trade               Wait 60 trading days, for the selling to finish and because lookalikes can't be found without a price history. Buy at the next
                    close, hold 126 trading days. The stock must trade $2 million a day. Costs 0.25% each way.
Compared with       The 50 stocks most like it that day in trading volume, recent return and jumpiness.
Checks              costs, luck (p <= 1%), SPY, eras. 2016 to 2022.
Hidden years        2023 on, opened once and only on a pass: p <= 5% and the SPY rule again.
Also shown          The same trade on other newly listed companies, out of a random 1,500 a year. For understanding only.

Forms: KL3M index of SEC filings by the ALEA Institute (CC BY 4.0). Tickers: ZipLime's calendar (Apache 2.0). Prices: Alpaca.
"""
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from skud.alpaca import keys, sign_in

from . import hub, insiders as L

INDEX, WAIT, HOLD, SOON = "alea-institute/kl3m-index-edgar-filings", 60, 126, 400
LEVELS = ("Other new listings", "Split off")


def forms():
    """{ticker: day of its first Form 10-12B}, by the first ticker the company reported results under."""
    got = []
    for f in hub.files(INDEX):
        d = pd.read_parquet(hub.grab("datasets/" + INDEX, f, "/tmp/index.parquet"), columns=["cik", "form", "filingDate"])
        got.append(d[d.form == "10-12B"])
    d = pd.concat(got)
    return pd.DataFrame({"cik": d.cik.astype(str).str.zfill(10), "filed": pd.to_datetime(d.filingDate)}).groupby("cik").filed.min()


def match(first, names):
    """First ticker each of these companies reported results under, within 18 months of the form."""
    n = names[names.cik.isin(first.index)].sort_values("day")
    n = n[(n.day >= n.cik.map(first)) & (n.day <= n.cik.map(first) + pd.Timedelta(days=540))].drop_duplicates("cik")
    return pd.Series(n.cik.map(first).to_numpy(), n.symbol.to_numpy())


def signals(close, year, form):
    """The day each newly listed stock has traded for 60 days, if that falls in this year."""
    out = {k: [] for k in LEVELS}
    days, there = close.index, close.notna().to_numpy()
    for j, s in enumerate(close.columns):
        k = int(np.argmax(there[:, j]))
        if not there[k, j] or k < 5 or k + WAIT >= len(days) or days[k + WAIT].year != year:
            continue                                                                        # already trading when this year's prices begin
        f = form.get(s)
        if f is None or not pd.Timedelta(0) <= days[k] - f <= pd.Timedelta(days=SOON):
            out[LEVELS[0]].append((s, days[k + WAIT]))
        else:
            out[LEVELS[1]].append((s, days[k + WAIT]))
    return {k: pd.DataFrame(v, columns=["symbol", "filed"]) for k, v in out.items()}


def main():
    last = pd.Timestamp(datetime.now(timezone.utc).date())
    names = hub.calendar("announcements")
    names = pd.DataFrame({"cik": names.cik.astype(str).str.zfill(10), "symbol": names.symbol, "day": pd.to_datetime(names.announced_date_et)})
    first = forms()
    form = match(first, names)
    form = form[~form.index.duplicated(keep="last")]
    print(len(first), "companies filed the form,", len(form), "of them later reported results under a ticker", flush=True)
    host, headers = sign_in(*keys())
    spy, years, g = L.spy_returns(host, headers, last), {}, np.random.default_rng(0)
    for y in range(2016, last.year + 1):
        around = set(g.permutation(sorted(set(names.symbol[names.day.dt.year == y])))[:1500])
        due = form.index[(form >= f"{y - 2}-06-01") & (form <= f"{y}-12-31")]
        close, dollars = L.prices(y, sorted(around | set(due)), host, headers, last, (7, 31))
        years[y] = (signals(close, y, form), close, dollars)
        print(y, {k: len(v) for k, v in years[y][0].items()}, close.shape[1], "stocks with prices |", ", ".join(years[y][0]["Split off"].symbol[:40]), flush=True)
    L.publish("spinoffs", "Companies split off from a bigger one", list(LEVELS), "Average gain over similar stocks in the six months that follow the first three, before fees",
              lambda opened: L.experiment(years, spy, opened, levels=LEVELS, main="Split off", hold=HOLD))


if __name__ == "__main__":
    main()
