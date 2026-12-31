"""An attack on the end-of-the-month trade (monthend.py), with prices from somewhere else and code written separately. It shows numbers, it gives no pass, and it changes nothing about the rule or its follower.

Written down on 31 December 2026, before any of it was run on real prices. Nothing in this part may be changed after seeing a result.

Prices      Stocks: all US shares by size, day by day (Kenneth French's library, market and bill rate added). Bonds: made from the Treasury's 20-year yield, or the 30-year where there is none (FRED: DGS20, DGS30). Each day a new bond at par is bought and
            valued at the next day's yield, plus the interest of the days between. A day without a yield moves nothing and earns its interest later. No fund, no pay date, no adjusted price: what monthend_old.py had to correct can't happen here.
Rule        That of monthend.py, 2% apart at the sixth-last close, the loser from the fifth-last to the last close. Before costs.
Years       1962 to 1986, which nobody here has looked at, is the only new evidence. 1987 to 2002 and 2003 to 2022 repeat known years from another source. 2023 on is never read.
Counted     "ahead": the gain less what the same side made in four days on average over the 250 trading days before the signal, so that no later day is used.
Four questions, each with a t (average over its standard error, one row a month)
  1 plain     Is "ahead" above nothing, in months with a trade?
  2 other     Is it more than the same rule ending 5 to 16 trading days later makes on average, month by month? Those days hold the give-back.
  3 middle    The same, but only 12 to 16 days later, which is after the give-back and before the next month's end.
  4 signal    Is it more than the same side makes in the last four days of ALL months? If not, the calendar does the work (bonds and stocks are both known to rise at a month's end) and not who fell behind.
Read as     A stretch holds if questions 1, 3 and 4 all have t of 1.65 or more. The claim "three separate stretches" needs 1987 to 2002 to hold here too. 1962 to 1986 holding would be strong support; not holding is what the study says of the years before
            1997 and destroys nothing by itself.
Also shown  Stocks and bonds apart, the median, without the five best months, without October 1987, stretches of five years.

Result, added afterwards (31 December 2026). 2003 to 2022 holds: 0.78% (t 4.2), 0.54% above the calendar (t 2.9). 1987 to 2002 does not by the reading above: 0.46% (t 2.0), but only 0.21% above the calendar (t 0.9). 1962 to 1986: 0.12% (t 0.9).
            Looked at later, so weaker: all of it comes from buying STOCKS that fell behind (2003 to 2022: 1.82%, against -0.29% in other months). Bonds that fell behind made no more than bonds make at every month's end, in all three stretches.

python -m lab.monthend_doubt        no key needed. With a folder that holds ff.zip, DGS20.csv and DGS30.csv it reads those instead
"""
import io
import sys
import urllib.request
import zipfile

import numpy as np
import pandas as pd

LAST = pd.Timestamp("2022-12-31")
FRED = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={}&cosd=1962-01-01&coed=2022-12-31"
FRENCH = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/F-F_Research_Data_Factors_daily_CSV.zip"
STRETCHES = (("1962", "1986"), ("1987", "2002"), ("2003", "2022"))
SHIFTS = (0, *range(5, 17))


def par(y0, y1, days, years):
    """Gain of a bond bought at par with yield y0 (in %), `days` later at yield y1. Half-yearly coupons."""
    c, y = y0 / 100, y1 / 100
    n, f = 2 * years, (1 + y / 2) ** (2 * days / 365.25)
    clean = c / y * (1 - (1 + y / 2) ** -n) + (1 + y / 2) ** -n
    return clean * f - 1


def bond(yields, days):
    """Daily gains on `days`. yields: {years: series in %}, the first that has both ends is used."""
    out = pd.Series(np.nan, days)
    for years, y in yields.items():
        y = y.reindex(days).dropna()
        gap = np.diff(y.index.to_numpy()).astype("timedelta64[D]").astype(int)
        g = pd.Series(par(y.to_numpy()[:-1], y.to_numpy()[1:], gap, years), y.index[1:])[gap <= 10]
        out = out.fillna(g)
    return out.fillna(0)


