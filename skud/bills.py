"""What idle money earns: the average rate the US government pays on its short bills, month by month. Free, no key, public domain.

A strategy that waits for its moment holds cash meanwhile, and in a real account that cash can sit in a fund of these bills. Counting it as
nothing made every patient strategy look worse than it is.
"""
import json
import urllib.request

import numpy as np
import pandas as pd

URL = ("https://api.fiscaldata.treasury.gov/services/api/fiscal_service/v2/accounting/od/avg_interest_rates"
       "?fields=record_date,avg_interest_rate_amt&filter=security_desc:eq:Treasury%20Bills&sort=record_date&page[size]=1000")
FEE = 0.1            # percent a year, about what a fund of short bills charges


def rates():
    """{last day of the month: percent a year}"""
    with urllib.request.urlopen(urllib.request.Request(URL, headers={"User-Agent": "skud/1.0"}), timeout=60) as f:
        return {r["record_date"]: float(r["avg_interest_rate_amt"]) for r in json.load(f)["data"]}


def latest(keep):
    """Today's table, or the last one saved if the Treasury's site is down."""
    try:
        got = rates()
        keep.write_text(json.dumps(got))
        return got
    except (OSError, ValueError, KeyError):
        if not keep.exists():
            raise
        return json.loads(keep.read_text())


def daily(table, days):
    """Interest for each trading day. Uses only months that were over, and published, by then."""
    if not table:
        return np.zeros(len(days))
    s = pd.Series(table, dtype=float).sort_index()
    s.index = pd.to_datetime(s.index) + pd.Timedelta(days=10)
    s = s.reindex(s.index.union(days)).ffill().reindex(days).bfill()
    return np.maximum(s.to_numpy() - FEE, 0) / 100 / 252
