import gzip
import io
import urllib.error
import zipfile
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import pytest

from lab import get_filings as G, insiders as L
from skud import due


def world(seed, edge=0.0, bounce=0.0, names=150, per_year=40):
    """Made-up prices and signals. edge: daily gain after a signal. bounce: daily gain of ANY stock that fell a lot, signal or not."""
    g, years, spy = np.random.default_rng(seed), {}, []
    for y in range(2016, 2025):
        days = pd.bdate_range(f"{y - 1}-09-15", f"{y + 1}-04-20")
        mkt = pd.Series(np.random.default_rng(int(d.value // 10**9) % 2**31).normal(4e-4, .009) for d in days)
        R = mkt.to_numpy()[:, None] + g.normal(0, .02, (len(days), names))
        ev, inside = [], [k for k, d in enumerate(days) if d.year == y]
        level = np.cumsum(R, 0)
        if bounce:
            for t in range(60, len(days) - 1):
                fell = level[t - 1] - level[t - 60] < -0.2
                R[t] += fell * bounce
                level[t:] += (fell * bounce)[None, :] if fell.any() else 0
        for _ in range(per_year):
            t = int(g.choice(inside))
            j = int(np.argmin(level[t] - level[max(t - 60, 0)] + g.normal(0, .15, names))) if bounce else int(g.integers(names))
            R[t + 2:t + 65, j] += edge
            ev.append({"symbol": f"S{j}", "filed": days[t]})
        close = pd.DataFrame(100 * np.exp(np.cumsum(R, 0)), days, [f"S{j}" for j in range(names)])
        e = pd.DataFrame(ev)
        years[y] = ({1: e, 2: e, 3: e}, close, close * 0 + 5e6 * np.exp(g.normal(0, 1, names)))
        spy.append(pd.Series(mkt.to_numpy(), days)[str(y)])
    return years, pd.concat(spy)


def test_no_edge_no_pass_and_a_bounce_is_not_mistaken_for_knowledge():
    z = [L.experiment(*world(s))["z"] for s in range(6)]
    assert abs(np.mean(z)) < 1.3 and max(z) < 2.6
    b = [L.experiment(*world(s, bounce=.002)) for s in range(4)]
    assert np.mean([r["z"] for r in b]) < 1 and not any(r["sealed"] for r in b)


def test_a_real_edge_is_found_and_the_hidden_years_open_once():
    years, spy = world(1, edge=.002)
    r = L.experiment(years, spy)
    assert all(c["ok"] for c in r["checks"]) and r["sealed"]["ok"] and r["levels"][3]["ahead"] > .05
    assert L.experiment(years, spy, {"ok": False, "old": 1})["sealed"] == {"ok": False, "old": 1}


def test_trades_start_after_everyone_could_know():
    years, _ = world(2)
    _, close, dollars = years[2018]
    day = pd.Timestamp("2018-03-07")
    d, mine, _ = L.trades(pd.DataFrame([{"symbol": "S1", "filed": day}]), close, dollars)[0][0]
    assert d[0] == pd.Timestamp("2018-03-09") and len(d) == L.HOLD                       # filed Wed, bought Thu close, first gain Fri
    assert np.isclose(mine[0], close["S1"]["2018-03-09"] / close["S1"]["2018-03-08"] - 1, atol=1e-6)


def test_reading_filings_and_finding_groups(tmp_path, monkeypatch):
    sub = "ACCESSION_NUMBER\tFILING_DATE\tDOCUMENT_TYPE\tISSUERCIK\tISSUERTRADINGSYMBOL\n"
    own, tr = "ACCESSION_NUMBER\tRPTOWNERCIK\tRPTOWNER_RELATIONSHIP\n", "ACCESSION_NUMBER\tTRANS_DATE\tTRANS_CODE\tTRANS_SHARES\tTRANS_PRICEPERSHARE\tTRANS_ACQUIRED_DISP_CD\n"
    rows = [("a", "05-MAR-2018", "4", "1", "Director", "P", 2000, 10.0), ("b", "09-MAR-2018", "4", "2", "Officer", "P", 2000, 10.5), ("c", "12-MAR-2018", "4", "3", "Director,Officer", "P", 2000, 11.0),
            ("d", "13-MAR-2018", "4", "4", "TenPercentOwner", "P", 90000, 11.0), ("e", "06-MAR-2018", "4", "5", "Director", "S", 2000, 10.0), ("f", "06-MAR-2018", "4", "6", "Director", "P", 10, 10.0)]
    for i, day, form, boss, rel, code, n, p in rows:
        sub += f"{i}\t{day}\t{form}\t77\tabc\n"
        own += f"{i}\t{boss}\t{rel}\n"
        tr += f"{i}\t{day}\t{code}\t{n}\t{p}\t{'A' if code == 'P' else 'D'}\n"
    f = io.BytesIO()
    with zipfile.ZipFile(f, "w") as z:
        for name, text in (("SUBMISSION", sub), ("REPORTINGOWNER", own), ("NONDERIV_TRANS", tr)):
            z.writestr(name + ".tsv", text)
    monkeypatch.setattr(G, "OUT", tmp_path / "f.json.gz")
    asked = []

    def get(url):
        asked.append(url)
        if len(asked) == 3:
            raise urllib.error.HTTPError(url, 403, "", {}, None)
        return f.getvalue()
    today = datetime(2016, 8, 1).date()
    with pytest.raises(SystemExit):
        G.main("a@b.c", today, get, 0)
    G.main("a@b.c", today, get, 0)                                                              # carries on after the refusal, asking for nothing twice
    assert [u[-18:-12] for u in asked] == ["2015q4", "2016q1", "2016q2", "2016q2"]
    buys, seen = L.load((tmp_path / "f.json.gz").read_bytes())
    buys = buys[:3]
    assert sorted(buys.boss) == ["1", "2", "3"] and seen == {("ABC", 2018)} and "a@b.c" not in str(gzip.decompress(G.OUT.read_bytes()))
    assert [str(L.signals(buys, n).filed[0].date()) for n in (1, 2, 3)] == ["2018-03-05", "2018-03-09", "2018-03-12"]
    assert len(L.signals(buys.assign(price=10.0, day="x"), 3)) == 0                      # same price, same day: a share plan


def test_a_missed_run_is_still_owed():
    at = lambda h, m=0, d=23: datetime(2026, 12, d, h, m, tzinfo=timezone.utc)
    assert due.owed(at(6), at(7, 20)) and due.owed(at(1, 30), at(11)) and not due.owed(at(7, 30), at(12)) and not due.owed(at(22, 40, 22), at(1, 10))
