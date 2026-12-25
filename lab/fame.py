"""What worked in the past, and kept working after everybody could read about it. A map for the researcher, not a test, so it doesn't count as a try.

Data    Open Source Asset Pricing (Chen and Zimmermann, 2022; openassetpricing.com): some 200 published ways to pick US stocks, rebuilt by a Federal Reserve economist and a colleague, with monthly results. Free to use.
Counted the way Skud could have done it: only buying (the best fifth, big companies weighing more), against the average of all five fifths, from the year after publication to the end of 2022. 2023 on is left out,
because those are Skud's hidden years and an idea picked by looking at them could never be tested fairly.
Luck    With 200 of them some look good by chance. So every figure is pulled towards the average of all, by as much as the whole list is noise (James and Stein, 1961).

python -m lab.fame    writes site/fame.json
"""
import io
import json
import urllib.request

import numpy as np
import pandas as pd

from skud.store import ROOT, now

RELEASE, END, LEAST = "Data-Release-2026.10", "2022-12-31", 60
READY = {"Price", "Trading"}                     # can be worked out from prices and volume, which Skud has


def load():
    """The list of ideas, and the monthly gain of each fifth, in percent. Read straight from the project's own store: its Python package needs an older pandas than Skud."""
    at = f"https://huggingface.co/datasets/OpenSourceAP/CrossSection/resolve/{RELEASE}/"
    doc = pd.read_csv(at + "SignalDoc.csv").drop_duplicates("Acronym").set_index("Acronym")
    raw = urllib.request.urlopen(urllib.request.Request(at + "Portfolios/Full%20Sets%20Alt/PredictorAltPorts_QuintilesVW.parquet", headers={"User-Agent": "Skud Research/1.0"}), timeout=300).read()
    p = pd.read_parquet(io.BytesIO(raw), columns=["signalname", "port", "date", "ret"])
    return doc, p.assign(date=pd.to_datetime(p.date), signalname=p.signalname.astype(str), port=p.port.astype(str))


def lead(p):
    """Monthly gain, in percent, of buying each signal's best fifth over the average fifth. p: signalname, port, date, ret."""
    p = p[p.port != "LS"]
    best = p.groupby("signalname").port.transform("max")
    top = p[p.port == best].set_index(["signalname", "date"]).ret
    return (top - p.groupby(["signalname", "date"]).ret.mean()).dropna()


def pull(m, se):
    """Pulls each average towards the common one, by the share of the spread that is noise."""
    noise, spread = float((se ** 2).mean()), float(m.var())
    real = max(spread - noise, 0)
    mid = float(np.average(m, weights=1 / se ** 2))
    return mid + real / (real + se ** 2) * (m - mid), mid


def table(x, doc):
    rows = []
    for s, g in x.groupby(level=0):
        if s in doc.index:
            g = g.droplevel(0)
            late = g[(g.index > f"{int(doc.Year[s])}-12-31") & (g.index <= END)]
            if len(late) >= LEAST:
                rows.append({"id": s, "what": doc.LongDescription[s], "who": f"{doc.Authors[s]}, {int(doc.Year[s])}", "data": doc["Cat.Data"][s], "months": len(late), "a_year": late.mean() * 12, "se": late.std() / len(late) ** .5 * 12,
                             "recent": g[(g.index > "2009-12-31") & (g.index <= END)].mean() * 12, "before": g[g.index <= f"{int(doc.SampleEndYear[s])}-12-31"].mean() * 12})
    d = pd.DataFrame(rows)
    d["z"] = d.a_year / d.se
    d["fair"], mid = pull(d.a_year, d.se)
    return d.sort_values("fair", ascending=False), mid


def main():
    doc, p = load()
    p = p[p.date <= END]
    d, mid = table(lead(p), doc)
    out = {"at": now(), "to": END, "signals": len(d), "average": round(mid, 2), "ahead": round(float((d.a_year > 0).mean()), 3), "before": round(float(d.before.mean()), 2),
           "best": [{k: round(v, 2) if isinstance(v, float) else v for k, v in r.items()} | {"ready": r["data"] in READY} for r in d.head(30).to_dict("records")],
           "ready": [{k: round(v, 2) if isinstance(v, float) else v for k, v in r.items()} for r in d[d.data.isin(READY)].head(15).to_dict("records")]}
    (ROOT / "site" / "fame.json").write_text(json.dumps(out, indent=0, ensure_ascii=False, default=str), encoding="utf-8")
    print("DOOR", out["signals"], "signals, average after publication", out["average"], "% a year, before", out["before"], "ahead", out["ahead"], dict(d.data.value_counts()))
    for part in ("best", "ready"):
        print("DOOR ==", part)
        for r in out[part]:
            print("DOOR", r["id"], "|", r["what"], "|", r["who"], "|", r["data"], "| after", r["a_year"], "z", r["z"], "| pulled", r["fair"], "| since 2010", r["recent"], "| in the study", r["before"])


if __name__ == "__main__":
    main()
