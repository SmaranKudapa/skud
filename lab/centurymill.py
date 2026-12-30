"""The century mill: the rotation mill's question, asked of a hundred years.

Written down on 29 December 2026, before the first formula was run. The steps are in sieve.py and are never changed after seeing a result.

Why        The rotation mill has real funds, but only since 2003. Professor French's library has the daily return of 49 US industries since July 1926. With forty years to sort and thirty for the exam, a small steady lead can be told from luck, which nothing else here can do.
What a pass means     That the pattern is real among industries. NOT that it can be bought: nobody could trade whole industries at 0.05% before 2000, and small industries weigh as much here as large ones. A formula that passes goes into pickmill.txt under the same words, where funds that exist decide.
Known      Industries that did well in the last month to year go on doing so (Moskowitz and Grinblatt 1999, Gao, Li and others 2026). Zarattini and Antonacci (2025) time 48 industries on this same data: 18% a year from 1926, but on funds since 2005 7.7% against SPY's 10%. So known ideas are only here to be compared with.
Formulas   lab/centurymill.txt, one a line: name | direction | how many to hold (of 49) | days held | formula | why. Blocks as in mill.txt. Letters: r (the day's return), m (the average return of all that day), c (what one dollar has become).
Trade      As in pickmill.py: chosen at the close, bought at the NEXT close, 0.05% each way. The day in between matters here: in old prices small companies followed a day late, which looks like a pattern and can't be traded.
Judged on  The lead over all industries in equal parts, after taking out how much stronger or weaker the pick moves with them.
Step 1     1928 to 1967.   Step 2   1968 to 1999.   Step 3   2000 on: 1% luck and the SPY rule against the whole US market.

Returns: Kenneth R. French, Data Library. Downloaded for each run, never saved in the repo.
"""
import io
import re
import sys
import time
import urllib.request
import zipfile

import numpy as np
import pandas as pd

from skud import checks
from skud.store import ROOT

from . import mill as M, pickmill as P, sieve as S

LIST, KEPT, SHOWN = ROOT / "lab" / "centurymill.txt", ROOT / "data" / "centurymill.json", ROOT / "site" / "centurymill.json"
FIELDS = ("name", "way", "best", "hold", "rule", "why")
START, EXAM, HIDDEN = pd.Timestamp("1928-01-01"), pd.Timestamp("1968-01-01"), pd.Timestamp("2000-01-01")
LIBRARY = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/"


def test(x):
    if not 2 <= int(x["best"]) <= 13 or not 1 <= int(x["hold"]) <= 60:
        raise ValueError(f"{x['name']}: odd number or days")
    M.check(x["rule"])
    if set(re.findall(r"\b(?:o|h|l|v|w|adv)\b", x["rule"])):
        raise ValueError(f"{x['name']}: only r, m and c are known here")


def lines(text):
    return S.lines(text, FIELDS, test)


def read(raw):
    """The first table of one of the library's daily files: the value-weighted returns, in percent. -99.99 means unknown."""
    text = zipfile.ZipFile(io.BytesIO(raw))
    text = text.read(text.namelist()[0]).decode("latin-1").splitlines()
    head = next(i for i, x in enumerate(text) if x.startswith(",") or x.strip().startswith(","))
    body = []
    for x in text[head + 1:]:
        if not re.match(r"\s*\d{8}\s*,", x):
            break
        body.append([v.strip() for v in x.split(",")])
    d = pd.DataFrame(body, columns=["day"] + [v.strip().lower() for v in text[head].split(",")[1:]])
    d.index = pd.to_datetime(d.pop("day"), format="%Y%m%d")
    d = d.astype(float)
    return d.where(d > -99) / 100


def fetch(name):
    for wait in (3, 15, None):
        try:
            return urllib.request.urlopen(urllib.request.Request(LIBRARY + name, headers={"User-Agent": "Mozilla/5.0"}), timeout=120).read()
        except OSError:
            if wait is None:
                raise
            time.sleep(wait)


def steps(r, idle, whole):
    grown = (1 + r.fillna(0)).cumprod().where(r.notna())
    own = {k: pd.DataFrame({x: grown[k] for x in "ohlc"}) for k in r}

    def part(x, a, b):
        return P.look({**x, "funds": list(r)}, own, r, idle, a, b)

    def first(x):
        d = part(x, START, EXAM)
        return (P.seen(d), d.extra - d.fee) if len(d) > 5000 else f"only {len(d)} days"

    def exam(x):
        d = part(x, EXAM, HIDDEN)
        return P.seen(d) if len(d) > 5000 else f"only {len(d)} days"

    def hidden(x):
        d = part(x, HIDDEN, pd.Timestamp("2100-01-01"))
        s, (ok, said) = P.seen(d), checks.beats_spy(d.own.to_numpy(), whole.reindex(d.index).fillna(0).to_numpy(), idle.reindex(d.index).to_numpy())
        return {**s, "spy": ok, "yearly": round(said["got"], 4), "ok": bool(s["p"] <= .01 and s["ahead"] > 0 and ok)}
    return first, exam, hidden


def load():
    r, f = read(fetch("49_Industry_Portfolios_daily_CSV.zip")), read(fetch("F-F_Research_Data_Factors_daily_CSV.zip"))
    r = r[r.index.isin(f.index)]
    f = f.reindex(r.index)
    print("CHECK", r.shape, str(r.index[0])[:10], "to", str(r.index[-1])[:10], "| known in 1928:", int(r.loc["1928"].notna().all().sum()), "in 1970:", int(r.loc["1970"].notna().all().sum()), "| the whole market a year:", round(float((f["mkt-rf"] + f.rf).mean() * 252), 3), flush=True)
    return steps(r, f.rf, f["mkt-rf"] + f.rf)


def main():
    S.run("a year", lines(LIST.read_text(encoding="utf-8")), KEPT, SHOWN, load)


if __name__ == "__main__":
    main() if len(sys.argv) < 2 else print(len(lines(LIST.read_text(encoding="utf-8"))), "formulas, all readable")
