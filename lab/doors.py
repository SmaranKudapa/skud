"""Looks inside a data source before anything is built on it.   python -m lab.doors"""
from . import dropped

if __name__ == "__main__":
    t = dropped.tables()
    for size, d in t.items():
        print("LOOK", size, len(d), d.day.dt.year.value_counts().sort_index().to_dict(), "| missing tickers", int(d.joined.isna().sum()), int(d.left.isna().sum()))
        print("LOOK", d[(d.day >= "2020-06-01") & (d.day < "2021-01-01")].head(12).assign(why=d.why.str[:80]).to_string().replace("\n", "\nLOOK "))
    for k, v in dropped.signals(t).items():
        print("LOOK", k, len(v), v.filed.dt.year.value_counts().sort_index().to_dict(), v[(v.filed >= "2019-01-01") & (v.filed < "2020-07-01")].symbol.tolist())
