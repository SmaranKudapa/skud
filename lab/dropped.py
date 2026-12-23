"""Do stocks bounce after being thrown out of a big index?

Written down on 23 December 2026, before any of this was run. Nothing below may be changed after seeing a result.

Why it might work   Funds that copy an index must sell a stock the day it leaves, whatever the price. "Nixed" (Research Affiliates, 2024) found that
                    dropped stocks beat the market for years afterwards.
Why it might not    Others have found that the price effect of index changes has nearly vanished since 2010.
Signal              A stock leaves the S&P 500, 400 or 600. Left out: stocks moving up to a bigger one of the three, and changes whose stated
                    reason is a takeover or merger, which was public at the time.
Trade               Day 0 is the day the change takes effect. Buy at the next close and hold 126 trading days. The stock must trade $2 million a
                    day. Costs 0.25% each way.
Compared with       The 50 stocks most like it that day in trading volume, recent return and jumpiness: dropped stocks have usually fallen.
Checks              costs, luck (p <= 1%), SPY, eras. 2016 to 2022.
Hidden years        2023 on, opened once and only on a pass: p <= 5% and the SPY rule again.
Also shown          Stocks that joined one of the three without coming down from a bigger one. For understanding only.
Weak spot           The lists of changes are kept by Wikipedia's editors, and the one for the S&P 600 is thin before 2020.

Changes: Wikipedia (CC BY-SA 4.0). Prices: Alpaca.
"""
import re
import urllib.parse
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from skud.alpaca import keys, sign_in

from . import hub, insiders as L
from .attention import patient

SIZE, HOLD, NEAR = {500: 3, 400: 2, 600: 1}, 126, 10
LEVELS = ("Joined", "Dropped")
MONTHS = "January|February|March|April|May|June|July|August|September|October|November|December"
TAKEOVER = re.compile(r"acqui|merg|takeover|taken private|bought|purchase", re.I)


def plain(cell):
    """Text of a wiki table cell."""
    cell = re.sub(r"<ref[^>]*/>|<ref.*?</ref>|<!--.*?-->", "", cell, flags=re.S)
    cell = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", cell)
    cell = re.sub(r"\{\{[^{}|]*\|(?:[^{}]*\|)?([^{}|]*)\}\}", r"\1", cell)
    return re.sub(r"^\s*(?:(?:rowspan|colspan|style|class|align|data-sort-value)\s*=\s*(?:\"[^\"]*\"|\S+)\s*)+\|", "", cell).strip()


def changes(wikitext):
    """Rows of (day, joined, left, reason) from a table with the columns date, ticker, name, ticker, name, reason. Cells can span rows."""
    out, open_ = [], {}
    for row in re.split(r"\n\|-[^\n]*", wikitext):
        body = re.sub(r"<ref[^>]*/>|<ref.*?</ref>|<!--.*?-->", "", row, flags=re.S)
        cells = [c for line in re.findall(r"^\|\|?(?![-}+])(.*(?:\n(?![|!]).*)*)", body, re.M) for c in line.split("||")]
        full, k = [], 0
        for col in range(6):
            left, text = open_.get(col, (0, ""))
            if left > 0:
                open_[col] = (left - 1, text)
                full.append(text)
            elif k < len(cells):
                span = re.search(r"rowspan\s*=\s*\"?(\d+)", cells[k])
                text = plain(cells[k])
                k += 1
                open_[col] = (int(span.group(1)) - 1 if span else 0, text)
                full.append(text)
        if len(full) >= 5 and (d := re.search(rf"(?:{MONTHS}) \d{{1,2}}, \d{{4}}", full[0])):
            out.append((pd.Timestamp(d.group(0)), hub.ticker(full[1]), hub.ticker(full[3]), full[5] if len(full) > 5 else ""))
    return pd.DataFrame(out, columns=["day", "joined", "left", "why"]).astype({"day": "datetime64[ns]", "why": str})


def signals(tables):
    """tables: {index: changes}. Who joined and who was dropped, without moves up and takeovers."""
    a = pd.concat([t.assign(size=SIZE[i]) for i, t in tables.items()])
    joined, left = a.dropna(subset=["joined"]), a.dropna(subset=["left"])

    def other(rows, col, pool, col2, bigger):
        """Whether the same ticker is on the other side of a change at a bigger index within 10 days."""
        hit = []
        for s, d, z in zip(rows[col], rows.day, rows["size"]):
            q = pool[(pool[col2] == s) & ((pool.day - d).abs() <= pd.Timedelta(days=NEAR))]
            hit.append(bool((q["size"] > z).any()) if bigger else False)
        return np.array(hit, bool)
    down = joined[~other(joined, "joined", left, "left", True)]
    gone = left[~other(left, "left", joined, "joined", True) & ~left.why.str.contains(TAKEOVER).to_numpy(bool)]
    make = lambda x, col: pd.DataFrame({"symbol": x[col].to_numpy(), "filed": x.day.to_numpy()}).drop_duplicates().sort_values("filed").reset_index(drop=True)
    return {"Joined": make(down, "joined"), "Dropped": make(gone, "left")}


def tables():
    get = lambda **k: patient("https://en.wikipedia.org/w/api.php?" + urllib.parse.urlencode({"format": "json", "formatversion": 2, "redirects": 1, **k}))
    out = {}
    for size in SIZE:
        best = pd.DataFrame()
        found = [x["title"] for x in get(action="query", list="search", srsearch=f"changes to S&P {size} components list", srlimit=8)["query"]["search"]]
        for title in dict.fromkeys([f"List of S&P {size} companies", *(t for t in found if str(size) in t)]):
            t = changes(get(action="parse", page=title, prop="wikitext")["parse"]["wikitext"])
            print(size, title, len(t))
            best = t if len(t) > len(best) else best
        out[size] = best
    return out


def main():
    last = pd.Timestamp(datetime.now(timezone.utc).date())
    ev = signals(tables())
    print({k: v.filed.dt.year.value_counts().sort_index().to_dict() for k, v in ev.items()}, flush=True)
    names = hub.calendar("announcements")
    when = pd.to_datetime(names.announced_date_et).dt.year
    host, headers = sign_in(*keys())
    spy, years, g = L.spy_returns(host, headers, last), {}, np.random.default_rng(0)
    for y in range(2016, last.year + 1):
        mine = {k: v[v.filed.dt.year == y] for k, v in ev.items()}
        chosen = sorted({s for v in mine.values() for s in v.symbol} | set(g.permutation(sorted(set(names.symbol[when == y])))[:1500]))
        years[y] = (mine, *L.prices(y, chosen, host, headers, last, (7, 31)))
        print(y, {k: len(v) for k, v in mine.items()}, years[y][1].shape[1], "stocks with prices", flush=True)
    L.publish("dropped", "Stocks thrown out of a big index", list(LEVELS), "Average gain over similar stocks in the six months after, before fees",
              lambda opened: L.experiment(years, spy, opened, levels=LEVELS, main="Dropped", hold=HOLD))


if __name__ == "__main__":
    main()
