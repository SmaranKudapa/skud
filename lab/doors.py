"""Looks inside a data source before anything is built on it.   python -m lab.doors"""
import json
import urllib.request

import pandas as pd

from . import hub

WHO = hub.WHO


def ask(url, data=None, **more):
    r = urllib.request.Request(url, data=json.dumps(data).encode() if data else None, headers={**WHO, **more})
    with urllib.request.urlopen(r, timeout=90) as f:
        return f.read()


def look(name, get):
    try:
        print("LOOK OPEN  ", name, str(get())[:1500].replace("\n", " / "), flush=True)
    except Exception as e:
        print("LOOK CLOSED", name, repr(e)[:200], flush=True)


def catalogue():
    import pyarrow.parquet as pq
    fs = [f for f in hub.files("open-edgar-sec/filing-catalog") if f.startswith("filing_targets/")]
    out = []
    for f in fs[-3:]:
        d = pq.read_table(hub.grab("datasets/open-edgar-sec/filing-catalog", f, "/tmp/c.parquet"), columns=["source_cik", "form", "filing_date"]).to_pandas()
        out.append((f[-13:], len(d), d.source_cik.min(), d.source_cik.max(), d.filing_date.max()))
    for f in fs[:: max(1, len(fs) // 12)]:
        d = pq.read_table(hub.grab("datasets/open-edgar-sec/filing-catalog", f, "/tmp/c.parquet"), columns=["source_cik", "form", "filing_date"]).to_pandas()
        out.append((f[-13:], d.source_cik.min(), d.source_cik.max()))
    return len(fs), out


def hubs(q):
    return [(x["id"], x.get("lastModified", "")[:10], x.get("downloads")) for x in json.loads(ask(f"https://huggingface.co/api/datasets?search={q}&sort=downloads&direction=-1&limit=20&full=true"))]


def peek(name, only=None):
    fs = hub.files(name)
    say = [name, len(fs), fs[:12]]
    import pyarrow.parquet as pq
    for f in [x for x in fs if only is None or only in x][:3]:
        p = pq.ParquetFile(hub.grab("datasets/" + name, f, "/tmp/p.parquet"))
        d = p.read_row_group(0).to_pandas()
        say += ["ROWS", f, p.metadata.num_rows, [(c.name, str(c.type)[:20]) for c in p.schema_arrow], d.iloc[len(d) // 2].astype(str).str[:60].to_dict()]
        when = [c for c in d.columns if "date" in c.lower()]
        full = p.read(columns=when).to_pandas()
        say += [{c: (str(full[c].min())[:10], str(full[c].max())[:10]) for c in when}]
    return say


if __name__ == "__main__":
    import pyarrow.parquet as pq
    for side in ("house", "senate"):
        d = pd.read_parquet(hub.grab("datasets/ZipLime/congress-trading", f"data/trades/trades-{side}.parquet", "/tmp/t.parquet"))
        print("LOOK", side, len(d), {c: str(t)[:12] for c, t in d.dtypes.items()})
        for r in d.sample(2, random_state=1).astype(str).to_dict("records"):
            print("LOOK row", {k: str(v)[:50] for k, v in r.items()})
        for c in d.columns:
            if d[c].nunique() < 14:
                print("LOOK", c, d[c].value_counts(dropna=False).to_dict())
        print("LOOK years", pd.to_datetime(d.filing_date).dt.year.value_counts().sort_index().to_dict())
    fs = [f for f in hub.files("open-edgar-sec/filing-catalog") if f.startswith("filing_targets/")]
    got = []
    for f in fs[820:]:
        d = pq.read_table(hub.grab("datasets/open-edgar-sec/filing-catalog", f, "/tmp/c.parquet"), columns=["source_cik", "form", "filing_date"]).to_pandas()
        got.append(d[d.form == "10-12B"])
    d = pd.concat(got).sort_values("filing_date").drop_duplicates("source_cik")
    p = pq.read_table(hub.grab("datasets/open-edgar-sec/filing-catalog", "company_profiles.parquet", "/tmp/c.parquet"), columns=["cik", "identity", "listings", "fetched_at"]).to_pandas().set_index("cik")
    print("LOOK forms", len(d), d.filing_date.str[:7].value_counts().sort_index().tail(16).to_dict(), "| profiles", p.fetched_at.max())
    for c, day in d[d.filing_date >= "2025-06-01"][["source_cik", "filing_date"]].itertuples(index=False):
        r = p.loc[c] if c in p.index else None
        print("LOOK new", day, c, r is not None and (r["identity"]["name"], [(x["ticker"], x["exchange"]) for x in r["listings"]]))
