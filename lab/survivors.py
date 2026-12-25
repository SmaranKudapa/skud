"""Buying what kept working: does a published idea that still worked after everybody knew it go on working?

Written down on 25 December 2026. The list in fame.py had been seen before (how each idea did from its publication to 2022, all years together), but not what follows from choosing year by year. Nothing below may be changed after seeing a result.

Why it might work   Half of what a published idea earned is gone afterwards (McLean and Pontiff, 2016; Chen and Zimmermann). But some have good reasons to last, such as companies that buy back shares rather than issue them, and an idea that has
                    earned for years after publication has shown it.
Why it might not    Chen and Welch, "What Useful Alphas?" (2026): in big companies since 2005 the survivors look like luck.
Data                Open Source Asset Pricing (Chen and Zimmermann, 2022): about 200 ideas, best fifth of US stocks, big companies weighing more, by month.
Choice              Every January, from ideas with at least 60 months since the end of the year they were published: the 20 whose best fifth was most reliably ahead of the average fifth in those months (average over its standard error).
Holding             The best fifth of each of the 20, equal money, for a year. It starts in the first January with 60 such ideas.
Costs               Half the money bought and sold anew each quarter at 0.05%, which is 0.2% a year. The figures are for companies of all sizes that weigh by size, so they are kinder than what Skud would get.
Checks              costs (double, on the lead over the average fifth), luck (that lead by month, with the bar in ranked.py), the whole US market instead of SPY (Ken French's library), eras. To 2022.
Hidden years        2023 to 2025, opened once and only on a pass: the same luck bar would need a miracle in 36 months, so p <= 5%, and the market rule again.
Also shown          All ideas together, and the 20 that had done worst since publication.
If it passes        Skud would need company reports to do it itself. It has them for 1,000 companies (themes.py).
"""
import io
import math
import re
import urllib.request
import zipfile

import numpy as np
import pandas as pd

from skud import checks

from . import fame, ranked
from .insiders import publish

PICK, LEAST, MANY, FEE, SEALED, LATE = 20, 60, 60, .002 / 12, pd.Timestamp("2023-01-01"), .05


def score(x, start):
    """Average over its standard error, of the months before `start`. NaN with too few. x: one column per idea, already blank until it counts."""
    p = x[x.index < start]
    n = p.notna().sum()
    return (p.mean() / (p.std() / np.sqrt(n))).where(n >= LEAST)


def walk(lead, own, year):
    """Chosen each January with earlier months only. lead, own: months by idea. year: publication year of each idea."""
    after = lead.where(lead.index.year.to_numpy()[:, None] > year.reindex(lead.columns).to_numpy()[None, :])
    out = []
    for y in sorted(set(lead.index.year)):
        s = score(after, pd.Timestamp(y, 1, 1)).dropna().sort_values(kind="stable")
        if len(s) < MANY:
            continue
        on = lead.index.year == y
        out.append(pd.DataFrame({k + part: d.loc[on, names].mean(axis=1) for k, names in (("best", s.index[-PICK:]), ("all", s.index), ("worst", s.index[:PICK])) for part, d in (("", lead), ("_own", own))}))
    return pd.concat(out)


def market():
    """Ken French: the whole US market and short government bills, by month, in percent."""
    raw = urllib.request.urlopen(urllib.request.Request("https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/F-F_Research_Data_Factors_CSV.zip", headers={"User-Agent": "Mozilla/5.0"}), timeout=60).read()
    z = zipfile.ZipFile(io.BytesIO(raw))
    rows = [r.split(",") for r in z.read(z.namelist()[0]).decode("latin-1").splitlines() if re.match(r"^\d{6},", r)]
    d = pd.DataFrame(rows).astype(float)
    d.index = pd.to_datetime(d[0].astype(int).astype(str), format="%Y%m").dt.to_period("M")
    return pd.DataFrame({"market": d[1] + d[4], "bills": d[4]})


def stats(x, idle):
    grown = np.cumprod(1 + x)
    return {"yearly": float(grown[-1] ** (12 / len(x)) - 1), "sharpe": float((x - idle).mean() / (x - idle).std() * math.sqrt(12)), "drop": float((grown / np.maximum.accumulate(np.append(1, grown))[1:] - 1).min())}


def judge(d, m, need):
    k = d.index.to_period("M")
    lead, own = d.best.to_numpy() / 100 - FEE, d.best_own.to_numpy() / 100 - FEE
    s, idle = m.market.reindex(k).to_numpy() / 100, m.bills.reindex(k).to_numpy() / 100
    z = float(lead.mean() / lead.std() * math.sqrt(len(lead)))
    a, b, mix = stats(own, idle), stats(s, idle), stats((own + s) / 2, idle)
    alone, partner = a["yearly"] > b["yearly"] and a["sharpe"] >= 1.05 * b["sharpe"], mix["sharpe"] >= 1.1 * b["sharpe"] and mix["drop"] > b["drop"]
    two, good = float((lead - FEE).mean() * 12), int(sum(q.mean() > 0 for q in np.array_split(lead, 4)))
    return {"checks": [{"check": "costs", "ok": two > 0, "got": two}, {"check": "luck", "ok": bool(checks.tail(z) <= need), "got": checks.tail(z), "z": z, "need": need},
                       {"check": "spy", "ok": bool(alone or partner), "got": a["yearly"], "need": b["yearly"], "how": "alone" if alone else "partner" if partner else None, "mix_drop": mix["drop"], "spy_drop": b["drop"]},
                       {"check": "eras", "ok": good >= 3, "got": good}], "sharpe": round(a["sharpe"], 3), "market_sharpe": round(b["sharpe"], 3)}


def main():
    import openassetpricing
    a = openassetpricing.OpenAP()
    doc = a.dl_signal_doc("pandas").drop_duplicates("Acronym").set_index("Acronym")
    p = a.dl_port("quintiles_vw", "pandas")
    p["date"] = pd.to_datetime(p.date)
    p = p[p.port != "LS"]
    top = p[p.port == p.groupby("signalname").port.transform("max")].pivot_table(index="date", columns="signalname", values="ret")
    lead = fame.lead(p).unstack(0).reindex(top.index)
    names = [s for s in top.columns if s in doc.index and s in lead.columns]
    whole, m = (lambda last: walk(lead.loc[:last, names], top.loc[:last, names], doc.Year.astype(int))), market()
    early, need = whole("2022-12-31"), ranked.bar("survivors")

    def test(opened):
        res = {**judge(early, m, need), "unit": "months", "from": str(early.index[0].date()), "sealed": opened, "levels": {str(i): {"n": len(early), "ahead": float(early[k].mean() * 12 / 100)} for i, k in enumerate(("best", "all", "worst"))}}
        if all(k["ok"] for k in res["checks"]) and opened is None:
            r = judge(whole(None).pipe(lambda d: d[d.index >= SEALED]), m, LATE)
            res["sealed"] = {**r, "ok": bool(r["checks"][1]["ok"] and r["checks"][2]["ok"])}
        return res
    publish("survivors", "Published ideas that kept working", ["Kept working", "All ideas", "Stopped working"], "Gain over the average stock per year, before fees", test)


if __name__ == "__main__":
    main()
