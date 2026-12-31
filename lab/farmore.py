"""The end of the month in two more countries, Australia and Switzerland: the past of markets that had no part in finding it.

Written down on 31 December 2026, before this rule was run on any year of these markets. Nothing below may be changed after seeing a result. Only the first and last day and the number of days a year of each series had been looked at.

Why         The trade held in America (monthend.py, monthend_old.py), and in Japan and Europe up to 2022 (farshares.py). From 2023 on those two were ahead but not surely. Both new countries make people save for old age in funds of shares and bonds
            that have to stay near a fixed mix, and those funds are among the largest in the world for the size of the country. So the reason given says that it must be there too.
Which       Every country was taken for which shares AND government bonds are free, need no key, are given day by day and still arrive. Britain, Canada and Sweden give their yields but no daily share prices, Korea wants a key, Brazil stopped in 2019. None of them
            was looked at any further.
Australia   From January 1995: all shares of Australia, Hong Kong, New Zealand and Singapore (Ken French's library, "Asia Pacific ex Japan", in dollars, payouts included, turned into Australian dollars with the Federal Reserve's daily rate) and a ten-year Australian
            government bond, from the Reserve Bank of Australia's daily yields. Only part of these shares is Australian, which blurs it.
Switzerland From January 1998, before which there was one yield a week: the SPI, all Swiss shares with payouts, and a ten-year bond of the Confederation, from the daily yields. Both from the Swiss National Bank, in francs.
            Swiss shares are also a part, about a seventh, of farshares.py's Europe. The bonds and the currency are not.
Rule        That of farshares.py, by its own code: 2% apart at the sixth-last close, the one that did worse from the next close to the month's last. Half the money for each market.
Known years Up to 2022. To go on, all of: ahead at double costs (0.2% a trade), luck at most 5% by the straight check (months against the same rule 5 to 16 days later), ahead in 3 of 4 stretches.
Hidden      January 2023 on, opened once and only on a pass. Three ideas of this kind have opened these years elsewhere (monthend, farshares, abroad), and markets move together. So ledger.py's bar for three related looks: luck at most 2%, ahead at normal costs.
            About 50 trades: at the size seen until 2022 that is passed about 1 time in 4, so a no there proves little.
What follows, fixed now
            Both countries go into the trial of 2027 (monthend_world.py) whatever comes out here. Choosing the countries by their past would make the trial look better than it is.
            Known years above 30% luck: the page and lab/ideas-stocks.md say that it wasn't found there.
Also shown  As in farshares.py: each market alone, months in which America's rule was quiet or opposite, the bonds' last three days in all months.

Sources, all free and without a key: Ken French's library, Federal Reserve (FRED), Reserve Bank of Australia, Swiss National Bank.
"""
import io

import pandas as pd

from . import clock as C, farshares as A, ledger
from .insiders import publish

NEED, RELATED = .05, 3
LATE = ledger.bar(RELATED)
RBA = "https://www.rba.gov.au/statistics/tables/"
SNB = "https://data.snb.ch/api/cube/{}/data/csv/en?dimSel={}&fromDate=1988-01-01"
NAMES = {"all": "Australia and Switzerland", "australia": "Australia and neighbours", "swiss": "Switzerland", "own": "America's rule quiet or opposite", "bonds": "Bonds' last three days, all months"}


def snb(raw):
    """The last column of one of the Swiss National Bank's files, by day. Days without a number are left out."""
    rows = [x.replace('"', "").split(";") for x in raw.decode("utf-8-sig").splitlines()]
    s = pd.Series({pd.Timestamp(x[0]): x[-1] for x in rows if x[0][:4].isdigit()})
    return pd.to_numeric(s, errors="coerce").dropna().sort_index()


def rba(raw, name="FCMYGBAG10D"):
    """One series of a table of the Reserve Bank of Australia."""
    rows = [x.split(",") for x in raw.decode("utf-8-sig").splitlines()]
    k = next(x for x in rows if x[0] == "Series ID").index(name)
    s = pd.Series({pd.to_datetime(x[0], format="%d-%b-%Y"): x[k] for x in rows if x[0][:2].isdigit() and len(x) > k})
    return pd.to_numeric(s, errors="coerce").dropna().sort_index()


def rba_old(raw, name="FCMYGBAG10D"):
    """The same from the table of 1995 to 2013, an old Excel file (needs xlrd)."""
    for d in pd.read_excel(io.BytesIO(raw), sheet_name=None, header=None).values():
        at = [(i, j) for i in range(min(15, len(d))) for j in range(d.shape[1]) if str(d.iat[i, j]).strip() == name]
        if at:
            i, j = at[0]
            s = pd.Series(pd.to_numeric(d.iloc[i + 1:, j], errors="coerce").to_numpy(), pd.to_datetime(d.iloc[i + 1:, 0], errors="coerce"))
            return s[s.index.notna()].dropna().sort_index()
    raise ValueError("the old Australian table has no ten-year yield")


def swiss():
    s, one = snb(A.get(SNB.format("capchstocki", "D0(GDR)"))), pd.Series(1.0, [pd.Timestamp("1960-01-01")])
    return A.pair(s.pct_change().dropna(), one, snb(A.get(SNB.format("rendeiduebd", "D0(CHF),D1(10J)")))["1998-01-01":])


def australia(old=True):
    y = rba(A.get(RBA + "csv/f2-data.csv"))
    if old:
        first = rba_old(A.get(RBA + "xls-hist/f02dhist.xls"))
        y = pd.concat([first[first.index < y.index[0]], y])
    return A.pair(A.shares("Asia_Pacific_ex_Japan_3_Factors_Daily_CSV.zip"), 1 / A.fred("DEXUSAL"), y)


def experiment(pairs, america, opened=None):
    first, end = min(c.index[0] for c in pairs.values()), max(c.index[-1] for c in pairs.values()) + pd.Timedelta(days=1)
    res = A.judge(pairs, america, first, C.SEALED, NEED, True) | {"unit": "trades", "from": str(first.date()), "sealed": opened}
    if all(c["ok"] for c in res["checks"]) and opened is None:
        s = A.judge(pairs, america, C.SEALED, end, LATE, False)
        res["sealed"] = {**s, "ok": bool(s["checks"][0]["ok"] and s["checks"][1]["ok"])}
    return res


def main():
    pairs, america = {"australia": australia(), "swiss": swiss()}, A.markets()[1]
    for k, c in {**pairs, "america": america}.items():
        print("CHECK", k, "from", c.index[0].date(), "to", c.index[-1].date(), "| days", len(c), "| days without a move of shares, of bonds", int((c.spy.pct_change() == 0).sum()), int((c.tlt.pct_change() == 0).sum()))
    publish("farmore", "The end of the month in Australia and Switzerland", list(NAMES.values()), "What the one that did worse then made in four days, compared with usual", lambda opened: experiment(pairs, america, opened))


if __name__ == "__main__":
    main()