def windows(r, gap=.02):
    """One row a month: the gap, the side bought (0 or 1), and `ahead` for each shift, NaN without a trade. r: daily gains, two columns."""
    x, days = r.to_numpy(), r.index
    level = np.log1p(x).cumsum(0)
    end = np.flatnonzero(days.month.to_numpy()[1:] != days.month.to_numpy()[:-1])                  # the place of each month's last day
    rows = []
    for a, b in zip(end, end[1:]):
        if b - a < 15 or a < 260 or b + 16 >= len(x):
            continue
        row = {"month": days[b], "last4": np.expm1(level[b] - level[b - 4])}
        for s in SHIFTS:
            t = b - 5 + s
            made = np.expm1(level[t] - level[a + s])
            side, usual = int(made[0] > made[1]), x[t - 249:t + 1].mean(0) * 4
            got = np.expm1(level[t + 5] - level[t + 1]) - usual
            row[s] = got[side] if abs(made[0] - made[1]) >= gap else np.nan
            if s == 0:
                row |= {"side": side, "gap": made[0] - made[1], "usual": usual}
        rows.append(row)
    return pd.DataFrame(rows).set_index("month")


def t(v):
    v = np.asarray(v, float)
    v = v[np.isfinite(v)]
    return (float(v.mean()), float(v.mean() / v.std(ddof=1) * len(v) ** .5), len(v)) if len(v) > 5 else (np.nan, np.nan, len(v))


def questions(w):
    """The four questions: {name: (average, t, months)}."""
    now = w[0]
    later = lambda some: w[list(some)].fillna(0).mean(axis=1)
    all4 = np.vstack(w.last4) - np.vstack(w.usual)
    calendar = all4.mean(0)[w.side.to_numpy()]
    return {"plain": t(now), "other": t(now.fillna(0) - later(range(5, 17))), "middle": t(now.fillna(0) - later(range(12, 17))), "signal": t(now - calendar)}


def read(folder=None):
    """folder: where ff.zip, DGS20.csv and DGS30.csv lie already, for machines whose Python FRED doesn't answer."""
    web = lambda u: urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "skud research script"}), timeout=120).read()
    get = (lambda u: open(f"{folder}/{'ff.zip' if 'french' in u else u.split('id=')[1][:5] + '.csv'}", "rb").read()) if folder else web
    text = zipfile.ZipFile(io.BytesIO(get(FRENCH)))
    lines = [q.split(",") for q in text.read(text.namelist()[0]).decode("latin1").splitlines() if q[:8].isdigit() and "19620101" <= q[:8] <= "20221231"]
    stocks = pd.Series([(float(q[1]) + float(q[4])) / 100 for q in lines], pd.to_datetime([q[0].strip() for q in lines]))
    y = {n: pd.read_csv(io.BytesIO(get(FRED.format(f"DGS{n}"))), index_col=0, parse_dates=True, na_values=["."]).iloc[:, 0] for n in (20, 30)}
    return pd.DataFrame({"stocks": stocks, "bonds": bond(y, stocks.index)})[:LAST]


def main():
    r = read(*sys.argv[1:2])
    w = windows(r)
    show = lambda q: f"{100 * q[0]:+.2f}% (t {q[1]:.1f}, {q[2]})"
    for a, b in STRETCHES:
        k = w[a:b]
        print(f"::notice::DOUBT {a} to {b}", {n: show(q) for n, q in questions(k).items()}, "| stocks bought", show(t(k[0][k.side == 1 - 1])), "| bonds bought", show(t(k[0][k.side == 1])), "| median", f"{100 * k[0].median():+.2f}%",
              "| without the five best", show(t(k[0].dropna().sort_values()[:-5])), "| later", {s: round(100 * float(k[s].mean()), 2) for s in SHIFTS[1:]})
    print("::notice::DOUBT without October 1987", show(t(w["1987":"2002"][0].drop(w.loc["1987-10"].index))), "| five years", {f"{y}": show(t(w[str(y):str(y + 4)][0])) for y in range(1963, 2023, 5)})


if __name__ == "__main__":
    main()
