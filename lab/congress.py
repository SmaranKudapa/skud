"""Is it worth copying members of Congress once their purchases are made public?

Written down on 23 December 2026, before any of this was run. Nothing below may be changed after seeing a result.

Why it might work   Members of Congress hear things early, and people have built whole funds on copying them.
Why it might not    They report up to 45 days later. A large study (Chen and Sacerdote, 2026) found they mostly do no better than the market.
Signal              Three different members of Congress, or their families, report buying the same company's stock within 30 days. The day counts
                    when the report was published, not when the trade was made. Options and yearly summaries are left out.
Trade               Buy at the close of the day after publication, hold 63 trading days. One trade per company per 90 days. The stock must trade
                    $10 million a day. Costs 0.1% each way.
Compared with       The 50 stocks most like it that day in trading volume, recent return and jumpiness.
Checks              costs, luck (p <= 1%), SPY, eras. 2016 to 2022.
Hidden years        2023 on, opened once and only on a pass: p <= 5% and the SPY rule again.
Also shown          One member, and two.

Both parties are treated the same and nothing is reported by person. For research on paper only.
Reports: ZipLime's congress-trading (CC0), from the House Clerk and Senate eFD. Prices: Alpaca.
"""
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from skud.alpaca import keys, sign_in

from . import hub, insiders as L

LEVELS, LIQUID, COST = (1, 2, 3), 1e7, 0.001


def purchases(d):
    """Shaped like the bosses' purchases, so the same grouping can be used."""
    d = d[(d.source_form == "ptr") & (d.transaction_type == "purchase") & (d.asset_category == "stock") & ~d.is_option.astype(bool) & (d.date_quality == "ok") & d.superseded_by.isna()]
    d = d.assign(symbol=d.ticker.map(hub.ticker, na_action="ignore"), who=d.bioguide_id.fillna(d.member_name), filed=pd.to_datetime(d.filing_date)).dropna(subset=["symbol", "who", "filed"])
    d = d[d.filed >= pd.to_datetime(d.transaction_date)]
    # Price and day are only there to spot share plans, which don't exist here, so every row gets its own.
    return pd.DataFrame({"cik": d.symbol.to_numpy(), "symbol": d.symbol.to_numpy(), "filed": d.filed.to_numpy(), "boss": d.who.to_numpy(), "price": 10.0 + np.arange(len(d)), "day": d.transaction_date.astype(str).to_numpy()})


def main():
    last = pd.Timestamp(datetime.now(timezone.utc).date())
    L.CACHE.mkdir(exist_ok=True)
    b = purchases(pd.concat([pd.read_parquet(hub.grab("datasets/ZipLime/congress-trading", f"data/trades/trades-{s}.parquet", L.CACHE / "congress.parquet")) for s in ("house", "senate")]))
    ev = {n: L.signals(b, n) for n in LEVELS}
    print(len(b), "purchases,", b.filed.min().date(), "to", b.filed.max().date(), {n: len(e) for n, e in ev.items()}, flush=True)
    names = hub.calendar("announcements")
    when = pd.to_datetime(names.announced_date_et).dt.year
    host, headers = sign_in(*keys())
    spy, years, g = L.spy_returns(host, headers, last), {}, np.random.default_rng(0)
    for y in range(2016, last.year + 1):
        mine = {n: e[e.filed.dt.year == y] for n, e in ev.items()}
        chosen = sorted(set(mine[1].symbol) | set(g.permutation(sorted(set(names.symbol[when == y])))[:1500]))
        years[y] = (mine, *L.prices(y, chosen, host, headers, last))
        print(y, {n: len(e) for n, e in mine.items()}, years[y][1].shape[1], "stocks with prices", flush=True)
    L.publish("congress", "Copying members of Congress", ["1 member", "2 members", "3 or more"], "Average gain over similar stocks in the three months after, before fees",
              lambda opened: L.experiment(years, spy, opened, levels=LEVELS, main=3, liquid=LIQUID, cost=COST))


if __name__ == "__main__":
    main()
