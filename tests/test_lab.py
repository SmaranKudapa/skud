import gzip
import io
import json
import urllib.error
import zipfile
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import pytest
 
from lab import (aishares, favourites, clouds, coach, mentions, proof, recorder, revolving, crashday, habits, lastmonth, leaders, neighbours, ranked, tugofwar, airports, attention as AT, auctions, bets, bettors, breakout, buybacks, charts, clock, club, congress, crops, december, dips, dividends, dropped, expiry, fear, gas, get_filings as G, heat, inflation, insiders as L, later, live, minutes, degrees, degrees_price, monthend, moon, mortgages, patient, peak, polls, pump, quakes, screened, ships, wet_month, words, rain,
                 opening, spinoffs, storms, surprise, teams, themes, timing as T, watch, wording, worldquant as Q)
from skud import big, bills, checks, market, strategy, team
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


def test_page_view_jumps_wait_a_day_and_then_go_quiet():
    days = pd.date_range("2016-01-01", periods=300)
    v = pd.DataFrame({"AAA": 1000.0, "TINY": 10.0}, days)
    v.iloc[100:107] *= 5
    v.iloc[130:137] *= 5                                                                        # inside the quiet 60 days
    j = AT.jumps(v, 3)
    assert list(j.symbol) == ["AAA"] and days[102] < j.filed[0] <= days[107]
    k = int((j.filed[0] - days[0]).days) - 1
    assert v.AAA[:k + 1].iloc[-7:].sum() >= 3 * 7000 > v.AAA[:k].iloc[-7:].sum()


def season_world(seed, edge=0.0):
    g, days = np.random.default_rng(seed), pd.bdate_range("2007-01-01", "2026-06-30")
    known = pd.Series(np.repeat(g.random(len(days) // 10 + 1) < .35, 10)[:len(days)], days)
    r = g.normal(0, .02, len(days)) + edge * T.position(known, days)
    r += .001 * (days.month == 12)                                                              # a season's own habit is not knowledge
    spy = pd.Series(np.cumprod(1 + g.normal(4e-4, .01, len(days))), days)
    return known, pd.Series(np.cumprod(1 + r), days), spy


def test_wrong_years_control_is_fair_and_finds_a_real_signal():
    p = [T.judge(*season_world(s), (11, 1), (3, 31))["checks"][1]["got"] for s in range(40)]
    assert .35 < np.mean(p) < .65 and sum(q <= .05 for q in p) <= 5
    r = T.judge(*season_world(1, .008), (11, 1), (3, 31))
    assert r["checks"][1]["got"] < .001 and r["checks"][3]["ok"] and r["seasons"] == 15


def test_weather_is_only_acted_on_after_it_is_known():
    days = pd.bdate_range("2020-01-01", periods=10)
    known = pd.Series([False, True, False], [days[0], days[3], days[6]])
    assert list(T.position(known, days)) == [0, 0, 0, 0, 0, 1, 1, 1, 0, 0]


def test_cold_and_pale_are_judged_by_earlier_years_only():
    g = np.random.default_rng(0)
    days = pd.date_range("2001-01-01", "2010-12-31")
    heat = pd.Series(10 + 8 * np.cos(2 * np.pi * days.day_of_year / 365.25) + g.normal(0, 1, len(days)), days)
    z = gas.cold(heat)
    later = heat.copy()
    later["2008":] += 9
    assert z.index[0].year == 2005 and np.allclose(z[:"2007"], gas.cold(later)[:"2007"]) and gas.cold(later)["2008-02"].min() > 2
    pics = {(str(p), y): {f"{y}-07-{d}": .8 + g.normal(0, .02) - (.2 if y == 2012 else 0) for d in ("11", "27")} for p in range(15) for y in range(2003, 2014)}
    pale = crops.paler(pics)
    assert pale.index[0].year == 2008 and pale["2012"].min() > 2 and pale["2011"].abs().max() < 1.5


def bets_world(seed, edge=0.0):
    g, days = np.random.default_rng(seed), pd.bdate_range("2004-01-01", "2026-06-30")
    tuesdays, ranks, price = days[days.day_of_week == 1], {}, {}
    for k, f in enumerate(["gld", "uso", "corn", "fxe", "fxy", "fxb"]):
        net = np.zeros(len(tuesdays))
        for i in range(1, len(net)):
            net[i] = .9 * net[i - 1] + g.normal()
        ranks[f] = bettors.lean([{"day": str(d.date()), "long": 500 + 20 * v, "short": 400, "all": 1000} for d, v in zip(tuesdays, net)])
        r = g.normal(3e-4 * k, .006 + .003 * k, len(days)) + edge * T.position(ranks[f] >= bettors.TOP, days)
        price[f] = pd.Series(np.cumprod(1 + r), days)
    return ranks, pd.DataFrame(price), pd.Series(np.cumprod(1 + g.normal(3e-4, .01, len(days))), days)


def test_following_bets_is_judged_fairly_and_reports_are_not_known_early():
    p = [bettors.judge(*bets_world(s))["checks"][1]["got"] for s in range(24)]
    assert .3 < np.mean(p) < .7 and sum(q <= .05 for q in p) <= 4
    ranks, close, spy = bets_world(1, .002)
    r = bettors.judge(ranks, close, spy)
    seen = bettors.after(ranks, close)
    assert r["checks"][1]["got"] < .002 and r["checks"][3]["ok"] and seen["Leaning up"]["ahead"] > .01 > seen["Leaning down"]["ahead"]
    k = ranks["gld"].index
    assert not len(k[(k > "2018-12-31") & (k < "2019-03-08")]) and set(k[k < "2013-01-01"].day_of_week) == {0}


def test_surprises_need_good_numbers_and_a_jump_on_the_right_day():
    days = pd.bdate_range("2018-01-01", periods=30)
    close = pd.DataFrame({s: 100.0 for s in ("AAA", "BBB", "CCC")}, days)
    close.loc[days[10]:, ["AAA", "CCC"]] = 106
    e = pd.DataFrame({"symbol": ["AAA", "BBB", "CCC", "AAA", "GONE"], "filed": [days[10]] * 3 + [days[11], days[10]], "beat": [3, 3, 0, 3, 3.0]})
    got = surprise.signals(e, close, pd.Series(0.0, days))
    assert [len(got[k]) for k in surprise.LEVELS] == [4, 2, 1] and got["Both"].iloc[0].tolist()[:2] == ["AAA", days[10]]


def test_reports_are_compared_by_their_words():
    g, words = np.random.default_rng(0), np.ones(5000, bool)
    words[4000:] = False                                                                        # numbers
    a = g.integers(0, 4000, 30000)
    new_numbers = np.insert(a, g.integers(0, 30000, 3000), g.integers(4000, 5000, 3000))
    half = np.concatenate([a[:15000], g.integers(0, 4000, 15000)])
    s = [wording.sketch(x, words) for x in (a, new_numbers, half)]
    assert wording.alike(s[0], s[1]) == 1 and abs(wording.alike(s[0], s[2]) - 1 / 3) < .07 and wording.sketch(a[:100], words) is None
    at = pd.Timestamp
    p = wording.pairs([("1", at("2016-03-01"), s[0]), ("1", at("2017-03-01"), s[2]), ("1", at("2019-03-01"), s[0]), ("2", at("2017-03-01"), s[0])])
    assert list(p.filed) == [at("2017-03-01")]
    p = pd.DataFrame({"cik": "1", "symbol": "A", "filed": [at("2016-03-01")] * 5 + [at("2017-03-01")] * 3 + [at("2017-11-01")], "alike": [.1, .3, .5, .7, .9, .05, .5, .99, .99]})
    assert [len(v) for v in wording.signals(p, 2017).values()] == [1, 1, 1]


def test_only_main_reports_of_known_companies_are_read(tmp_path, monkeypatch):
    pa, pq = pytest.importorskip("pyarrow"), pytest.importorskip("pyarrow.parquet")
    g, day = np.random.default_rng(0), datetime(2018, 3, 1).date()
    rows = [("10-K", "10-K", day, ["1", "9"]), ("10-K", "EX-31.1", day, ["1"]), ("10-K/A", "10-K/A", day, ["1"]), ("10-K", "10-K", day, ["7"]), ("10-K", "10-K", datetime(2010, 3, 1).date(), ["1"]),
            ("10-K", "10-K", day, ["2"])]
    words = [g.integers(0, 900, 5000) for _ in rows]
    t = pa.table({"form": [r[0] for r in rows], "document_type": [r[1] for r in rows], "filing_date": [r[2] for r in rows], "ciks": [r[3] for r in rows], "tokens": [w.tolist() for w in words]})
    pq.write_table(t, tmp_path / "x.parquet", row_group_size=4)
    monkeypatch.setattr(L, "CACHE", tmp_path)
    monkeypatch.setattr(wording.hub, "grab", lambda name, path, to: to.write_bytes((tmp_path / path).read_bytes()) and to)
    got = wording.read(("x.parquet", {"1", "2"}, np.ones(900, bool)))
    assert [r[0] for r in got] == ["1", "2"] and wording.alike(got[0][2], wording.sketch(words[0], np.ones(900, bool))) == 1 and not list(tmp_path.glob("tmp-*"))


def test_december_losers_are_picked_on_one_day_and_not_compared_with_each_other():
    days = pd.bdate_range("2017-09-15", "2019-04-20")
    close = pd.DataFrame(100.0, days, ["UP", "FLAT", "SOME", "BAD", "NEW"])
    close.loc["2018-06-01":, "UP"], close.loc["2018-06-01":, "SOME"], close.loc["2018-06-01":, "BAD"] = 120, 80, 60
    close.loc[:"2018-06-01", "NEW"] = np.nan
    close.loc["2018-12-28":, "FLAT"] = 20                                                       # falls after the day of decision
    ev, losers = december.signals(close, 2018)
    assert [list(v.symbol) for v in ev.values()] == [["UP"], ["SOME"], ["BAD"]] and losers == ["SOME", "BAD"] and ev["Down 30% or more"].filed[0] == pd.Timestamp("2018-12-25")
    assert list(december.signals(close["2018":], 2018)[0]["Up for the year"].symbol) == ["UP"]
    years, _ = world(3)
    _, c, d = years[2018]
    e = pd.DataFrame([{"symbol": "S1", "filed": pd.Timestamp("2018-06-06")}])
    keep = [s for s in c if s != "S1" and d[s].iloc[0] > 4e6][:30]
    like = L.trades(e, c, d, shun=[s for s in c if s not in keep])[0][0][2]
    assert len(keep) == 30 and np.allclose(like, c[keep].pct_change().loc["2018-06-08":].iloc[:L.HOLD].mean(axis=1), atol=1e-6)


def test_index_changes_are_read_and_moves_up_and_takeovers_left_out():
    big = """==Changes==
{| class="wikitable"
! rowspan="2" | Date
|-
| rowspan="2" | June 4, 2018 || UPP || [[Up Co|Up]] || DWN || Down Co || Market cap.<ref name="a">{{cite web|title=X || Y}}</ref>
|-
| NEW || New Co || TKN || Taken || [[Buyer]] acquired Taken.
|-
|June 9, 2018
||
||
|| BRK.B
|| Berk
|| Size
|}"""
    mid = "\n|-\n|June 4, 2018 || DWN || Down Co || UPP || Up || Swap\n|-\n|July 2, 2018 || {{NyseSymbol|AAA}} || A || BBB || B || Too small\n|}"
    t = {500: dropped.changes(big), 400: dropped.changes(mid), 600: dropped.changes("")}
    assert len(t[500]) == 3 and t[500].iloc[1, :3].tolist() == [pd.Timestamp("2018-06-04"), "NEW", "TKN"]
    got = dropped.signals(t)
    assert sorted(got["Dropped"].symbol) == ["BBB", "BRK.B", "DWN"] and sorted(got["Joined"].symbol) == ["AAA", "NEW", "UPP"]


def test_new_listings_wait_sixty_days_and_need_the_form():
    days = pd.bdate_range("2017-09-15", "2019-07-31")
    close = pd.DataFrame(50.0, days, ["OLD", "SPUN", "IPO", "LATE"])
    close.loc[:"2018-03-01", ["SPUN", "IPO"]] = np.nan
    close.loc[:"2018-11-30", "LATE"] = np.nan                                                   # its sixtieth day is next year's business
    form = pd.Series({"SPUN": pd.Timestamp("2017-11-01"), "OLD": pd.Timestamp("2017-11-01"), "IPO": pd.Timestamp("2015-01-01")})
    got = spinoffs.signals(close, 2018, form)
    assert list(got["Split off"].symbol) == ["SPUN"] and list(got["Other new listings"].symbol) == ["IPO"]
    assert got["Split off"].filed[0] == days[days.get_loc(pd.Timestamp("2018-03-02")) + 60]
    n = pd.DataFrame({"cik": ["1", "1", "2"], "symbol": ["EARLY", "SPUN", "FAR"], "day": pd.to_datetime(["2017-01-01", "2018-05-01", "2022-01-01"])})
    assert dict(spinoffs.match(pd.Series({"1": pd.Timestamp("2017-11-01"), "2": pd.Timestamp("2017-11-01")}), n)) == {"SPUN": pd.Timestamp("2017-11-01")}


def test_moving_the_days_is_a_fair_judge_of_timing():
    days = pd.bdate_range("2003-01-01", "2026-06-30")
    for reach in (None, 10):
        p, at = [], days[10::21]
        for s in range(60):
            g = np.random.default_rng(s)
            c = pd.DataFrame({"f": np.cumprod(1 + g.normal(3e-4, .01, len(days)))}, days)
            pos = clock.window(days, at if reach else days[np.sort(g.choice(len(days), 200, False))], 1, 5, "f")
            p.append(clock.judge(pos, c, c["f"], "2003-01-02", reach)["checks"][1]["got"])
        assert .38 < np.mean(p) < .62 and sum(q <= .05 for q in p) <= 8, reach
    pos = clock.window(days, at, 1, 5, "f")
    r = np.random.default_rng(1).normal(2e-4, .008, len(days)) + .002 * pos["f"].to_numpy()
    c = pd.DataFrame({"f": np.cumprod(1 + r)}, days)
    spy = pd.Series(np.cumprod(1 + np.random.default_rng(2).normal(3e-4, .01, len(days))), days)
    got = clock.judge(pos, c, spy, "2003-01-02", 10)
    assert got["checks"][1]["got"] <= .001 and got["sealed"]["ok"] and clock.seen(pos, c, "2003-01-02")["ahead"] > .005
    assert clock.judge(pos, c, spy, "2003-01-02", 10, {"ok": False})["sealed"] == {"ok": False}


def test_each_timing_idea_earns_only_after_it_could_know():
    days = pd.bdate_range("2020-01-01", "2020-06-30")
    p = clock.window(days, [pd.Timestamp("2020-02-05")], 1, 5, "t")["t"]
    assert list(p.index[p > 0].astype(str)) == ["2020-02-06", "2020-02-07", "2020-02-10", "2020-02-11", "2020-02-12"]
    assert [auctions.long(t) for t in ("10-Year", "9-Year 10-Month", "29-Year 11-Month", "30-Year", "20-Year", "7-Year", "9-Year 3-Month", "2-Year")] == [True, True, True, True, False, False, False, False]
    storm = pd.Series(False, pd.date_range("2020-01-01", "2020-06-30"))
    storm["2020-03-04"] = True                                                                  # a Wednesday: sold at Thursday's close
    o = storms.out(storm, days)
    assert list(o.index[o > 0].astype(str)) == ["2020-03-06", "2020-03-09", "2020-03-10", "2020-03-11", "2020-03-12"]
    f = fear.holding(storm, days)["spy"]
    assert list(f.index[f > 0].astype(str)) == ["2020-03-09", "2020-03-10", "2020-03-11", "2020-03-12", "2020-03-13"]
    m = moon.new(days)["spy"]
    assert m["2020-02-24"] == 1 and m["2020-03-09"] == 0 and .4 < m.mean() < .6                 # new moon 23 February, full moon 9 March


def test_the_month_end_buys_whatever_did_worse():
    days = pd.bdate_range("2020-01-01", "2020-05-15")
    c = pd.DataFrame(100.0, days, ["spy", "tlt"])
    c.loc["2020-02-10":, "spy"] = 105                                                           # stocks win February
    c.loc["2020-03-30":, "tlt"] = 150                                                           # too late in March to count
    h = monthend.holding(c)
    assert list(h["bonds"].index[h["bonds"].tlt > 0].astype(str)) == ["2020-02-25", "2020-02-26", "2020-02-27", "2020-02-28"] and h["all"].spy.sum() == 0
    assert h["close"].loc["2020-03"].to_numpy().sum() == 4 and h["all"].loc["2020-05":].to_numpy().sum() == 0


def test_worry_is_measured_against_the_same_weekday():
    days = pd.date_range("2020-01-01", periods=200)
    v = pd.DataFrame({k: 100.0 + 300 * (days.day_of_week < 5) for k in "abc"}, days)
    v.iloc[150] *= 3
    v.loc[days[120], "a"] = 9999
    r = fear.reading(v)
    assert np.isclose(r[days[150]], 3) and np.isclose(r.drop(days[150]), 1).all()


def test_only_public_congress_purchases_of_stock_count():
    row = {"source_form": "ptr", "transaction_type": "purchase", "asset_category": "stock", "is_option": False, "date_quality": "ok", "superseded_by": None, "ticker": "abc", "bioguide_id": "A", "member_name": "x",
           "filing_date": "2020-03-02", "transaction_date": "2020-02-01"}
    more = [{}, {"bioguide_id": None, "member_name": "B"}, {"bioguide_id": "C", "filing_date": "2020-03-20"}, {"bioguide_id": "D", "source_form": "annual_b"}, {"bioguide_id": "E", "transaction_type": "sale_full"},
            {"bioguide_id": "F", "is_option": True}, {"bioguide_id": "G", "ticker": None}, {"bioguide_id": "H", "filing_date": "2020-01-01"}, {"bioguide_id": "A", "filing_date": "2020-03-03"}]
    b = congress.purchases(pd.DataFrame([{**row, **m} for m in more]))
    assert sorted(b.boss) == ["A", "A", "B", "C"] and [str(L.signals(b, n).filed[0].date()) for n in (1, 2, 3)] == ["2020-03-02", "2020-03-02", "2020-03-20"]


def test_the_month_end_is_judged_against_other_times_of_the_month():
    days, p, q = pd.bdate_range("2003-01-01", "2023-06-30"), [], []
    for s in range(30):
        g = np.random.default_rng(s)
        r = g.normal(2e-4, .011, (len(days), 2))
        for t in range(20, len(days)):                                                          # losers always win a little back, whatever the date
            gap = r[t - 15:t, 0].sum() - r[t - 15:t, 1].sum()
            r[t, int(gap > 0)] += .0015 * (abs(gap) > .02)
        c = pd.DataFrame(np.cumprod(1 + r, 0), days, ["spy", "tlt"])
        p.append(monthend.fair_luck(c, "2003-01-02", clock.SEALED)[0])
        q.append(clock.judge(monthend.holding(c)["all"], c, c["spy"], "2003-01-02", 8)["checks"][1]["got"])
    assert .3 < np.mean(p) < .7 and np.mean(q) < .2                                              # the first check was fooled by this, the new one isn't
    end = days.to_series().groupby(days.to_period("M")).rank(ascending=False).to_numpy() <= 4
    h = monthend.holding(c)["all"].to_numpy()
    c2 = pd.DataFrame(np.cumprod(1 + r + .004 * h * end[:, None], 0), days, ["spy", "tlt"])
    assert monthend.fair_luck(c2, "2003-01-02", clock.SEALED)[0] < .01


def test_the_watch_list_is_written_before_and_never_rewritten():
    assert [str(d.date()) for d in watch.month("2026-12-10")[-6:]] == ["2026-12-23", "2026-12-24", "2026-12-28", "2026-12-29", "2026-12-30", "2026-12-31"]
    assert len(watch.month("2027-01-10")) == 19 and len(watch.month("2026-11-10")) == 20 and len(watch.month("2026-06-10")) == 21      # New Year and MLK, Thanksgiving, Juneteenth
    years, _ = world(5)
    _, close, dollars = years[2018]
    shift = pd.Timestamp("2026-12-24") - close.index[200]
    close.index = dollars.index = close.index + shift
    day, book = close.index[200], []
    e = pd.DataFrame({"symbol": ["S1", "S2"], "filed": [day, day]})
    watch.write_down(book, "december", close.iloc[:202], dollars.iloc[:202], e)
    assert book == []                                                                           # the day to buy has passed: too late to write it down
    watch.write_down(book, "december", close.iloc[:201], dollars.iloc[:201], e, ["S3"])
    n, was = len(book), [list(p["like"]) for p in book]
    assert n and all("S3" not in p["like"] for p in book)
    watch.write_down(book, "december", close.iloc[:201], dollars.iloc[:201], e)
    assert len(book) == n and [p["like"] for p in book] == was
    watch.follow(book, close.iloc[:202])
    assert "gain" not in book[0]
    watch.follow(book, close.iloc[:210])
    assert book[0]["days"] == 8 and not book[0]["done"]
    watch.follow(book, close)
    d, mine, like = L.trades(e[e.symbol == book[0]["symbol"]], close, dollars, 20, shun=["S3"])[0][0]
    assert book[0]["done"] and book[0]["days"] == 20 and np.isclose(book[0]["ahead"], np.prod(1 + mine) - np.prod(1 + like), atol=2e-4)


def test_the_watch_list_follows_the_month_end_like_the_test_did():
    days = pd.bdate_range("2026-11-02", "2027-02-26").difference(watch.closed(2026)).difference(watch.closed(2027))
    g = np.random.default_rng(0)
    c = pd.DataFrame(100 * np.cumprod(1 + g.normal(0, .012, (len(days), 2)), 0), days, ["spy", "tlt"])
    c.loc["2026-12-10":, "spy"] *= 1.2
    book = []
    for k in range(25, len(days) + 1):
        watch.month_end(book, c.iloc[:k], days[k - 1])
    assert [p["decided"] for p in book][:2] == ["2026-12-23", "2027-01-22"] and book[0]["symbol"] == "TLT" and book[0]["done"] and book[0]["days"] == 4
    held = monthend.holding(c)["all"]["2026-12-01":"2026-12-31"]
    assert np.isclose(book[0]["gain"], (1 + c.pct_change()["tlt"][held.index[held.tlt > 0]]).prod() - 1, atol=1e-4)
    say = watch.summary(book, [["ABC", 7]], pd.Timestamp("2026-12-24"))["ideas"]
    assert say[2]["next"].startswith("This month: TLT, from December 24 to December 31") and say[1]["next"] == "Next: ABC in 7 trading days" and say[0]["next"] == "Picks after the close on December 24"


def test_switching_earns_bonds_for_four_days_and_pays_for_it():
    days = pd.bdate_range("2026-12-01", "2027-02-10").difference(watch.closed(2026)).difference(watch.closed(2027))
    c = pd.DataFrame({"spy": 100.0, "tlt": 100.0}, days)
    c.loc["2027-01-26":, "tlt"] = 101                                                           # January ends 25, 26, 27, 28, 29: bought on the 25th
    c.loc["2027-02-01":, "tlt"] = 200
    c.loc["2027-01-27":"2027-01-28", "spy"] = 90                                                # missed, but back before the switch back
    assert watch.switching([], c[:"2026-12-24"]) is None and watch.switching([], c)["ahead"] == 0
    got = watch.switching([{"idea": "monthend", "symbol": "TLT", "decided": "2027-01-22"}, {"idea": "monthend", "symbol": "SPY", "decided": "2026-12-23"}], c)
    assert got["used"] == 1 and np.isclose(got["ahead"], 1.008 * .998 - 1, atol=2e-4)


def test_idle_money_earns_last_months_rate_and_nobody_is_praised_for_it():
    days = pd.bdate_range("2020-01-02", "2023-12-29")
    r = bills.daily({"2020-01-31": 1.1, "2020-02-29": 3.1}, days)
    s = pd.Series(r * 252 * 100, days)
    assert np.isclose(s["2020-02-14"], 1) and np.isclose(s["2020-03-05"], 1) and np.isclose(s["2020-03-11"], 3) and bills.daily({}, days).sum() == 0
    g = np.random.default_rng(0)
    spy, cash = g.normal(9e-4, .01, 1000), np.full(1000, 4e-4)
    assert not checks.beats_spy(cash, spy, cash)[0]                    # living off interest is not a strategy
    pos = pd.DataFrame({"f": 0.0}, days)
    c = pd.DataFrame({"f": 100.0}, days)
    assert np.isclose(clock.judge(pos, c, c["f"], "2020-01-02", cash={"2019-12-31": 5.1})["stats"]["yearly"], np.exp(.05) - 1, atol=1e-3)


def flat_day(n=30, p=100.0):
    d = pd.bdate_range("2020-01-01", periods=n)
    return {k: pd.DataFrame(p, d, range(390)) for k in "ohlcw"} | {"v": pd.DataFrame(1.0, d, range(390))}


def test_day_trades_use_only_finished_minutes():
    t = flat_day()
    for k in "ohlcw":
        t[k].iloc[:20:2, 1:], t[k].iloc[1:20:2, 1:] = 100.5, 99.5                               # the usual move is half a percent
    for k in "ohlcw":
        t[k].iloc[20, 45:] = 102.0                                                               # breaks out at 10:15, seen at 10:30
        t[k].iloc[20, 100:] = 104.0
        t[k].iloc[21, 0:] = 104.0
    g, turn = breakout.days_results(t)
    assert np.isclose(g.iloc[20], 104 / 102 - 1) and turn.iloc[20] == 2 and turn.iloc[:14].sum() == 0
    t["o"].iloc[20, 60] = 103.0                                                                 # filled at the next minute's opening price
    assert np.isclose(breakout.days_results(t)[0].iloc[20], 104 / 103 - 1)


def test_the_first_five_minutes_rule():
    t = flat_day(4)
    for d, (first, later) in enumerate([(101, 103), (101, 99), (99, 80), (100, 120)]):
        t["o"].iloc[d, 0] = 100
        for k in "ohlcw":
            t[k].iloc[d, 1:5] = first
            t[k].iloc[d, 5:60] = first
            t[k].iloc[d, 60:] = later
    g, turn = opening.days_results(t)
    assert np.allclose(g, [103 / 101 - 1, 99 / 101 - 1, .1 / .99, 0], atol=2e-3) and list(turn) == [2, 2, 2, 0]      # held, stopped at a jumped price, goal at ten times one dollar, no move
    d = pd.bdate_range("2016-01-04", "2026-06-30")
    p = [minutes.judge(pd.Series(np.random.default_rng(s).normal(0, .008, len(d)), d), pd.Series(2.0, d), pd.Series(np.random.default_rng(99 + s).normal(4e-4, .01, len(d)), d))["checks"][1]["got"] for s in range(12)]
    assert .25 < np.mean(p) < .75


def test_the_week_options_run_out():
    w = expiry.week(pd.bdate_range("2020-05-01", "2020-06-30"))["spy"]
    assert [str(d.date()) for d in w.index[w > 0]] == ["2020-05-11", "2020-05-12", "2020-05-13", "2020-05-14", "2020-05-15", "2020-06-15", "2020-06-16", "2020-06-17", "2020-06-18", "2020-06-19"]
    assert expiry.week(pd.bdate_range("2020-05-18", "2020-05-22"), 1)["spy"].all()


def test_dips_are_bought_the_next_morning_and_at_most_three():
    days = pd.bdate_range("2019-01-01", periods=300)
    c = pd.DataFrame({f"F{k}": 100 * 1.001 ** np.arange(300) for k in range(5)}, days)
    c.iloc[250:252] *= .95
    W = dips.book(c)
    assert W.iloc[250].sum() == 0 and list(W.iloc[251].to_numpy() > 0) == [True, True, True, False, False] and W.iloc[252].sum() > 0 and W.iloc[253:].to_numpy().sum() == 0


def test_share_counts_and_dividend_guesses():
    at = pd.Timestamp
    row = {"form": "8-K", "quarters": 1, "eps_quality": "ok", "cik": "1", "symbol": "A"}
    d = pd.DataFrame([{**row, "announced_at": at("2019-05-01"), "first_tradeable_session": "2019-05-01", "period_end": "2019-03-31", "eps_diluted": 1.0, "net_income": 100.0},
                      {**row, "announced_at": at("2020-05-01"), "first_tradeable_session": "2020-05-01", "period_end": "2020-03-31", "eps_diluted": 1.0, "net_income": 90.0},
                      {**row, "announced_at": at("2020-08-01"), "first_tradeable_session": "2020-08-01", "period_end": "2020-06-30", "eps_diluted": 1.0, "net_income": 90.0}])
    m = buybacks.counts(d)
    assert len(m) == 1 and np.isclose(m.change[0], -.1) and [len(v) for v in buybacks.signals(m).values()] == [0, 0, 1]
    days = pd.bdate_range("2019-01-01", "2020-12-31")
    plain = pd.DataFrame({"A": 100.0, "B": 100.0}, days)
    plain.loc["2019-06-05":, "A"] = 99
    full = plain.assign(A=99.0)
    ex = dividends.paid(full, plain)
    assert ex.to_dict("records") == [{"symbol": "A", "ex": at("2019-06-05")}]
    s = dividends.signals(ex, days)
    k = days.get_loc(at("2020-06-03"))                                                           # the same weekday a year on
    t = days.get_loc(s["Before the date"].filed[0])
    assert t + 2 + dividends.HOLD == k and days.get_loc(s["After the date"].filed[0]) + 2 == k


def test_the_dips_on_the_watch_list_start_on_time_and_match_the_test():
    days = pd.bdate_range("2025-10-01", "2027-02-26")
    g = np.random.default_rng(2)
    c = pd.DataFrame(100 * np.cumprod(1 + g.normal(1e-3, .012, (len(days), 4)), 0), days, ["spy", "qqq", "gld", "tlt"])
    o = c.shift(1).bfill() * 1.001
    assert watch.dipping(o[:"2026-12-24"], c[:"2026-12-24"])["gain"] is None
    got = watch.dipping(o, c)
    W = dips.book(c)
    W[W.index < watch.DIPS] = 0
    own = (W.shift(1) * o.pct_change()).fillna(0).sum(axis=1)
    assert got["used"] > 2 and own[W.index <= watch.DIPS].sum() == 0
    fees = W.diff().abs().sum(axis=1).iloc[:-1].sum() * dips.COST
    assert np.isclose(got["gain"], np.prod(1 + own) - 1 - fees, atol=2e-3)


def test_teams_are_cut_and_five_of_them_share_the_money():
    keep = teams.cutting(np.r_[0, -.03, -.03, .05, -.09, .2, 0, 0], [0, 6])
    assert list(keep) == [1, 1, .5, .5, 0, 0, 1, 1]                                            # halved, never topped up again, out, back at the new year
    m = market.synthetic(5)
    m.cash = np.zeros(len(m.returns))
    specs = [k["spec"] for k in strategy.KNOWN if k["spec"]["pool"] in ("all", "stocks")][:12]
    r = m.research()
    W, used, a = teams.books(specs, ["trend" if i % 2 else "steady" for i in range(len(specs))], r)
    assert np.allclose(W["one"], team.walk(specs, r)[0]) and all(w[:a].sum() == 0 and w.sum(1).max() <= 1 + 1e-9 for w in W.values()) and (W["cut"] <= W["five"] + 1e-12).all()
    res, x = teams.judge(W["five"], r, a)
    assert len(res["checks"]) == 4 and not teams.better(res, res)


def made_up_year(seed=0, names=240, first="2018-07-02", last="2020-01-31"):
    g, days = np.random.default_rng(seed), pd.bdate_range(first, last)
    r = g.normal(3e-4, .01, (len(days), 1)) + g.normal(0, .02, (len(days), names))
    c = 50 * np.cumprod(1 + r, 0)
    o = c / (1 + r) * (1 + g.normal(0, .005, c.shape))
    h, l = np.maximum(o, c) * (1 + abs(g.normal(0, .005, c.shape))), np.minimum(o, c) * (1 - abs(g.normal(0, .005, c.shape)))
    v = np.exp(g.normal(14, .4, c.shape))
    t = {k: pd.DataFrame(x, days) for k, x in zip(("open", "high", "low", "close", "volume", "vwap"), (o, h, l, c, v, (h + l + c) / 3))}
    return t


def test_the_building_blocks_match_pandas():
    g = np.random.default_rng(1)
    x, y = g.normal(size=(60, 4)), g.normal(size=(60, 4))
    x[7, 2] = np.nan
    X, Y = pd.DataFrame(x), pd.DataFrame(y)
    same = lambda a, b: np.testing.assert_allclose(a, b, atol=1e-6)
    same(Q.total(x, 6.7), X.rolling(6).sum())
    same(Q.spread(x, 6), X.rolling(6).std())
    same(Q.corr(x, y, 8), X.rolling(8).corr(Y))
    same(Q.low_(x, 5), X.rolling(5).min())
    same(Q.place(x, 9), X.rolling(9).rank(pct=True))
    same(Q.when(x, 5), X.rolling(5).apply(lambda v: np.argmax(v) + 1, raw=True))
    same(Q.when(x, 5, np.fmin), X.rolling(5).apply(lambda v: np.argmin(v) + 1, raw=True))
    same(Q.fade(x, 3), X.rolling(3).apply(lambda v: v @ [1, 2, 3] / 6, raw=True))


def test_the_formulas_all_run_and_never_see_the_future():
    t = made_up_year()
    with np.errstate(all="ignore"):
        got = {k: a for k, a in Q.formulas(*(t[k].to_numpy() for k in ("open", "high", "low", "close", "volume", "vwap")))}
    assert sorted(got) == [k for k in range(1, 102) if k != 56]
    assert {k for k, a in got.items() if np.isfinite(a[-60:]).mean() < .5} == set()
    s, n = Q.blend(t)
    cut = {k: v.copy() for k, v in t.items()}
    for v in cut.values():
        v.iloc[380:] *= np.random.default_rng(3).uniform(.5, 2, v.iloc[380:].shape)
    q = Q.blend(cut)[0]
    assert np.nanmax(abs(s[:380] - q[:380])) < 1e-3 and np.nanmax(abs(s[380:] - q[380:])) > .05


def test_trading_the_blend_waits_a_day_and_is_fair():
    t = made_up_year(2)
    c = t["close"]
    g = np.random.default_rng(0)
    p = []
    for k in range(12):
        d = Q.run(t, 2019, g.normal(size=c.shape))
        p.append(d.lead.mean() / d.lead.std() * len(d) ** .5)
    assert abs(np.mean(p)) < 1 and .6 < np.std(p) < 1.6
    R = c.pct_change().to_numpy()
    seer = lambda ahead: np.roll(R, -ahead, axis=0)
    assert Q.run(t, 2019, seer(2)).lead.mean() > 2e-3 and abs(Q.run(t, 2019, seer(1)).lead.mean()) < 1e-3 and Q.run(t, 2019, seer(1), delay=1).lead.mean() > 2e-3
    d = Q.run(t, 2019, g.normal(size=c.shape))
    assert d["in"].max() <= 1 + 1e-9 and (d.index[d["in"] > 0][0] - pd.Timestamp("2019-01-01")).days <= 5


def test_the_list_is_ranked_by_what_was_known():
    bar = lambda c, v, n=60: [{"t": str(d.date()) + "T05:00:00Z", "c": c, "v": v} for d in pd.bdate_range("2019-10-01", periods=n)]
    got = {"BUSY": bar(20, 1000), "SMALL": bar(20, 10), "CHEAP": bar(2, 99999), "GONE": bar(20, 5000, 30), "MID": bar(50, 100)}
    assert big.choose(got) == ["BUSY", "MID", "SMALL"] and big.choose(got, 2) == ["BUSY", "MID"]


def themed(seed=0, edge=0.0, split=False):
    """Made-up prices, monthly unadjusted prices and reports for one year's list."""
    t = made_up_year(seed, 240, "2017-07-03", "2020-01-31")
    names = [f"N{k}" for k in range(240)]
    g = np.random.default_rng(seed)
    good = g.normal(size=240)
    c = pd.DataFrame(t["close"].to_numpy() * np.exp(edge * good * np.arange(len(t["close"]))[:, None]), t["close"].index, names)
    raw = c.copy()
    if split:                                                                                  # name 0 splits four for one in June 2019: earlier prices were four times higher
        raw.iloc[:raw.index.searchsorted(pd.Timestamp("2019-06-03")), 0] *= 4
    raw = raw.groupby(raw.index.to_period("M")).last()
    raw.index = raw.index.to_timestamp()
    rows = [{"cik": k, "filing_date": pd.Timestamp(d) + pd.Timedelta(days=40), "period_end_date": pd.Timestamp(d), "total_assets": 1e10, "stockholders_equity": 4e9, "total_debt": 1e9, "revenue": 1e9,
             "gross_profit": 3e8 * (1 + .1 * good[k]), "operating_income": 1e8 * (1 + .1 * good[k]), "net_income": 1e8 * (1 + .1 * good[k]), "operating_cash_flow": 1e8, "free_cash_flow": 5e7, "shares_outstanding": 1e8 / (4 if split and k == 0 and d < "2019-06-30" else 1)}
            for k in range(240) for d in pd.date_range("2017-03-31", "2019-12-31", freq="QE").strftime("%Y-%m-%d")]
    own = pd.DataFrame({"symbol": np.repeat(names, 6), "cik": np.repeat(range(240), 6), "day": list(pd.to_datetime(["2017-08-01", "2018-02-01", "2018-08-01", "2019-02-01", "2019-08-01", "2019-12-01"])) * 240})
    return {"close": c}, raw, pd.DataFrame(rows), own.sort_values("day")


def test_themes_see_only_filed_reports_and_survive_a_split():
    t, raw, rep, own = themed(1)
    a = themes.scores(t, raw, rep, own, 2019)
    assert len(a) == 13 and all(v[0].notna().mean() > .95 for v in a.values())
    late = rep.copy()
    late.loc[late.filing_date >= "2019-06-28", ["net_income", "gross_profit", "shares_outstanding"]] *= 9
    p = {"close": t["close"].copy()}
    p["close"].loc["2019-07-01":] *= np.random.default_rng(1).uniform(.5, 2, 240)
    b = themes.scores(p, raw, late, own, 2019)
    for d in a:
        same = np.allclose(a[d][0].fillna(-1), b[d][0].fillna(-1))
        assert same == (d < pd.Timestamp("2019-07-01")), d
    u, raw2, rep2, _ = themed(1, split=True)
    s = themes.scores(u, raw2, rep2, own, 2019)
    assert max(abs(s[d][0]["N0"] - a[d][0]["N0"]) for d in a) < .05                            # only the share count theme sits out: at four times the shares, it would be off by far more


def test_themes_trading_is_fair_and_finds_a_planted_edge():
    def z(seed, edge):
        t, raw, rep, own = themed(seed, edge)
        s = themes.scores(t, raw, rep, own, 2019)
        good = pd.Series(np.random.default_rng(seed).normal(size=240), t["close"].columns)
        assert v0(s).corr(good) > .2 or edge
        d = themes.held(t, {k: list((good if edge else v[0]).sort_values(ascending=False).index[:50]) for k, v in s.items()}, 2019)
        assert d["in"].max() <= 1 + 1e-9 and d["in"].iloc[-10:].sum() == 0
        d = d[d["in"] > 0]
        return d.lead.mean() / d.lead.std() * len(d) ** .5
    assert abs(np.mean([z(k, 0) for k in range(6)])) < 1.1 and z(3, 1e-3) > 3


def v0(s):
    return list(s.values())[5][0]


# ---------- prediction markets

def crowd(tmp_path, monkeypatch, seed=0, wrong=0.0, events=600):
    """Made-up yes-or-no questions, three answers each. Prices are the true chance, or off by `wrong` in a way our data can see."""
    g, m, h, table = np.random.default_rng(seed), [], [], []
    for e in range(events):
        day = pd.Timestamp("2022-01-03", tz="UTC") + pd.Timedelta(days=e // 2)
        p = g.dirichlet([2, 2, 2])
        win = g.choice(3, p=p)
        for k in range(3):
            t, seen = f"Q-{e}-{k}", int(np.clip(round(100 * (p[k] + g.choice([-wrong, wrong]))), 1, 99))
            m.append((t, f"Q-{e}", "Q", "x", "yes" if k == win else "no", day, day + pd.Timedelta(hours=30), 100))
            table.append({"ticker": t, "event": f"Q-{e}", "at": day + pd.Timedelta(hours=10), "chance": p[k]})
            for hour in (8, 9, 11, 13, 25):
                late = hour == 25                                                               # near the end the price gives the answer away
                h += [(t, day + pd.Timedelta(hours=hour), s, (99 if k == win else 1) if late else seen, (99 if k == win else 1) if late else seen, 50) for s in ("yes", "no")]
    M, H = tmp_path / "m.parquet", tmp_path / "h.parquet"
    pd.DataFrame(m, columns=["ticker", "event_ticker", "series", "yes_sub_title", "result", "open_time", "close_time", "volume"]).to_parquet(M)
    pd.DataFrame(h, columns=["ticker", "hour", "side", "first", "last", "n"]).to_parquet(H)
    monkeypatch.setattr(bets, "MARKETS", M)
    monkeypatch.setattr(bets, "HOURS", H)
    import duckdb
    c = duckdb.connect()
    c.execute("SET TimeZone='UTC'")
    return c, pd.DataFrame(table)


FLAT = [["2020-01-01", 0.02]]


def test_a_fair_crowd_cannot_be_beaten_and_a_wrong_one_can(tmp_path, monkeypatch):
    monkeypatch.setattr(bills, "daily", lambda rates, days: np.full(len(days), .02 / 252))
    c, t = crowd(tmp_path, monkeypatch)
    assert len(bets.choose(c, t)) == 0
    g = np.random.default_rng(1)
    noise = bets.fill(c, bets.choose(c, t.assign(chance=np.clip(t.chance + g.normal(0, .15, len(t)), .01, .99))))
    r = bets.judge(noise, FLAT)
    assert len(noise) > 150 and noise.event.is_unique and not r["checks"][1]["ok"] and r["ahead"] < .02
    c, t = crowd(tmp_path, monkeypatch, 2, .15)
    d = bets.fill(c, bets.choose(c, t))
    r = bets.judge(d, FLAT)
    assert all(k["ok"] for k in r["checks"]) and .06 < r["ahead"] < .2 and (d.bought >= d["at"]).all() and (d.paid <= d.limit + 1e-9).all()
    assert (d.bought.dt.hour == 11).all()                                                       # the first trade after deciding, never the giveaway at the end


def test_bets_need_somebody_to_have_paid_that_price(tmp_path, monkeypatch):
    c, t = crowd(tmp_path, monkeypatch, 3, .15, 60)
    w = t.assign(side="yes", limit=1.0)
    d = bets.fill(c, w.assign(at=w["at"] + pd.Timedelta(hours=4)))
    assert len(d) == 0                                                                         # next trades come too late
    assert len(bets.fill(c, w.assign(limit=.0))) == 0
    day = lambda x: pd.Timestamp(x, tz="UTC")
    rows = [("A", day("2022-03-01 16:00"), "yes", 30, 30, 50), ("A", day("2022-03-01 18:00"), "yes", 99, 99, 50), ("A", day("2022-03-02 15:00"), "no", 60, 60, 50), ("A", day("2022-03-02 17:00"), "yes", 98, 98, 50)]
    pd.DataFrame(rows, columns=["ticker", "hour", "side", "first", "last", "n"]).to_parquet(tmp_path / "h.parquet")
    pd.DataFrame([("A", "A", "Q", "x", "yes", day("2022-02-28"), day("2022-03-05"), 100)], columns=["ticker", "event_ticker", "series", "yes_sub_title", "result", "open_time", "close_time", "volume"]).to_parquet(tmp_path / "m.parquet")
    look = bets.daily_look(c).set_index("at")
    assert look.seen[day("2022-03-02 17:00")] == .6 and look.before[day("2022-03-02 17:00")] == .3      # now, and 24 hours earlier. Nothing from later
    assert bets.last_price(c, pd.DataFrame({"ticker": ["A"], "at": [day("2022-03-02 16:30")]})).seen[0] == .6


def test_luck_check_for_bets_is_fair():
    g, p = np.random.default_rng(0), []
    for s in range(60):
        n, paid = 300, g.uniform(.05, .95, 300)
        at = pd.date_range("2022-01-01", periods=n, freq="D", tz="UTC")
        d = pd.DataFrame({"at": at, "bought": at, "closed": at + pd.Timedelta(days=1), "paid": paid, "won": (g.random(n) < paid).astype(float)})
        monkey = bets.judge(d, bills_flat(), s, cost=lambda q: q * 0)
        p.append(monkey["checks"][1]["got"])
    assert .4 < np.mean(p) < .65 and np.mean(np.array(p) < .05) < .12


def bills_flat():
    return {"2020-01-31": 2.0}


def test_weather_questions_are_read_right():
    assert heat.span("85° to 86°") == (85, 86) and heat.span("84° or below") == (-np.inf, 84) and heat.span("67.0° or higher") == (67, np.inf)
    assert heat.when("KXHIGHNY-25AUG05-B85.5") == pd.Timestamp("2025-08-05")
    e = np.random.default_rng(0).normal(0, 2, 365)
    parts = [heat.chance(80, e, lo, hi) for lo, hi in ((-np.inf, 76), (77, 78), (79, 80), (81, 82), (83, np.inf))]
    assert abs(sum(parts) - 1) < 1e-6 and max(parts) == parts[2]
    d = pd.DataFrame({"runtime": pd.to_datetime(["2021-08-09 19:00"] * 3, utc=True), "ftime": pd.to_datetime(["2021-08-10 12:00", "2021-08-11 00:00", "2021-08-12 00:00"], utc=True), "txn": [72, 85, 91], "p12": [31, 37, 25]})
    assert heat.highs(d).to_dict() == {pd.Timestamp("2021-08-10"): 85}
    d = pd.DataFrame({"runtime": pd.to_datetime(["2021-08-09 19:00"] * 2, utc=True), "ftime": pd.to_datetime(["2021-08-11 00:00", "2021-08-11 12:00"], utc=True), "p12": [50.0, 20.0]})
    assert np.isclose(rain.wet(d)[pd.Timestamp("2021-08-10")], 60)


def test_airport_week_is_guessed_from_known_days_only():
    days = pd.date_range("2022-01-01", "2024-12-31")
    s = pd.Series(2e6 + 1e5 * days.dayofweek + np.where(days >= "2023-06-01", 1e5, 0), days)
    sunday = pd.Timestamp("2024-08-18")
    a = airports.guess(s, sunday)
    t = s.copy()
    t[t.index >= "2024-08-15"] = 9e9
    assert np.isclose(a, airports.guess(t, sunday)) and abs(a / s["2024-08-12":"2024-08-18"].mean() - 1) < .01
    assert airports.read('<td class="x">12/22/2026</td><td class="x">2,767,735</td>').to_dict() == {pd.Timestamp("2026-12-22"): 2767735}


def test_inflation_page_is_read_right():
    page = '[{"chart":{"subcaption":"2023-12"},"dataset":[{"seriesname":"CPI Inflation","data":[{"value":"0.2","tooltext":"CPI{br}12/29{br}"},{"value":"0.31","tooltext":"CPI{br}01/10{br}"},{"value":"","tooltext":"CPI{br}01/11{br}"}]},{"seriesname":"Actual CPI Inflation","data":[{"value":"0.30","tooltext":"a{br}01/11{br}"}]}]}]'
    n = inflation.nowcasts(page)["CPI Inflation", pd.Timestamp("2023-12-01")]
    assert list(n[0].index) == [pd.Timestamp("2023-12-29"), pd.Timestamp("2024-01-10")] and n[1] == .3
    assert inflation.month_of("KXCPI-24DEC-T0.2") == pd.Timestamp("2024-12-01")


def test_live_bets_use_offers_on_the_table_and_settle_once(monkeypatch):
    assert np.isclose(live.cost([{"price": "0.40", "size": "10"}, {"price": "0.30", "size": "5"}, {"price": "0.50", "size": "99"}]), (5 * .3 + 10 * .4 + 5 * .5) / 20)
    assert live.cost([{"price": "0.40", "size": "10"}]) is None
    a = [{"answer": "46°F to 47°F", "yes": .37, "no": .66}, {"answer": "48°F to 49°F", "yes": .59, "no": .45}, {"answer": "50°F or higher", "yes": .04, "no": .97}]
    got = live.best(a, {"46°F to 47°F": .62, "48°F to 49°F": .33, "50°F or higher": .05})
    assert got["answer"] == "46°F to 47°F" and got["side"] == "yes" and got["paid"] == .37
    assert live.best(a, {"46°F to 47°F": .37, "48°F to 49°F": .58, "50°F or higher": .05}) is None
    assert live.slug("nyc", pd.Timestamp("2026-12-26")) == "highest-temperature-in-nyc-on-december-26-2026" and heat.span("37°F or below") == (-np.inf, 37)
    book = [{"city": "nyc", "day": "2026-12-26", "written": "2026-12-25T20:38:00Z", **got}, {"city": "miami", "day": "2026-12-26", "answer": None}]
    e = {"markets": [{"groupItemTitle": "46°F to 47°F", "closed": False, "outcomePrices": '["0.9", "0.1"]'}]}
    monkeypatch.setattr(live, "event", lambda c, d: e)
    live.settle(book)
    assert book[0].get("won") is None
    e["markets"][0] |= {"closed": True, "outcomePrices": '["1", "0"]'}
    live.settle(book)
    assert book[0]["won"] == 1 and np.isclose(book[0]["gain"], 1 - .37 - bets.fee(.37), atol=1e-4)
    s = live.summary(book)
    assert s["bets"] == 1 and s["done"] == 1 and s["looked"] == 2 and s["open"] == []


def test_the_champion_is_never_known_early():
    days = pd.date_range("2025-01-01", periods=120)
    champ = ["a" if (i // 10) % 2 == 0 else "b" for i in range(120)]
    m = pd.DataFrame([{"event": f"E{i}", "ticker": f"E{i}-{a}", "day": d, "answer": a, "result": "yes" if a == champ[i] else "no", "closed": (d + pd.Timedelta(hours=28)).tz_localize("UTC")} for i, d in enumerate(days) for a in "ab"])
    d = charts.cases(m, 0).set_index("event")
    assert d.champion["E11"] == "a" and d.champion["E12"] == "b" and bool(d.run["E9"]) and not d.run["E12"]            # E10's winner is known only from E12 on
    later = m.copy(); later.loc[later.day > days[60], "result"] = "no"
    a, b = charts.chances(charts.cases(m, 0), least=10).set_index("event").chance, charts.chances(charts.cases(later, 0), least=10).set_index("event").chance
    both = [e for e in a.index if int(e[1:]) <= 60]
    assert len(both) > 10 and np.allclose(a[both], b[both])


def test_mortgage_forecast_uses_only_yields_up_to_tuesday():
    g = np.random.default_rng(0); idx = pd.bdate_range("2019-01-01", "2024-12-31")
    y = pd.Series(3 + g.normal(0, .05, len(idx)).cumsum(), idx); thu = idx[idx.dayofweek == 3]
    rate = pd.Series([2 + y[(y.index >= t - pd.Timedelta(days=7)) & (y.index < t - pd.Timedelta(days=1))].mean() for t in thu], thu)[5:]
    a = mortgages.guesses(mortgages.moves(rate, y)); t = thu[250]
    assert (rate - a).abs().mean() < .4 * rate.diff().abs().mean()
    y2 = y.copy(); y2[y2.index >= t - pd.Timedelta(days=1)] += 5
    r2 = rate.copy(); r2[r2.index >= t] += 5
    assert np.isclose(mortgages.guesses(mortgages.moves(r2, y2))[t], a[t])


def test_one_no_bet_per_speech():
    at = pd.Timestamp("2025-01-01 17:00", tz="UTC")
    d = words.pick(pd.DataFrame({"ticker": ["a", "b", "c"], "event": "E", "at": [at, at, at + pd.Timedelta(days=1)], "seen": [.4, .55, .5]}))
    assert list(d.ticker) == ["b"] and d.side.iloc[0] == "no" and np.isclose(d.limit.iloc[0], .46)


def test_luck_bar_rises_with_every_idea():
    assert bets.bar(1) == bets.bar(10) == .01 and np.isclose(bets.bar(40), .0025)


def test_private_bets_stay_private_and_totals_survive_a_lost_ledger(tmp_path, monkeypatch):
    monkeypatch.setenv("TIINGO_KEY", "not a real key")
    b = lambda k, won: {"idea": "rain", "key": str(k), "answer": "KXRAIN-SECRET", "side": "yes", "paid": .4, "won": won, "gain": None if won is None else won - .4}
    book, f, shown = {"base": {}, "bets": [b(i, i % 2) for i in range(4)] + [b(9, None)]}, tmp_path / "x" / "club.bin", tmp_path / "club.json"
    t = club.totals(book)["ideas"][0]
    assert t["bets"] == 5 and t["done"] == 4 and t["gain"] is None and t["won"] is None                 # too few to show without giving prices away
    book["bets"].append(b(10, 1)); club.save(f, book)
    assert b"SECRET" not in f.read_bytes() and club.load(f, shown) == book
    shown.write_text(json.dumps(club.totals(book))); assert "SECRET" not in shown.read_text()
    f.unlink(); again = club.load(f, shown); again["bets"].append(b(11, 0)); u = club.totals(again)["ideas"][0]
    assert u["bets"] == 7 and u["done"] == 6 and np.isclose(u["gain"], (3 * .6 - 3 * .4) / 6, atol=1e-3)


def test_offers_are_the_other_sides_bids(monkeypatch):
    monkeypatch.setattr(club, "ask", lambda p: {"orderbook_fp": {"yes_dollars": [["0.30", "100"]], "no_dollars": [["0.50", "5"], ["0.60", "15"]]}})
    got = club.offers("X")
    assert np.isclose(got["no"], .70) and np.isclose(got["yes"], (15 * .4 + 5 * .5) / 20)
    assert club.place({"rules_primary": "precipitation at Central Park (KNYC) in"}) == "NYC" and club.place({"rules_primary": "precipitation at CLIBOS in Boston"}) == "BOS"


def test_live_mortgage_and_airport_bets_only_in_their_hours(monkeypatch):
    t = lambda s: pd.Timestamp(s, tz="UTC").to_pydatetime()
    assert [k for k, _ in club.airports_now(t("2026-12-24 18:00"))] == ["2026-12-27"] and [k for k, _ in club.airports_now(t("2026-12-25 16:00"))] == ["2026-12-27"]
    assert not list(club.airports_now(t("2026-12-24 16:00"))) and not list(club.airports_now(t("2026-12-25 18:00")))
    assert [k for k, _ in club.mortgages_now(t("2026-12-30 21:30"))] == ["2026-12-31"] and not list(club.mortgages_now(t("2026-12-31 14:00")))
    assert not list(club.rain_now(t("2026-12-24 21:00")))


def test_new_months_are_read_like_the_archive():
    t = [{"ticker": "A", "created_time": f"2026-03-01T10:{m:02d}:00Z", "taker_outcome_side": s, "yes_price_dollars": p, "count_fp": "6.00", "trade_id": str(m)} for m, s, p in ((50, "yes", "0.4200"), (5, "yes", "0.4000"), (7, "no", "0.3900"))]
    h = later.hours(t + t[:1]).set_index("side")
    assert np.isclose(h["first"]["yes"], 40) and np.isclose(h["last"]["yes"], 42) and h.n["yes"] == 12 and np.isclose(h["first"]["no"], 39)


def test_old_luck_alone_cannot_pass_the_second_look(tmp_path, monkeypatch):
    monkeypatch.setattr(later.bills, "rates", bills_flat); seen = {}
    monkeypatch.setattr(later, "publish", lambda id, name, labels, note, test: seen.update(test(None)))
    g = np.random.default_rng(3)
    def made(start, n, edge):
        at = pd.date_range(start, periods=n, freq="3D", tz="UTC"); p = g.uniform(.3, .6, n)
        return pd.DataFrame({"at": at, "bought": at + pd.Timedelta(hours=1), "closed": at + pd.Timedelta(days=1), "paid": p, "won": (g.random(n) < p + edge).astype(float), "ticker": "x"})
    later.verdict("t", "t", made("2022-01-01", 200, .35), made("2026-02-01", 60, -.1))
    assert not seen["checks"][1]["ok"] and seen["sealed"] is None and seen["line"] == []


def test_gas_forecast_knows_only_today():
    g = np.random.default_rng(0); days = pd.date_range("2026-09-01", periods=60); ch = np.zeros((60, 12))
    for i in range(1, 60):
        ch[i] = .7 * ch[i - 1] + g.normal(0, .004, 12)
    v = pd.DataFrame(3 + ch.cumsum(0), days, [f"S{k}" for k in range(12)]); f = pump.forecasts(v)
    t = days[50]; err = [abs(f[s, t][0] - v.at[t, s]) for s in v]; still = [abs(v.at[days[49], s] - v.at[t, s]) for s in v]
    assert np.mean(err) < np.mean(still)
    w = v.copy(); w.loc[t:] += 1; h = pump.forecasts(w)
    assert all(np.isclose(h[s, t][0], f[s, t][0]) and np.allclose(h[s, t][1], f[s, t][1]) for s in v)
    assert pump.chance(3.0, np.array([-.01, 0, .01]), 2.9) > .99 and pump.chance(3.0, np.array([-.01, 0, .01]), 3.1) < .01


def test_young_ideas_never_use_the_day_in_question():
    g = np.random.default_rng(1)
    d = pd.date_range("2023-01-02", "2026-12-13"); s = pd.Series(g.poisson(40, len(d)).astype(float), d); w = ships.weekly(s); sun = pd.Timestamp("2026-10-04")
    a = ships.forecast(w, sun); s2 = s.copy(); s2[s2.index > sun - pd.Timedelta(days=7)] = 0; b = ships.forecast(ships.weekly(s2), sun)
    assert np.isclose(a[0], b[0]) and np.allclose(a[1], b[1]) and 230 < a[0] < 330 and ships.chance(*a, 100) > .99 and ships.chance(*a, 500) < .01
    s = pd.Series(2e6 + 1e5 * (d.day_of_week.to_numpy()) + 1e5 * (d >= "2026-01-01"), d); p = screened.guesses(s); t = pd.Timestamp("2026-06-01")
    assert abs(p[t] / s[t] - 1) < .01; s3 = s.copy(); s3[s3.index >= t] *= 5; assert np.isclose(screened.guesses(s3)[t], p[t])
    at = pd.date_range("2024-01-01", periods=400, freq="1D", tz="UTC") + pd.Timedelta(hours=5); m = np.full(400, 5.2); m[200] = 7.0
    q = quakes.days(pd.Series(m, at)); big = at[200].normalize().tz_localize(None)
    assert q.top[big] == 7.0 and not q.after[big] and q.after[big + pd.Timedelta(days=1)] and q.after[big + pd.Timedelta(days=3)] and not q.after[big + pd.Timedelta(days=5)]


def test_poll_ranges_use_only_answers_already_known():
    g = np.random.default_rng(2); days = pd.date_range("2023-01-06", periods=60, freq="7D"); val = np.round(42 + g.normal(0, .3, 60).cumsum() * .3, 1); rows = []
    for d, v in zip(days, val):
        for lo in np.arange(36, 48, .5):
            lo = round(lo, 1); hi = round(lo + .4, 1)
            rows.append({"ticker": f"A-{d.date()}-{lo}", "event": f"A-{d.date()}", "source": "A", "day": d, "low": lo, "high": hi, "result": "yes" if lo <= v <= hi else "no", "closed": (d + pd.Timedelta(hours=15)).tz_localize("UTC")})
    m = pd.DataFrame(rows); t = polls.table(m); one = t[t.event == f"A-{days[40].date()}"]
    assert abs(one.chance.sum() - 1) < .02 and (one["at"] == (days[39] + pd.Timedelta(days=1, hours=17)).tz_localize("UTC")).all()
    late = m.copy(); late.loc[late.day >= days[40], "result"] = "no"; u = polls.table(late); u = u[u.event == f"A-{days[40].date()}"]
    assert np.allclose(one.chance, u.chance) and polls.span("36% to 36.4%") == (36, 36.4) and polls.span("40.8% or lower") == (-np.inf, 40.8)


def test_month_of_rain_knows_two_weeks_and_the_usual():
    g = np.random.default_rng(4); d = pd.date_range("2001-01-01", "2026-10-31"); r = pd.Series(np.where(g.random(len(d)) < .3, g.exponential(.3, len(d)), 0), d)
    m = pd.Timestamp("2026-10-01"); t = wet_month.totals(r, m); w = r.copy(); w[w.index >= "2026-10-15"] = 9
    assert len(t) == 75 and np.allclose(t, wet_month.totals(w, m)) and t.min() >= r["2026-10-01":"2026-10-14"].sum() - 1e-9
    assert wet_month.chance(t, 0) > .99 and wet_month.chance(t, 20) < .01 and wet_month.month_of("KXRAINAUSM-26OCT-7") == m and pd.isna(wet_month.month_of("KXRAINNAPAM-01OCT26-31OCT26-T6"))


def test_one_patient_offer_per_question():
    at = pd.Timestamp("2025-01-01 17:00", tz="UTC")
    d = patient.offers(pd.DataFrame({"ticker": ["a", "b", "c"], "event": "E", "at": [at, at, at + pd.Timedelta(days=1)], "seen": [.22, .33, .35]}))
    assert list(d.ticker) == ["b"]


def test_peak_uses_errors_up_to_two_days_before():
    d = pd.date_range("2026-07-01", periods=80); t = pd.DataFrame({"guess": 60000., "load": 63000.}, d); day = d[70]
    x = peak.peaks(t, day); assert len(x) == 45 and np.allclose(x, 63000)
    t.loc[t.index >= day - pd.Timedelta(days=1), "load"] = 1; assert np.allclose(peak.peaks(t, day), 63000) and peak.peaks(t, d[20]) is None


def tables(seed, names=260, edge=None):
    """Made-up yearly lists in the shape of skud/big.py."""
    g, out = np.random.default_rng(seed), {}
    for y in range(2017, 2025):
        days = pd.bdate_range(max(pd.Timestamp(y - 2, 7, 1), pd.Timestamp(2016, 1, 1)), f"{y + 1}-01-31")
        r = g.normal(0, .02, (len(days), names)) + g.normal(0, .009, (len(days), 1))
        if edge:
            edge(r, g)
        c = 50 * np.exp(np.cumsum(r, 0))
        o = np.vstack([c[:1], c[:-1]]) * np.exp(g.normal(0, .008, c.shape))
        f = lambda x: pd.DataFrame(x, days, [f"S{k}" for k in range(names)])
        out[y] = {"open": f(o), "high": f(np.maximum(o, c)), "low": f(np.minimum(o, c)), "close": f(c), "volume": f(c * 0 + 1e6), "vwap": f((o + c) / 2)}
    return out


@pytest.mark.parametrize("module", [lastmonth, tugofwar, crashday, leaders])
def test_ranked_ideas_never_see_the_future(module):
    crash = lambda r, g: r.__setitem__(slice(30, None, 40), r[30::40] - .04)
    a = tables(3, edge=crash)
    a = {y: a[y] for y in (2017, 2018)}
    days = a[2018]["close"].index
    cut = days.searchsorted(pd.Timestamp("2018-08-01"))
    b = {y: {k: v.copy() for k, v in t.items()} for y, t in a.items()}
    for k, v in b[2018].items():
        v.iloc[cut + 1:] = v.iloc[cut + 1:].to_numpy() * np.random.default_rng(9).uniform(.5, 2, v.iloc[cut + 1:].shape)
    late = b[2017]["close"].index >= pd.Timestamp("2018-01-02")                                  # last year's list runs on into this one, which must not be learned from
    for v in b[2017].values():
        v.iloc[late] = v.iloc[late].to_numpy() * 3
    x, y = module.make(a, 2018), module.make(b, 2018)
    for k in x:
        assert x[k].shape == a[2018]["close"].shape and x[k].any() and x[k].sum(1).max() < 1 + 1e-9
        assert np.allclose(x[k][:cut + 1], y[k][:cut + 1]), k


def test_ranked_ideas_find_what_is_there_and_nothing_else():
    def back(r, g):
        for t in range(21, len(r)):
            r[t] -= .004 * np.sign(r[t - 21:t - 1].sum(0))                                      # losers of the month come back
    cash = pd.Series([.02], [pd.Timestamp("2010-01-01")])
    for plant, found in ((back, True), (None, False)):
        t = tables(5, edge=plant)
        spy = t[2017]["close"].mean(axis=1).pct_change().fillna(0) * 0
        spy = pd.Series(np.random.default_rng(1).normal(3e-4, .01, 2400), pd.bdate_range("2016-01-01", periods=2400))
        r = ranked.experiment(t, spy, bills_flat(), lastmonth.make, "best", .0036)
        assert (r["checks"][1]["got"] < 1e-6) == found and set(r["levels"]) == {"best", "worst", "losers"}


def test_the_bar_for_experiments_rises():
    assert ranked.bar("something new") <= .01


def test_ladders_are_read_right_and_the_odd_step_is_found():
    assert neighbours.step("KXA-26JAN-T65", "Above 65") == 65 and neighbours.step("KXA-26JAN-0.3", "Above 0.3%") == .3
    assert np.isnan(neighbours.step("KXA-26JAN-T65", "Below 65")) and np.isnan(neighbours.step("KXA-26JAN-B65.5", "65 to 66")) and np.isnan(neighbours.step("KXA-26JAN-YES", "Above all"))
    f = neighbours.fair([1, 2, 3, 4], [.9, .6, .4, .1])
    assert np.isnan(f[0]) and np.isnan(f[3]) and .68 < f[1] < .76
    at = pd.Timestamp("2025-01-02 17:00", tz="UTC")
    look = pd.DataFrame({"ticker": [f"E-T{k}" for k in (10, 20, 30, 40)], "event": "E", "at": at, "seen": [.9, .4, .5, .1], "before": np.nan})
    d = neighbours.picks(neighbours.table(look, {t: "Above it" for t in look.ticker}))
    assert len(d) == 1 and d.ticker.iloc[0] == "E-T20" and d.side.iloc[0] == "yes" and d.limit.iloc[0] < d.chance.iloc[0]


def test_habits_use_only_questions_already_settled():
    at = pd.date_range("2024-01-01", periods=200, freq="D", tz="UTC")
    d = pd.DataFrame({"ticker": [f"t{k}" for k in range(200)], "event": [f"e{k}" for k in range(200)], "series": "A", "at": at, "closed": at + pd.Timedelta(days=3), "seen": .3, "won": 0.0})
    x = habits.learned(d)
    assert x.chance.iloc[0] == .3 and abs(x.chance.iloc[100] - (.3 - 97 * .3 / 147)) < 1e-9          # three are still open on any day
    d.loc[100:, "won"] = 1.0
    assert np.allclose(habits.learned(d).chance[:100], x.chance[:100])


def test_a_fair_price_hardly_ever_ruins_the_doubter():
    g, high, better = np.random.default_rng(0), 0, 0
    for _ in range(1500):
        p = g.uniform(.2, .8, 200)
        money = [proof.proof([(k // 2, q, int(g.random() < q + e)) for k, q in enumerate(p[:n])]) for n in (50, 100, 200) for e in (0,)]
        high += max(money) >= 100
        better += proof.proof([(k, q, int(g.random() < min(q + .2, 1))) for k, q in enumerate(p)]) >= 100
    assert high / 1500 <= .01 and better / 1500 > .8


def test_the_coach_sorts_kinds_and_reads_the_notes():
    luck = lambda z, ok=True: [{"check": "costs", "ok": ok, "got": 1}, {"check": "luck", "ok": False, "got": .5, "z": z}]
    R = [{"id": i, "name": i, "at": "2026-12-24T0%d:00:00Z" % k, "checks": luck(z, ok)} for k, (i, z, ok) in enumerate([("a", 2, True), ("b", 2.4, True), ("c", 3, False), ("d", -2, True), ("e", -2, True), ("f", -1, True)])]
    out = coach.lab(R, {"good": ["a", "b"], "costly": ["c"], "bad": ["d", "e", "f"], "new": ["x"]}, "Last round: 2026-12-24. Read.\n\n## Waiting, best first\n- **One.** Text\n- **Two.** Text\n\n## Learned\n- 2026-12-23: Old\n- 2026-12-24: New\n", "# list\na\nx\n")
    names = [k["name"] for k in out["kinds"]]
    assert names[0] == "good" and names[-1] == "bad" and out["kinds"][names.index("costly")]["ahead"] == 0 and out["kinds"][0]["score"] == 1.1
    assert out["waiting"] == ["One", "Two"] and out["learned"][0]["text"] == "New" and out["queue"] == ["x"] and out["newest"]["name"] == "f" and out["round"]["text"] == "Read."


def test_every_experiment_belongs_to_a_kind():
    import json
    from pathlib import Path
    root = Path(coach.__file__).parent
    fam = json.loads((root / "families.json").read_text())
    for lab_, f in (("stocks", "queue-stocks.txt"), ("bets", "queue.txt")):
        ids = [i for i in (root / f).read_text().split("\n") if i and not i.startswith("#")]
        assert set(ids) <= {i for v in fam[lab_].values() for i in v} and all((root / f"{i}.py").exists() for i in ids)


def test_word_bets_are_made_the_day_before_and_only_on_no():
    m = {"ticker": "KXTRUMPMENTION-26NOV06-TESL", "open_time": "2026-11-04T16:50:00Z", "close_time": "2026-11-06T23:44:31Z"}
    assert mentions.moment(m["ticker"]) == pd.Timestamp("2026-11-05 17:00", tz="UTC") and mentions.usable(m)
    assert not mentions.usable({**m, "close_time": "2026-11-05T16:00:00Z"}) and not mentions.usable({**m, "ticker": "KXAMENTION-TESL"})
    d = mentions.picks(pd.DataFrame({"ticker": list("abc"), "event": "e", "at": mentions.moment(m["ticker"]), "seen": [.10, .4, .9]}))
    assert list(d.ticker) == ["b"] and d.side.iloc[0] == "no" and abs(d.limit.iloc[0] - .61) < 1e-9


def test_clouds_are_used_only_after_the_week_is_over():
    days = pd.date_range("2013-01-01", "2015-12-31")
    sky = pd.Series(np.random.default_rng(0).uniform(0, 100, len(days)), days)
    open_ = pd.bdate_range("2013-01-01", "2015-12-31")
    h = clouds.holding(clouds.weeks(sky), open_)
    cut = pd.Timestamp("2015-06-04")                                                             # a Thursday
    later_ = sky.copy()
    later_[days > cut] = 0
    g = clouds.holding(clouds.weeks(later_), open_)
    a = slice(None, pd.Timestamp("2015-06-12"))                                                  # bought on Friday the 5th, so the gains of the 8th to the 12th are known on the 4th
    assert h.loc[a].equals(g.loc[a]) and not h.loc["2015-06-15":].equals(g.loc["2015-06-15":]) and (h.sum(axis=1) <= 1).all()
    assert h.clear.groupby(open_.to_period("W-FRI")).nunique().max() == 1


def test_lobbying_reports_and_names_are_read_right():
    f = revolving.matcher({"BA": "Boeing Company", "GD": "General Dynamics Corporation", "AXON": "Axon Enterprise, Inc. Common Stock", "V": "Visa Inc.", "MAR": "Marriott International, Inc. Class A Common Stock"})
    assert [f(n) for n in ("THE BOEING COMPANY", "General Dynamics Land Systems", "Axon Enterprise, Inc.", "Marriott International", "Visa Bulletin Reform Coalition", "Axon", "Greenberg LLP on behalf of Boeing")] == ["BA", "GD", "AXON", "MAR", None, None, None]
    who = lambda first, last, was: f"<lobbyist><lobbyistFirstName>{first}</lobbyistFirstName><lobbyistLastName>{last}</lobbyistLastName><coveredPosition>{was}</coveredPosition></lobbyist>"
    x = "<clientName>Boeing</clientName><signedDate>1/18/2019 12:45:18 PM</signedDate>" + who("Ann", "Lee", "Chief of staff, Sen. X") + who("Bo", "Ray", "N/A") + who(" ", " ", " ") + who("ANN", "LEE", "Chief of staff")
    assert revolving.report(x) == ("Boeing", pd.Timestamp("2019-01-18"), {"ANN LEE"})


def test_insiders_are_counted_from_signed_reports_and_traded_a_quarter_later():
    t = tables(1)
    day = lambda s: pd.Timestamp(s)
    f = pd.DataFrame([("S1", day("2018-11-01"), "A"), ("S1", day("2018-12-01"), "B"), ("S1", day("2018-05-01"), "A"), ("S2", day("2018-11-01"), "C"), ("S3", day("2018-04-01"), "D"), ("S1", day("2019-01-02"), "E")], columns=["ticker", "day", "who"])
    s = revolving.scores(f, day("2018-12-31"))
    assert s.S1 == 1 and s.S2 == 1 and s.S3 == -1
    W = revolving.maker(f, {2018: {"S1", "S3"}})(t, 2019)
    c = t[2019]["close"]
    q2 = (c.index >= "2019-04-01") & (c.index < "2019-07-01")
    held = lambda k, i: set(c.columns[(W[k][i] > 0).any(0)])
    assert held("best", q2) == {"S1"} and held("all", q2) == {"S1", "S2"} and held("fell", q2) == {"S3"} and not W["best"][c.index < "2019-01-01"].any()


def test_the_recorder_writes_one_line_a_day_and_survives_a_dead_source(tmp_path):
    import json

    def good():
        return [1]

    def dead():
        raise OSError("gone")
    now = datetime(2026, 12, 25, 15, tzinfo=timezone.utc)
    for d in (now, now, now.replace(day=26)):
        recorder.main((good, dead), tmp_path, d)
    rows = [json.loads(x) for x in gzip.decompress((tmp_path / "record-2026-12.jsonl.gz").read_bytes()).splitlines()]
    assert [r["at"][:10] for r in rows] == ["2026-12-25", "2026-12-26"] and rows[0]["good"] == [1] and "dead" not in rows[0]
    assert recorder.count(["Sales Lead", "Software Engineer", "Chef"]) == [3, 1, 1]


def test_wallets_only_know_the_past(tmp_path, monkeypatch):
    from lab import wallets as W
    monkeypatch.setattr(W, "HERE", tmp_path)
    c, day0 = W.db(), pd.Timestamp("2024-01-01", tz="UTC")
    names = [(day0 + pd.Timedelta(days=i)).strftime("%Y_%m_%d") for i in range(64)]

    def world(flip):
        for i, day in enumerate(names):
            t = int(W.end(day).timestamp()) - 23 * 3600
            row = lambda **k: {"condition_id": f"q{i}", "maker": "crowd", "taker": "ann", "D": 1, "p_event": .5, "price": .5, "usdc_amount": 200.0, "winning_outcome_label": "Yes", "outcome_label": "Yes", "outcome_seq": 1, "resolution_status": "resolved",
                               "category_refined": "Politics", "category": "x", "market_slug": "will-it", "block_timestamp": t} | k
            rows = [row(taker=w, p_event=.5 + i % 3 / 50, price=.5 + i % 3 / 50) for w in ("ann", "bob", "cat")] + [row(taker="late", block_timestamp=t + 60, p_event=.99, price=.99, usdc_amount=5.0)] * (i != 40)
            if i == 40:                                                                       # still open a day later, when somebody pays 60 cents, and then settled
                rows += []
            if i == 41:
                rows += [row(condition_id="q40", taker="you", p_event=.6, price=.6, usdc_amount=5.0, block_timestamp=int(W.end(names[40]).timestamp()) + 13 * 3600)]
            if i == 43:
                rows += [row(condition_id="q40", taker="late", p_event=.01 if flip else .99, price=.99, usdc_amount=5.0)]
            if flip:
                rows = [r | {"winning_outcome_label": "No"} if r["condition_id"] >= "q40" and len(r["condition_id"]) == 3 else r for r in rows]
            rows += [row(condition_id="skip", market_slug="btc-updown-5m")]
            f = tmp_path / "raw.parquet"
            pd.DataFrame(rows).to_parquet(f)
            W.boil(c, day, [(f, False)])
        W.ready(c)
        return W.bets(c, names)
    a, b = world(False), world(True)
    a, b = a[a.paid == .6], b[b.paid == .6]
    assert len(a) == len(b) == 1 and a["at"].iloc[0] == W.end(names[40])                      # what happens later changes who is right, never what was bet
    assert a.won.iloc[0] == 1 and b.won.iloc[0] == 0 and abs(a.theirs.iloc[0] - .52) < .001
    assert W.proven(c, int((day0 + pd.Timedelta(days=20)).timestamp())) == 0                  # not enough questions yet


def test_forecaster_never_sees_a_price(tmp_path, monkeypatch, capsys):
    from datetime import datetime, timezone
    from lab import ask, club
    now = datetime(2026, 12, 25, 12, tzinfo=timezone.utc)
    m = lambda i, a=.40, b=.45, end="2027-01-05T00:00:00Z": {"ticker": f"KX{i}-1", "yes_bid_dollars": str(a), "yes_ask_dollars": str(b), "close_time": end, "yes_sub_title": "Yes", "rules_primary": "If it happens", "last_price_dollars": "0.4321"}
    e = lambda i, cat="Politics", **k: {"event_ticker": f"KX{i}-E", "series_ticker": f"KX{i}", "category": cat, "title": f"Will {i}?", "markets": [m(i, **k)]}
    events = [e(i) for i in range(9)] + [e("S", "Sports"), e("MENTION"), e("SURE", a=.95, b=.97), e("WIDE", a=.2, b=.6), e("LATE", end="2027-06-01T00:00:00Z"), e("OLD")]
    q = ask.pick(events, {"KXOLD-1"}, now)
    assert len(q) == 9 and all(x["ticker"][2].isdigit() for x in q) and q == ask.pick(events[::-1], {"KXOLD-1"}, now)
    many = ask.pick([e(i, "Economics") for i in range(20)] + [e(i + 50) for i in range(20)], set(), now)
    assert len(many) == 12 and sum(x["subject"] == "Economics" for x in many) == 8
    assert not any(w in json.dumps(q) for w in ("0.4", "dollars", "price"))
    monkeypatch.setattr(ask, "ASK", tmp_path / "ask.json"); monkeypatch.setattr(ask, "SAID", tmp_path / "forecasts.json")
    ask.ASK.write_text(json.dumps({"at": "", "questions": q}))
    t = q[0]["ticker"]
    ask.write([{"ticker": t, "chance": .9, "why": "x"}], now); ask.write([{"ticker": t, "chance": .1}], now)
    assert [f["chance"] for f in ask.said()] == [.9]                                          # the first answer stands
    with pytest.raises(SystemExit):
        ask.write([{"ticker": "KXNO", "chance": .5}], now)
    monkeypatch.setattr(club, "ask", lambda p: {"orderbook_fp": {"yes_dollars": [["0.38", "100"]], "no_dollars": [["0.58", "100"]]}} if "orderbook" in p else {"market": m("0") | {"yes_bid_dollars": "0.38", "yes_ask_dollars": "0.42", "result": "yes"}})
    (key, make), = club.forecasts_now(now)
    b = make()
    assert key == t and b["side"] == "yes" and b["paid"] == .42 and b["chance"] == .65 and b["said"] == {"ticker": t, "ours": .9, "price": .4}
    assert not list(club.forecasts_now(datetime(2026, 12, 27, tzinfo=timezone.utc)))
    book = {"base": {}, "bets": [], "said": [b["said"]] * 1}
    club.settle(book)
    assert book["said"][0]["yes"] == 1 and club.totals(book)["closer"] == {"said": 1, "done": 1, "ours": None, "price": None}


def test_first_big_trades_are_weighed_against_their_price(tmp_path, monkeypatch):
    from lab import seventeen as S, wallets as W
    monkeypatch.setattr(S, "HERE", tmp_path); monkeypatch.setattr(W, "HERE", tmp_path)
    c = W.db()
    row = lambda i, v, q, buy=True, k="a", won="Yes": {"condition_id": k, "asset_id": k + "1", "block_timestamp": 1_700_000_000 + i, "price": q, "usdc_amount": v, "D": 1 if buy else -1, "p_event": q, "taker_direction": "BUY" if buy else "SELL",
                                                       "winning_outcome_label": won, "outcome_label": "Yes", "outcome_seq": 1, "resolution_status": "resolved", "market_slug": "x"}
    rows = [row(i, 5.0, .5) for i in range(30)] + [row(40, 150.0, .6), row(41, 900.0, .7), row(42, 5.0, .6, False)]
    pd.DataFrame(rows).to_parquet(tmp_path / "raw.pq")
    S.boil(c, "2023_11_14", tmp_path / "raw.pq")
    r = S.answers(c)
    assert r["tick"] == (1.0, 3) and len(r["first"]) == 1 and r["first"].paid[0] == .6 and r["first"].right[0] == 1    # the $150 one came first, the $900 one is bigger but late
    assert abs(r["dear"].set_index("b").gain[5] - .5) < 1e-9


def test_busy_stock_day_trades():
    from lab import inplay as I
    m = lambda *k: tuple(np.array(x, float) for x in zip(*k))                                 # minutes of (open, high, low, close)
    assert I.trade(*m((10, 10.5, 9.9, 10.4), (10.4, 10.9, 10.3, 10.8)), 1, 11, .2) is None
    assert abs(I.trade(*m((10, 11.1, 10.95, 11), (11, 12, 10.9, 12)), 1, 11, .2) - 1 / 11) < 1e-9
    assert abs(I.trade(*m((10, 11.1, 10.5, 11), (11, 12, 10.9, 12)), 1, 11, .2) + .2 / 11) < 1e-9        # touched both in one minute: the loss counts
    assert abs(I.trade(*m((10, 11.1, 10.95, 11), (10, 12, 9, 12)), 1, 11, .2) + 1 / 11) < 1e-9           # it jumped past the stop
    assert abs(I.trade(*m((9.1, 9.15, 8.9, 9), (9, 9.05, 8, 8)), -1, 9, .2) - 1 / 9) < 1e-9
    b = lambda v, o=20, c=21: {"o": o, "h": 22, "l": 19, "c": c, "v": v}
    got = I.choose({"A": b(300), "B": b(900, c=19), "C": b(50), "D": b(900, o=4), "E": b(500), "F": b(500)}, dict.fromkeys("ABCDEF", 100), {**dict.fromkeys("ABCDF", .05), "E": .01}, {**dict.fromkeys("ABCDE", 2e6), "F": 5e5})
    assert [(k[0], k[1], k[2]) for k in got] == [("B", -1, 19), ("A", 1, 22)] and abs(got[0][3] - .1) < 1e-9
    d = pd.bdate_range("2020-01-01", periods=30)
    t = {k: pd.DataFrame({"A": np.full(30, v)}, d) for k, v in (("high", 11.), ("low", 9.), ("close", 10.), ("volume", 1e6))}
    t["high"].iloc[20] = 99
    r = I.usual_range(t)[0]
    assert abs(r.A.iloc[20] - .2) < 1e-6 and r.A.iloc[21] > .2                                 # today's range is only known tomorrow


def test_survivors_are_chosen_from_earlier_months_only():
    from lab import fame, survivors as V
    g, days = np.random.default_rng(3), pd.date_range("1990-01-31", periods=180, freq="ME")
    lead = pd.DataFrame(g.normal(0, 1, (180, 70)), days, [f"s{i}" for i in range(70)])
    lead.iloc[:, :20] += 1.0
    year = pd.Series(1989, lead.columns); year["s0"] = 1996
    a = V.walk(lead, lead + 1, year)
    late = lead.copy(); late[late.index >= "2000-01-01"] *= -1
    b = V.walk(late, late + 1, year)
    x = a.index.year < 2000
    assert a.index[0].year == 1995 and a[x].equals(b[x]) and a.best.mean() > .8 and a["all"].mean() < .5
    k = b.index.year == 2000
    assert np.allclose(b.best[k], -a.best[k])                                                  # the first year after the turn was still chosen on the old months
    m, _ = fame.pull(pd.Series([10., 0, 0, 0]), pd.Series([9., 1, 1, 1]))
    assert m[0] < 5


def test_day_trade_judge_keeps_its_old_costs():
    d = pd.bdate_range("2017-01-02", periods=400); r = pd.Series(.001, d)
    assert minutes.seen(r, r * 0 + 2)["ahead"] == pytest.approx(.0008) and minutes.seen(r, r * 0 + 2, .0005)["ahead"] == pytest.approx(0)


def test_power_says_when_a_test_is_hopeless():
    from lab import power
    assert power.bets(114, .5, .09, .0037) < 1 / 3 < power.bets(500, .5, .09, .0037) and power.stocks(6, .013, .05, .003) < .05
    assert abs(power.bets(100, .5, 0, .01) - .01) < 1e-6                                       # with nothing behind it, only luck passes


def test_long_downloads_sign_in_again(monkeypatch):
    from lab import inplay as I
    now, seen = [0.0], []
    monkeypatch.setattr(I, "bars", lambda get, host, headers, **q: (seen.append(headers) or {}, 1))
    d = I.Door(lambda n=[0]: (n.append(0), ("h", len(n)))[1], lambda: now[0])
    for t in (0, 300, 700, 900, 1400):
        now[0] = t; d.bars(symbols="A")
    assert seen == [2, 2, 3, 3, 4]


def test_a_busy_price_source_is_not_an_alarm_unless_it_lasts(tmp_path, monkeypatch):
    from datetime import datetime, timezone
    from urllib.error import HTTPError
    monkeypatch.setattr(watch, "SHOWN", tmp_path / "watch.json")
    e = lambda c: HTTPError("u", c, "", {}, None)
    assert not watch.only_busy(e(429))
    watch.SHOWN.write_text(json.dumps({"at": "2026-12-25T00:00:00Z"}))
    t = lambda d: datetime(2026, 12, d, 2, tzinfo=timezone.utc)
    assert watch.only_busy(e(429), t(25)) and not watch.only_busy(e(401), t(25)) and not watch.only_busy(e(429), t(27)) and not watch.only_busy(TimeoutError(), t(25))


def test_long_bonds_are_held_for_the_last_three_days_of_a_month():
    from lab import longer, monthend
    days = pd.bdate_range("2020-01-01", "2020-05-15")
    last, first = (x["tlt"] for x in longer.ends(days))
    on = lambda p, m: list(p.index[(p > 0) & (p.index.month == m)].astype(str))
    assert on(last, 2) == ["2020-02-26", "2020-02-27", "2020-02-28"] and on(first, 3) == ["2020-03-02", "2020-03-03", "2020-03-04"]
    assert last.sum() == 12 and not on(last, 5)                                                # May isn't over, so nobody knows its last days from these prices
    assert longer.ends(pd.bdate_range("2020-01-01", "2020-04-15"))[0]["tlt"].equals(last[:"2020-04-15"])
    g = np.random.default_rng(1)
    c = pd.DataFrame(100 * np.cumprod(1 + g.normal(0, .012, (len(days), 2)), 0), days, ["spy", "tlt"])
    c.loc["2020-02-10":, "spy"] *= 1.2                                                         # stocks win February, so monthend.py buys bonds then
    rest = longer.others(last.to_frame(), c)["tlt"]
    assert monthend.holding(c)["bonds"].loc["2020-02-28", "tlt"] == 1 and not on(rest, 2) and on(rest, 1) == on(last, 1)
    late = c.copy(); late.loc["2020-04-01":] *= g.uniform(.5, 2, (len(late.loc["2020-04-01":]), 2))
    assert longer.others(last.to_frame(), late)["tlt"][:"2020-03-31"].equals(rest[:"2020-03-31"])


def test_the_month_end_bond_test_finds_what_is_there_and_nothing_else():
    from lab import longer
    days, g = pd.bdate_range("2003-01-01", "2025-12-31"), np.random.default_rng(5)
    r, last = g.normal(1e-4, .009, len(days)), longer.ends(days)[0]
    spy = pd.Series(100 * np.cumprod(1 + g.normal(4e-4, .011, len(days))), days)
    p = {}
    for edge in (0, .0025):
        c = pd.DataFrame({"tlt": 100 * np.cumprod(1 + r + edge * last["tlt"].to_numpy())}, days)
        p[edge] = clock.judge(last, c, spy, longer.START, longer.REACH, {}, cost=longer.COST, need=.003)["checks"][1]["got"]
        flip = c.copy(); flip.loc["2023-01-02":] *= g.uniform(.5, 2, (len(flip.loc["2023-01-02":]), 1))
        assert clock.judge(last, flip, spy, longer.START, longer.REACH, {}, cost=longer.COST, need=.003)["checks"][1]["got"] == p[edge]      # hidden years don't leak
    assert p[.0025] < .003 < p[0]


def test_ai_shares_are_guessed_from_earlier_days_only():
    g = np.random.default_rng(6); d = pd.date_range("2025-10-01", "2026-12-24"); weekend = (d.dayofweek >= 5) * .5
    p = pd.Series(100 / (1 + np.exp(2 + weekend + g.normal(0, .05, len(d)))), d); y, day = aishares.odds(p), pd.Timestamp("2026-11-07"); a = aishares.guesses(p)
    z = slice("2026-06-01", "2026-12-24"); assert (y - a)[z].abs().mean() < .6 * y.diff()[z].abs().mean()                                                  # finds the weekend habit
    q = p.copy(); q[q.index >= day] = 60.; b = aishares.guesses(q); assert np.isclose(a[day], b[day]) and not np.isclose(a[day + aishares.DAY], b[day + aishares.DAY])
    x = aishares.possible(y, a, day); assert len(x) == 60 and np.allclose(x, aishares.possible(aishares.odds(q), b, day)) and aishares.possible(y, a, pd.Timestamp("2026-01-05")) is None
    assert aishares.day_of({"rules_primary": "If the Google Vercel share of AI Gateway requests across the top labs for Dec 18, 2026 is above 9.7%, then"}) == pd.Timestamp("2026-12-18") and pd.isna(aishares.day_of({}))
    assert len(aishares.SERIES) == 10


def test_a_lost_question_or_a_changed_key_does_not_stop_the_paper_bets(tmp_path, monkeypatch):
    from lab import club
    def ask(path):
        if path == "historical/markets/OLD":
            return {"market": {"result": "yes"}}
        raise OSError("404")
    monkeypatch.setattr(club, "ask", ask)
    book = {"base": {}, "bets": [{"answer": a, "side": "yes", "paid": .5, "won": None} for a in ("GONE", "OLD")]}
    club.settle(book)
    assert [b["won"] for b in book["bets"]] == [None, 1]
    monkeypatch.setenv("TIINGO_KEY", "old"); club.save(tmp_path / "x.bin", book)
    monkeypatch.setenv("TIINGO_KEY", "new")
    assert club.load(tmp_path / "x.bin", tmp_path / "none.json") == {"base": {}, "bets": []}


def test_bonds_at_month_end_are_followed():
    d = pd.DatetimeIndex(["2026-12-24", "2026-12-28", "2026-12-29", "2026-12-30", "2026-12-31"])
    assert watch.last_days(pd.DataFrame({"tlt": 100., "spy": 100.}, d[:2])) is None
    r = watch.last_days(pd.DataFrame({"tlt": [100, 100, 101, 102, 103.], "spy": 100.}, d))
    assert r["used"] == 1 and r["gain"] == pytest.approx(.029, abs=1e-3)


def test_insurance_is_judged_on_what_spy_does_not_explain():
    from lab import insurance
    d = pd.bdate_range("2007-06-20", "2022-12-30"); g = np.random.default_rng(3)
    m = pd.Series(g.normal(.0004, .01, len(d)), d); cash = pd.Series(.00005, d); need = .001
    copy = insurance.judge(.6 * m + .4 * cash, m, cash, need)
    assert abs(copy["beta"] - .6) < .03 and not copy["checks"][1]["ok"] and copy["sealed"] is None
    x = .6 * m + pd.Series(g.normal(.0004, .002, len(d)), d)
    assert insurance.judge(x, m, cash, need, {})["checks"][1]["ok"]


def test_news_is_bought_after_it_came_in_and_never_twice():
    from lab import instant as I
    days = [tuple(pd.Timestamp(f"{d} {h}", tz=I.NY) for h in ("09:30", "16:00")) for d in ("2026-06-01", "2026-06-02", "2026-06-03", "2026-06-04")]
    w = lambda t: str(I.when(t, days))[:16]
    assert w("2026-06-01T14:00:20Z") == "2026-06-01 10:02" and w("2026-06-01T11:00:00Z") == "2026-06-01 09:31" and w("2026-06-01T19:55:00Z") == "2026-06-02 09:31" and I.when("2026-06-04T21:00:00Z", days) is None
    dates = [str(a.date()) for a, _ in days]
    def bar(d, f): ix = pd.date_range(f"{d} 09:30", f"{d} 15:59", freq="min", tz=I.NY); v = f(np.arange(len(ix))); return pd.DataFrame({"open": v, "close": v}, ix)
    minute = {(d, s): bar(d, (lambda n, d=d: np.full(len(n), 100. + (d > dates[0]) * 10)) if s == "A" else (lambda n: np.full(len(n), 50.))) for d in dates for s in ("A", "SPY")}
    t = pd.Timestamp("2026-06-01 10:02", tz=I.NY)
    r = I.trades([("A", t, .95), ("A", t + pd.Timedelta(hours=1), .95), ("A", t + pd.Timedelta(days=1), .95), ("A", t + pd.Timedelta(days=2), .95), ("A", t, -.95)], minute, dates)
    assert list(r.day) == [dates[0], dates[2]] and r.next.iloc[0] == pytest.approx(.1) and r.same.iloc[0] == 0 and r.next_spy.iloc[0] == 0


def test_the_feds_calendar_is_read_and_only_planned_meetings_count():
    from lab import fedday as F
    past = '<a href="/monetarypolicy/fomchistorical2002.htm">2002</a><a href="/monetarypolicy/fomchistorical2013.htm">2013</a>'
    y13 = "".join(f'<h5 class="panel-heading">{x} - 2013</h5>' for x in ("January 29-30 Meeting", "April/May 30-1 Meeting", "July 31-August 1  Meeting", "December 9 Meeting", "December 10 Meeting", "March 2 (unscheduled) Meeting", "March 17-18 (cancelled) Meeting", "October 16 Conference Call", "August 27 (notation vote)", "September 18 Meeting"))
    row = lambda m, d: f'<div class="fomc-meeting__month col"><strong>{m}</strong></div>\n<div class="fomc-meeting__date col">{d}</div>'
    now = "<h4><a>2024 FOMC Meetings</a></h4>" + row("January", "30-31") + row("Apr/May", "30-1") + row("March", "19-20*") + row("August", "22 (notation vote)") + "<h4><a>2023 FOMC Meetings</a></h4>" + row("Jan/Feb", "31-1")
    asked = []
    def get(url):
        asked.append(url)
        return past if url == F.PAST else now if url == F.NOW else y13
    assert [str(d.date()) for d in F.meetings(get)] == ["2013-01-30", "2013-05-01", "2013-08-01", "2013-09-18", "2013-12-10", "2023-02-01", "2024-01-31", "2024-03-20", "2024-05-01"]
    assert "https://www.federalreserve.gov/monetarypolicy/fomchistorical2013.htm" in asked and not any("2002" in u for u in asked)
    full = [pd.Timestamp(y, m, 5) for y in range(2003, 2026) for m in range(1, 9) if (y, m) != (2020, 1)]
    assert F.sound(full, 2025) == full
    with pytest.raises(SystemExit):
        F.sound(full[1:], 2025)


def test_the_fed_day_earns_one_day_and_the_hidden_years_do_not_leak():
    from lab import fedday as F
    days, g = pd.bdate_range("2003-01-01", "2025-12-31"), np.random.default_rng(8)
    at = [d for _, m in pd.Series(days, days).groupby(days.to_period("M")) if m.index[0].month in (1, 3, 5, 6, 7, 9, 11, 12) for d in [m.index[12]]]
    held = clock.window(days, [*at, pd.Timestamp("2026-01-28")], 0, 0, "spy")                          # a meeting still to come changes nothing
    assert held["spy"].sum() == len(at) and held.loc[at, "spy"].all()
    r, p = g.normal(3e-4, .011, len(days)), {}
    for edge in (0, .006):
        c = pd.DataFrame({"spy": 100 * np.cumprod(1 + r + edge * held["spy"].to_numpy())}, days)
        test = lambda c: clock.judge(held, c, c["spy"], F.START, F.REACH, {}, cost=F.COST, need=.0026)["checks"][1]["got"]
        p[edge] = test(c)
        flip = c.copy(); flip.loc["2023-01-02":] *= g.uniform(.5, 2, (len(flip.loc["2023-01-02":]), 1))
        assert test(flip) == p[edge]
    assert p[.006] < .0026 < p[0]


def test_political_favourites_know_nothing_of_the_future(tmp_path, monkeypatch):
    utc = lambda s: pd.Timestamp(s, tz="UTC")
    assert favourites.looks(utc("2024-01-10 15:00"), utc("2024-03-01 12:00")) == [utc("2024-01-13 17:00"), utc("2024-02-01 17:00")]
    assert favourites.looks(utc("2024-01-10"), utc("2024-01-12")) == [] and favourites.looks(utc("2024-01-10"), utc("2024-02-20"), first=utc("2024-02-01")) == [utc("2024-02-01 17:00")]
    assert np.isclose(favourites.stretched(.5), .5) and .77 < favourites.stretched(.7) < .78 and np.isclose(favourites.stretched(.3) + favourites.stretched(.7), 1)
    at = utc("2024-01-13 17:00")
    w = favourites.wanted(pd.DataFrame({"ticker": list("abcd"), "event": ["E", "E", "F", "G"], "at": at, "seen": [.8, .4, .2, .55]}))
    assert dict(zip(w.ticker, w.side)) == {"a": "yes", "c": "no"} and (w.edge < .08).all()

    markets = pd.DataFrame({"ticker": ["a", "b"], "event_ticker": ["E", "F"], "result": ["yes", "no"], "open_time": utc("2024-01-10 15:00"), "close_time": utc("2024-03-05"), "volume": 99.0})
    def run(late):
        rows = [("a", "2024-01-13 10:00", "yes", 80), ("a", "2024-01-13 18:00", "yes", 97), ("a", "2024-02-01 10:00", "yes", 75), ("a", "2024-02-01 19:00", "yes", 76), ("a", "2024-03-01 10:00", "yes", late), ("a", "2024-03-01 19:00", "yes", late)]
        h = pd.DataFrame([{"ticker": t, "hour": utc(d), "side": s, "first": float(p), "last": float(p), "n": 50.0} for t, d, s, p in rows])
        markets.to_parquet(tmp_path / "m.parquet"); h.to_parquet(tmp_path / "h.parquet")
        monkeypatch.setattr(bets, "MARKETS", tmp_path / "m.parquet"); monkeypatch.setattr(bets, "HOURS", tmp_path / "h.parquet")
        monkeypatch.setattr(bets, "CACHE", tmp_path)
        c = bets.db()
        return favourites.bets(c, c.execute(f"SELECT ticker, event_ticker AS event, open_time, close_time FROM '{tmp_path / 'm.parquet'}'").df())
    a, b = run(80), run(20)
    assert len(a) == 1 and a["at"].iloc[0] == utc("2024-02-01 17:00") and a.paid.iloc[0] == .76                    # too dear the first time, filled the second
    assert a[["ticker", "side", "at", "paid"]].equals(b[["ticker", "side", "at", "paid"]])


def test_deadlines_after_the_data_end_are_left_out():
    end, ok = pd.Timestamp("2026-12-24", tz="UTC"), favourites.usable
    assert not ok("Will Dario Amodei visit the White House before Jan 1, 2027?", end) and not ok("Will a justice retire in 2026?", end) and not ok("Will it pass by December 2026?", end) and not ok("Will it pass before 2027?", end)
    assert ok("Will it pass before Jun 1, 2026?", end) and ok("Will Thien Ho place first in the 2026 CA-06 primary?", end) and ok("Will Katie Hobbs win Pinal County?", end) and ok("Will he win by May 2026?", end)
    assert not ok("What will the president say in May?", end)
    assert favourites.half("KXA-26") == favourites.half("KXA-26") and 400 < sum(favourites.half(f"E{i}") for i in range(1000)) < 600


def test_the_drifting_mix_buys_what_fell_behind_a_day_later_and_knows_no_future():
    from lab import drift as F
    days = pd.bdate_range("2003-01-01", periods=40)
    flat = pd.DataFrame(100.0, days, ["spy", "ief"])
    assert (F.drift(flat) == 0).all() and F.books(flat)["main"].to_numpy().sum() == 0                   # no signal yet, no trade
    c = flat.copy(); c.loc[days[10]:, "spy"] = 95.0; c.loc[days[20]:, "spy"] = 115.0
    d, b = F.drift(c), F.books(c)["main"]
    share = .6 * .95 / (.6 * .95 + .4)
    assert np.isclose(d.iloc[10], share - .6) and d.iloc[11] == pytest.approx((share - .6) * (F.FAR > .6 - share).mean())      # 1.2% light: funds that act at 1.2% or less are back at 60% the next day
    assert b.iloc[:12].to_numpy().sum() == 0 and (b.spy.iloc[12:22] == 1).all() and (b.ief.iloc[22:] == 1).all() and (b.sum(axis=1) <= 1).all()
    assert (F.books(c)["stocks"].ief == 0).all() and F.books(c)["stocks"].spy.equals(b.spy)
    g = np.random.default_rng(3); days = pd.bdate_range("2003-01-01", periods=600)
    x = pd.DataFrame(100 * np.cumprod(1 + g.normal(0, [.012, .004], (600, 2)), 0), days, ["spy", "ief"])
    late = x.copy(); late.iloc[400:] *= g.uniform(.5, 2, (200, 2))
    for k, p in F.books(x).items():
        if k != "away":                                                                           # that one is only shown, and only counts days of finished months
            assert p.iloc[:401].equals(F.books(late)[k].iloc[:401]), k
    assert not F.books(x)["main"].equals(F.books(late)["main"])


def test_the_drifting_mix_finds_a_push_that_is_there_and_the_hidden_years_do_not_leak():
    from lab import drift as F
    days, p = pd.bdate_range("2002-08-01", "2025-12-31"), {}
    for push in (0, .6):
        g, w, late, r = np.random.default_rng(4), np.full(26, .6), 0.0, np.zeros((len(days), 2))
        for t in range(len(days)):
            s, b = g.normal(4e-4, .011) - push * late, g.normal(1e-4, .004)
            r[t] = s, b
            w = w * (1 + s) / (w * (1 + s) + (1 - w) * (1 + b)); late = (w - .6).mean(); w = np.where(np.abs(w - .6) >= F.FAR, .6, w)
        c = pd.DataFrame(100 * np.cumprod(1 + r, 0), days, ["spy", "ief"])
        test = lambda c: clock.judge(F.books(c)["main"], c, c["spy"], F.START, None, {}, cost=F.COST, need=.0025)["checks"][1]["got"]
        p[push] = test(c)
        flip = c.copy(); flip.loc["2023-01-02":] *= g.uniform(.5, 2, (len(flip.loc["2023-01-02":]), 2))
        assert test(flip) == p[push]
    assert p[.6] < .0025 < p[0]


def test_new_formulas_do_not_give_many_stocks_the_same_score():
    """Ties go to whoever stands first on the list, and that is the busiest stock. Such a formula says little and holds the giants. The old ones have run and stay as they are."""
    from lab import mill as M
    old = {"Gap left open", "Wild days without a gain", "Wild half year without a gain", "Wild on its own without a gain", "Biggest day in a falling stock", "Days everybody traded", "Wild year without a gain", "Wild half year, still falling",
           "Biggest of its own days in a falling stock", "Fell on its heaviest day", "Stuck under its high"}
    g, days = np.random.default_rng(3), pd.bdate_range("2019-01-01", periods=300)
    c = 50 * np.exp(np.cumsum(g.normal(0, .02, (300, 400)), 0))
    f = lambda x: pd.DataFrame(x, days)
    t = {"open": f(c * g.uniform(.995, 1.005, c.shape)), "high": f(c * g.uniform(1.006, 1.02, c.shape)), "low": f(c * g.uniform(.98, .994, c.shape)), "close": f(c), "volume": f(g.uniform(1e5, 1e6, c.shape)), "vwap": f(c * g.uniform(.996, 1.004, c.shape))}

    def tied(formula):
        with np.errstate(all="ignore"):
            s = np.nan_to_num(M.score(formula, t)[270:], nan=-np.inf)
        last = np.sort(s, 1)[:, [-50]]                                                             # the score of the last one that is bought
        return float((s == last).sum(1).mean())
    by = {x["name"]: x["formula"] for x in M.lines(M.LIST.read_text(encoding="utf-8"))}
    assert tied(by["Wild year without a gain"]) > 150
    bad = {n: tied(x) for n, x in by.items() if n not in old}
    assert not {n: k for n, k in bad.items() if k > 40}


def test_third_place_on_new_months_fetches_whole_questions_and_knows_no_future(monkeypatch, tmp_path):
    from lab import thirds_again as R
    utc = lambda s: pd.Timestamp(s, tz="UTC")
    assert not set(R.PRICES) & set(R.HEAT) and len(set(R.HEAT)) == 40 and all(x.startswith(("KXHIGH", "KXLOWT")) for x in R.HEAT)
    assert R.drawn("KXWTI-26MAR05") and 280 < sum(R.drawn(f"KXHIGHNY-{i}") for i in range(1000)) < 390

    ends = {"A": "2026-03-03T21:00:00Z", "B": "2026-12-26T21:00:00Z", "C": "2026-01-10T21:00:00Z"}                    # B ends too late and C too early
    listed = [{"ticker": f"KXWTI-{e}-{k}", "event_ticker": f"KXWTI-{e}", "result": "yes" if k == 0 else "no", "open_time": "2026-01-05T00:00:00Z", "close_time": z, "volume_fp": "500"} for e, z in ends.items() for k in range(4)]
    price = {0: .5, 1: .3, 2: .2, 3: .1}

    def run(late, last_result="no"):
        def pages(path, key):
            if key == "markets":
                return [m | ({"result": last_result} if m["ticker"].endswith("-2") else {}) for m in listed] if "series_ticker=KXWTI" in path and path.startswith("historical") else []
            t = path.split("ticker=")[1].split("&")[0]
            p, n = price[int(t[-1])], {"2": 90, "3": 40}.get(t[-1], 200)
            rows = [("2026-03-02T15:10:00Z", p, "yes", n), ("2026-03-02T18:10:00Z", p, "no", 50), ("2026-03-02T23:30:00Z", late, "no", 900), ("2026-03-03T15:00:00Z", late, "yes", 900)]
            return [{"ticker": t, "created_time": a, "taker_outcome_side": s, "yes_price_dollars": str(q), "count_fp": str(c), "trade_id": f"{t}{i}", "junk": 1} for i, (a, q, s, c) in enumerate(rows)]
        monkeypatch.setattr(later, "pages", pages)
        monkeypatch.setattr(heat, "get", lambda url: '{"trades_created_ts": "2026-11-23T00:00:00Z"}')
        monkeypatch.setattr(bets, "CACHE", tmp_path)
        ms = R.answers(["KXWTI"])
        assert {m["event_ticker"] for m in ms} == {"KXWTI-A"} and len(ms) == 4
        before = bets.MARKETS, bets.HOURS
        b = R.bets(R.tables(ms))
        assert (bets.MARKETS, bets.HOURS) == before
        return b
    a, b, c = run(.5), run(.05), run(.05, "yes")
    assert len(a) == 1 and a["at"].iloc[0] == utc("2026-03-02 17:00") and np.isclose(a.paid.iloc[0], .8) and a.won.iloc[0] == 1    # third place, traded more than the fourth
    assert a[["at", "bought", "paid", "won"]].to_dict("records") == b[["at", "bought", "paid", "won"]].to_dict("records") and c.won.iloc[0] == 0 and c.paid.iloc[0] == a.paid.iloc[0]


def test_film_scores_a_week_early_bet_no_on_the_middle_step_and_know_no_future(monkeypatch, tmp_path):
    from lab import reviews as R
    utc = lambda s: pd.Timestamp(s, tz="UTC")
    assert len(R.STUDY) == 54
    end = {"KXRT-AAA": "2025-03-17 14:00", "KXRT-BBB": "2025-03-14 14:00", "KXRT-ZER": "2025-03-17 14:00"}                  # a Monday, a Friday, and a film the study priced
    seen = {"60": 88, "70": 66, "80": 52, "90": 30}
    m = [{"ticker": f"{e}-{k}", "event_ticker": e, "series": "KXRT", "title": "A film Rotten Tomatoes score?", "yes_sub_title": k, "open_time": utc("2025-02-20"), "close_time": utc(z), "volume": 100} for e, z in end.items() for k in seen]
    c = bets.db()

    def run(after, result):
        h = [{"ticker": x["ticker"], "hour": utc(t), "side": s, "first": p, "last": p, "n": n} for x in m for t, s, p, n in (
            ("2025-03-10 12:00", "yes", seen[x["yes_sub_title"]], 50), ("2025-03-11 09:00", "no", seen[x["yes_sub_title"]] - 4, 50), ("2025-03-11 18:00", "no", after, 50), ("2025-03-16 12:00", "yes", after, 900))]
        for name, rows in (("markets", [x | {"result": result} for x in m]), ("hours", h)):
            pd.DataFrame(rows).to_parquet(tmp_path / f"{name}.parquet")
        monkeypatch.setattr(bets, "MARKETS", tmp_path / "markets.parquet")
        monkeypatch.setattr(bets, "HOURS", tmp_path / "hours.parquet")
        return R.bets(c, utc("2025-01-01"), utc("2025-07-01"), R.STUDY)
    a, b, w = run(50, "no"), run(3, "no"), run(3, "yes")
    assert list(a.ticker) == ["KXRT-AAA-70"] and a["at"].iloc[0] == utc("2025-03-10 17:00") and a.side.iloc[0] == "no" and np.isclose(a.paid.iloc[0], .38) and np.isclose(a["limit"].iloc[0], .39) and a.won.iloc[0] == 1
    known = ["ticker", "at", "bought", "paid", "limit"]
    assert a[known].to_dict("records") == b[known].to_dict("records") == w[known].to_dict("records") and w.won.iloc[0] == 0
    assert R.bets(c, utc("2025-04-01"), utc("2025-07-01")).empty


def test_the_map_tells_luck_from_signal():
    import random
    from lab import signal_map as G
    g = random.Random(4)
    dice = G.kind("dice", "bets", [(g.gauss(0, 1), str(i), None) for i in range(400)])
    good = G.kind("good", "bets", [(g.gauss(.5, 1.6), str(i), .3) for i in range(60)])
    bad = G.kind("bad", "bets", [(-abs(g.gauss(0, 2.5)), str(i), None) for i in range(60)])
    assert (dice["says"], dice["keep"], good["says"], bad["says"]) == ("luck", 0, "winners", "losers")
    assert good["best"][0]["believed"] < good["best"][0]["score"] and good["again"]["then"] == .3 and dice["again"] is None
    assert not G.lone({"first": {"z": 1}, "from": "x"}) and G.lone({"first": {"z": 1}}) and not G.lone({"broke": 1})


def test_the_map_is_made_and_saved_by_the_queue():
    from pathlib import Path
    text = (Path(__file__).parents[1] / ".github/workflows/queue.yml").read_text()
    assert "lab.signal_map" in text and "site/signal.json" in text


def weather_made_up(seed=0, days=150):
    g, rows = np.random.default_rng(seed), []
    for st, usual in (("KNYC", 60), ("KMDW", 50), ("KMIA", 80), ("KDEN", 55)):
        for kind in degrees.KINDS:
            for d in pd.date_range("2026-04-03", periods=days):
                true, hard = usual + g.normal(0, 8), g.choice([1.0, 3.0])                       # some days are three times as hard, and the Blend says so
                rows.append({"station": st, "day": d, "kind": kind, "y": round(true), "nbm": true + 2 + g.normal(0, 1.5 * hard), "doubt": 1.5 * hard, **{m: true - 1 + g.normal(0, 1.5 * hard) for m in degrees.RUNS}})
    return pd.DataFrame(rows)


def test_five_weather_models_learn_only_from_reports_already_out():
    d, t = weather_made_up(), pd.Timestamp("2026-08-10")
    f = degrees.forecasts(d, t, t, year=100)
    w = d.copy(); w.loc[w.day >= t - pd.Timedelta(days=1), "y"] += 30                           # yesterday's report isn't out either at the moment of the decision
    w.loc[w.day > t, degrees.MODELS + ["doubt"]] = 5
    h = degrees.forecasts(w, t, t, year=100)
    assert len(f) == 8 and np.allclose(f.mid, h.mid) and np.allclose(f["size"], h["size"]) and np.allclose(np.stack(f["shape"]), np.stack(h["shape"])) and all(np.array_equal(a, b) for a, b in zip(f.misses, h.misses))
    w = d.copy(); w.loc[w.day == t - pd.Timedelta(days=2), "y"] += 30
    assert not np.allclose(f.mid, degrees.forecasts(w, t, t, year=100).mid)
    a = degrees.closer(degrees.forecasts(d, pd.Timestamp("2026-08-05"), pd.Timestamp("2026-08-28"), year=100))
    assert degrees.holds(a) and a["high"]["typical miss"]["mix"] < a["high"]["typical miss"]["rule"] and a["low"]["score"]["mix"] > a["low"]["score"]["flat"]
    r = next(f.itertuples()); p = [degrees.chances(r, a, b) for a, b in ((-np.inf, 58), (59, 60), (61, np.inf))]
    assert all(abs(sum(x[k] for x in p) - 1) < 1e-6 for k in degrees.NAMES)


def test_a_missing_weather_model_is_replaced_and_two_missing_ones_too():
    d, t = weather_made_up(), pd.Timestamp("2026-08-10"); d.loc[d.day == t, ["aifs", "ifs"]] = np.nan
    f = degrees.forecasts(d, t, t, year=100); assert len(f) == 8 and f.mid.notna().all()
    d.loc[d.day == t, "gfs"] = np.nan; assert degrees.forecasts(d, t, t, year=100).empty


def test_a_weather_day_is_a_day_in_standard_time():
    h = pd.Series(np.arange(72.0), pd.date_range("2026-07-01", periods=72, freq="h"))
    assert degrees.extremes(h, pd.Timestamp("2026-07-02"), -5) == (52, 29) and np.isnan(degrees.extremes(h, pd.Timestamp("2026-07-04"), -5)[0])
    text = "runtime,ftime,txn,xnd\n2026-07-01 18:00:00+00:00,2026-07-02 00:00:00+00:00,70,1\n2026-07-01 18:00:00+00:00,2026-07-02 12:00:00+00:00,60,2\n2026-07-01 19:00:00+00:00,2026-07-03 00:00:00+00:00,81,3\n2026-07-01 07:00:00+00:00,2026-07-03 00:00:00+00:00,99,3\n"
    b = degrees.bulletin(text).set_index("kind"); assert b.nbm.to_dict() == {"low": 60, "high": 81} and (b.day == pd.Timestamp("2026-07-02")).all() and b.doubt["high"] == 3


def test_prices_of_weather_questions_are_the_last_before_the_decision():
    c = [{"end_period_ts": 100, "yes_bid": {"close_dollars": "0.30"}, "yes_ask": {"close_dollars": "0.33"}}, {"end_period_ts": 201, "yes_bid": {"close_dollars": "0.90"}, "yes_ask": {"close_dollars": "0.95"}}]
    assert degrees.quote(c, 200) == (.30, .33) and degrees.quote(c, 99) is None and degrees.quote([{"end_period_ts": 5, "yes_bid": {"close": 1}, "yes_ask": {"close": 4}}], 9) == (.01, .04)
    g = [("a", -np.inf, 59, (.1, .2), False, ""), ("b", 60, 61, (.5, .6), True, ""), ("c", 62, np.inf, (.3, .4), False, "")]
    assert degrees.whole(g) == "ok" and degrees.whole(g[:2]) == "unclear" and degrees.whole([g[0], ("b", 61, 61, (.5, .6), True, ""), g[2]]) == "gaps" and degrees.whole([*g[:2], ("c", 62, np.inf, None, False, "")]) == "no price"
    assert np.allclose(degrees.mixed([.2, .8], [.5, .5], .1), [.2, .8]) and degrees_price.ready(pd.Timestamp("2027-04-02"), {"holds": True}) and degrees_price.ready(pd.Timestamp("2027-04-03"), {"holds": False}) and degrees_price.ready(pd.Timestamp("2027-04-03"), {"holds": True}) is None


def test_a_forecast_has_to_beat_a_bolder_price_too():
    g, rows = np.random.default_rng(3), []
    for d in pd.date_range("2026-10-06", periods=60):
        for _ in range(20):
            p = g.dirichlet([2, 4, 2]); q = g.dirichlet([2, 4, 2]); t = degrees.mixed(p, q, .5); k = g.choice(3, p=t)
            rows.append({"day": d, "kind": "high", "price": p, "mix": q, "rule": p, "yes": [i == k for i in range(3)], "bid": list(p - .01), "ask": list(p + .01), "closed": str(d + pd.Timedelta(days=2)) + "+00:00"})
    d = pd.DataFrame(rows); a, b = degrees.adds(d), degrees.adds(d, "rule")
    assert a["luck"] < .001 and b["luck"] >= .4 and a["n"] == 1200 and a["days"] == 60
    x = degrees.bought(d); assert 0 < len(x) <= 1200 and (x.edge >= .03).all() and (x.paid.between(.05, .95)).all()
def test_totals_know_only_the_days_before(monkeypatch, capsys):
    from lab import totals as T
    g = np.random.default_rng(3); r = pd.Series(np.where(g.random(9862) < .3, g.exponential(.3, 9862), 0), pd.date_range("2001-01-01", periods=9862)); month = pd.Timestamp("2027-10-01") - pd.DateOffset(years=1)
    for day in T.LOOKS:
        t, later_on = T.possible(r, month, day), r.copy(); later_on[later_on.index >= month + (day - 1) * T.DAY] = 9
        assert len(t) == 75 and np.allclose(t, T.possible(later_on, month, day)) and t.min() >= r[month:month + (day - 2) * T.DAY].sum() - 1e-9
    assert len(T.possible(r, month, 5, 15)) == 45
    parts = [T.chance(t, -np.inf, 2), T.chance(t, 2, 4), T.chance(t, 4, np.inf)]; assert abs(sum(parts) - 1) < 1e-9 and min(parts) >= 0
    assert T.kind_of("KXRAINNYCM") == ("rain", "NYC") and T.kind_of("KXDETSNOWM") == ("snow", "DET") and T.kind_of("KXHDDORD") == ("degrees", "ORD") and T.kind_of("KXCDDORD") == ("cooling", "ORD") and T.kind_of("KXRAINNYCW")[0] is None
    assert T.month_of("KXHDDORD-01JAN27-31JAN27-L1025") == T.month_of("KXDETSNOWM-27JAN-2") == pd.Timestamp("2027-01-01") and pd.isna(T.month_of("KXHDDORD-01JAN27-15JAN27-L1025"))
    assert T.lines({"strike_type": "less", "cap_strike": 5}) == (-np.inf, 4.999) and T.lines({"strike_type": "between", "floor_strike": 1, "cap_strike": 2}) == (.999, 2) and not T.yes(5, -np.inf, 4.999) and T.yes(1, .999, 2) and T.lines({"strike_type": "greater"}) is None
    # airport weeks: nothing after Wednesday may move the chance
    days = pd.date_range("2021-01-01", "2027-02-07"); s = pd.Series(2.5e6 + 2e5 * g.random(len(days)), days); m = [{"ticker": "KXTSAW-27FEB07-A2.6", "event_ticker": "E", "strike_type": "greater", "floor_strike": 2.6e6, "result": "yes"}]
    x = s.copy(); x["2027-02-04":] = 9e6; assert T.weekly(m, s)[0].chance[0] == T.weekly(m, x)[0].chance[0]
    # of three looks the first filled bet counts, and before it is ready nobody hears how it went
    at = pd.to_datetime(["2027-01-05 17:00", "2027-01-10 17:00"], utc=True)
    monkeypatch.setattr(T.B, "choose", lambda c, t: t); monkeypatch.setattr(T.B, "fill", lambda c, t, w: t.assign(closed=pd.Timestamp("2027-02-01", tz="UTC"), won=1.0))
    d = T.first_bets(None, pd.DataFrame({"ticker": ["a", "b"], "event": "E", "at": at[::-1]})); assert list(d.ticker) == ["b"] and not T.ready(d)
    nights = pd.DataFrame({"closed": pd.date_range("2027-01-01", periods=600, tz="UTC")}); assert T.ready(nights) and not T.ready(nights.iloc[:599]) and not T.ready(nights.assign(closed=at[0]))
    monkeypatch.setattr(T.heat, "get", lambda u: '{"series": []}'); monkeypatch.setattr(T, "bets_of", lambda *a: d); monkeypatch.setattr(T, "publish", lambda *a: 1 / 0); monkeypatch.setattr(T, "WEEKS", pd.Timestamp("2099-01-01"))
    T.main(); out = capsys.readouterr().out; assert "WAITING 1 of 600" in out and "won" not in out
def closed_funds(jump, seed=3, wild=1.0):
    """Made-up closed-end funds: they follow the bonds 1.5 times as much, their discount comes and goes for all of them together. jump: what a January adds."""
    from lab import januaryfunds as J
    days, g = pd.bdate_range("2000-01-03", "2026-12-30"), np.random.default_rng(seed)
    year = wild * np.repeat(np.exp(g.normal(-.1, .45, 27)), 12)[(days.year - 2000) * 12 + days.month - 1]          # some years are wilder
    bonds, crowd = g.normal(1.5e-4, .0025, len(days)), year * g.standard_t(4, len(days)) / 1.41 * .0052
    push = np.where(days.month == 1, jump / 21, 0)
    one = 1.5 * bonds + crowd + push
    close = pd.DataFrame(12 * np.cumprod(1 + one[:, None] + g.normal(0, .006, (len(days), len(J.FUNDS))), 0), days, J.FUNDS)
    line = lambda r: pd.Series(100 * np.cumprod(1 + r), days)
    return close, line(bonds), line(g.normal(4e-4, .011, len(days))), {str(d.date()): 2.0 for d in pd.date_range("1999-12-31", "2026-11-30", freq="ME")}


def test_closed_end_funds_are_chosen_from_what_was_known_and_held_in_january_only():
    from lab import januaryfunds as J
    close, bond, spy, cash = closed_funds(.02)
    close.loc["2010-06-01":, "mvf"] = np.nan                                                    # merged away
    close.loc["2005-01-03":, "nny"] = 50 * np.cumprod(1 + np.random.default_rng(1).normal(0, .03, len(close.loc["2005-01-03":])))      # its name now belongs to somebody else
    t = close.index.searchsorted(pd.Timestamp("2012-12-31"))
    names = J.counted(close, t)
    late = close.copy(); late.iloc[t + 1:] *= np.random.default_rng(2).uniform(.5, 2, late.iloc[t + 1:].shape)
    assert J.counted(late, t) == names and "mvf" not in names and "nny" not in names and len(names) == 38
    idle = bills.daily(cash, close.index)
    a, pa = J.table(close[:"2015-06-30"], bond[:"2015-06-30"], idle[:len(close[:"2015-06-30"])])
    b, _ = J.table(late, bond, idle)
    m = b.y <= 2012
    pd.testing.assert_frame_equal(a[(a.y <= 2012)].reset_index(drop=True), b[m].reset_index(drop=True))
    assert not ((a.y == 2015) & (a.m == 6)).any()                                              # nobody knows yet that June is over
    first, last, p = pa[2013]
    assert (close.index[first], close.index[last]) == (pd.Timestamp("2012-12-31"), pd.Timestamp("2013-01-31")) and np.isclose(p[-1], (close[names].iloc[last] / close[names].iloc[first]).mean())


def test_the_january_test_finds_what_is_there_and_the_hidden_years_do_not_leak():
    from lab import januaryfunds as J
    close, bond, spy, cash = closed_funds(0)
    none = J.experiment(close, bond, spy, cash, .0024, {}, bond)
    close, bond, spy, cash = closed_funds(.03)
    r = J.experiment(close, bond, spy, cash, .0024, {}, bond)
    got = lambda x: {c["check"]: c for c in x["checks"]}
    assert not got(none)["luck"]["ok"] and got(r)["luck"]["ok"] and got(r)["costs"]["ok"] and r["cases"] == 22 and abs(r["tie"] - 1.5) < .3
    assert abs(r["levels"]["january"]["ahead"] - .03) < .015 and r["levels"]["ordinary"]["ahead"] == 0 and r["sealed"] == {}
    g, flip = np.random.default_rng(9), [close.copy(), bond.copy(), spy.copy()]
    for x in flip:
        k = x.loc["2023-01-02":]
        x.loc["2023-01-02":] = k * g.uniform(.5, 2, k.shape)
    q = J.experiment(*flip, cash, .0024, {}, flip[1])
    assert q["checks"] == r["checks"] and q["levels"] == r["levels"] and q["line"] == r["line"]
    opened = J.experiment(close, bond, spy, cash, .0024, None)["sealed"]
    assert (opened is None) == (not all(c["ok"] for c in r["checks"])) and (opened is None or opened["cases"] == 4)


def test_trouble_at_the_weather_archive_is_not_a_missing_model(tmp_path, monkeypatch):
    """A refusal used to be taken for "this model has no such run", so whole days would have been left out of the test without a word."""
    import io as _io
    import urllib.error
    from lab import degrees
    asked, broken = [], {"on": pd.Timestamp("2026-04-08")}

    def answer(request, timeout):
        q = dict(x.split("=") for x in request.full_url.split("?")[1].split("&"))
        asked.append((q["run"][:10], q["models"]))
        if q["run"].startswith("2026-04-04") and "icon_global" in q["models"]:
            raise urllib.error.HTTPError("", 400, "", {}, _io.BytesIO())
        if pd.Timestamp(q["run"][:10]) + degrees.DAY >= broken["on"]:
            raise urllib.error.HTTPError("", 429, "", {}, _io.BytesIO())
        many, times = q["models"].split(","), [f"{t:%Y-%m-%dT%H:%M}" for t in pd.date_range(q["run"][:10] + " 12:00", periods=72, freq="h")]
        return _io.BytesIO(json.dumps([{"hourly": {"time": times} | {"temperature_2m" + (f"_{m}" if len(many) > 1 else ""): [50.0] * 72 for m in many}} for _ in degrees.PLACE]).encode())
    monkeypatch.setattr(degrees.urllib.request, "urlopen", answer); monkeypatch.setattr(degrees.time, "sleep", lambda s: None); monkeypatch.setattr(degrees, "CACHE", tmp_path)
    monkeypatch.setattr(degrees, "patient", lambda ask, models, real=degrees.patient: real(ask, models, lambda s: None))
    with pytest.raises(SystemExit):
        degrees.said_so_far(pd.Timestamp("2026-04-12"))
    broken["on"] = pd.Timestamp("2027-01-01"); before = len(asked)
    d = degrees.said_so_far(pd.Timestamp("2026-04-12"))
    assert {a for a, _ in asked[before:]} == {f"2026-04-{x:02d}" for x in range(7, 12)}            # goes on where it stopped
    n = d.groupby(["day", "model"]).size().unstack()
    assert len(n) == 10 and n.isna().sum().to_dict() == {"aifs": 0, "gfs": 0, "icon": 1, "ifs": 0} and (n.stack().dropna() == 2 * len(degrees.PLACE)).all()


def test_weather_prices_that_are_just_being_moved_are_still_found(monkeypatch):
    import urllib.error
    from lab import degrees
    asked = []

    def get(url):
        asked.append("old" if "/historical/" in url else "new")
        if asked[-1] == "old":
            raise urllib.error.HTTPError(url, 404, "", {}, None)
        return json.dumps({"markets": [{"market_ticker": "A", "candlesticks": [1]}]})
    monkeypatch.setattr(degrees.heat, "get", get)
    q = [{"ticker": "A", "close_time": "2027-01-10T05:00:00Z"}]
    assert degrees.candles(q, 0, pd.Timestamp("2027-02-01", tz="UTC")) == {"A": [1]} and asked == ["old", "new"]
    assert degrees.candles(q, 0, pd.Timestamp("2027-01-01", tz="UTC")) == {"A": [1]} and asked[2:] == ["new"]
def stale_funds(carry, seed=11):
    """Made-up bond funds. carry: how much of the last ten days' moves goes on arriving."""
    from lab import stale as S
    days, g = pd.bdate_range("2000-09-01", "2026-12-30"), np.random.default_rng(seed)
    n, back = len(days), carry * np.array([.18, .12, .04, 0, .02, .02, .02, .02, .02, .02])
    news = .55 ** .5 * g.standard_t(5, n) + .45 ** .5 * g.standard_t(5, (5, n))
    r = news.copy()
    for t in range(10, n):
        r[:, t] += r[:, t - 10:t][:, ::-1] @ back
    r = r / r.std(1, keepdims=True) * .0028
    funds = {k: (pd.Series(x, days), pd.Series(x + 1.8e-4, days)) for k, x in zip(S.FUNDS, r)}
    return funds, pd.Series(100 * np.cumprod(1 + g.normal(4e-4, .011, n)), days), {str(d.date()): 2.0 for d in pd.date_range("2000-08-31", "2026-11-30", freq="ME")}


def test_payouts_are_no_move_of_the_value_but_belong_to_the_owner():
    from lab import stale as S
    days = pd.bdate_range("2020-01-01", periods=60)
    raw = pd.DataFrame({"close": 10.0, "divCash": 0.0, "splitFactor": 1.0}, days)
    raw.iloc[[20, 40], 1] = .04                                                                  # the month's interest: the value stays
    raw.iloc[50, 1] = .5
    raw.iloc[50:, 0] = 9.5                                                                       # a large payout: the value falls by as much
    raw.iloc[55:, 0] = 4.75
    raw.iloc[55, 2] = 2.0                                                                        # two shares for one
    move, gain = S.split(raw)
    assert np.allclose(move, 0) and np.isclose(gain.sum(), .008) and np.allclose(gain.iloc[21:41], .0002) and (gain.iloc[41:] == 0).all()


def test_stale_funds_are_sold_a_day_later_kept_long_enough_and_know_no_future():
    from lab import stale as S
    funds, *_ = stale_funds(1)
    m = funds["sphix"][0]
    pos = S.stay(m, m.index)
    k = 3000
    late = m.copy(); late.iloc[k + 1:] = np.random.default_rng(1).normal(0, .01, len(m) - k - 1)
    assert (S.stay(late, m.index).iloc[:k + 3] == pos.iloc[:k + 3]).all() and not (S.stay(late, m.index) == pos).all()
    out, back = np.flatnonzero(np.diff(pos) < 0), np.flatnonzero(np.diff(pos) > 0)               # done at the value of that row
    assert len(out) > 40
    for b in back:
        a = out[out > b]
        if len(a):
            assert (m.index[a[0]] - m.index[b]).days >= (91 if m.index[b] < S.FREE else 31)
    calm = pd.Series(.0001 * np.where(np.arange(400) % 2, 1, -1), pd.bdate_range("2019-01-01", periods=400))
    calm.iloc[300] = -.02
    p = S.stay(calm, calm.index)
    assert p.iloc[:302].all() and p.iloc[302] == 0                                               # the fall on row 300 is known that evening, sold at the value of row 301


def test_the_stale_test_finds_what_is_there_and_the_hidden_years_do_not_leak():
    from lab import stale as S
    got = lambda x: {c["check"]: c for c in x["checks"]}
    funds, spy, cash = stale_funds(1.2)
    r = S.experiment(funds, {}, spy, cash, .0024, {})
    none = S.experiment(*[(f, {}, s, c) for f, s, c in [stale_funds(0)]][0], .0024, {})
    assert got(r)["luck"]["ok"] and r["levels"]["main"]["ahead"] > .005 and set(r["levels"]) == {"main", "later", *S.FUNDS}
    assert not got(none)["luck"]["ok"]
    g = np.random.default_rng(2)
    mess = lambda x: x.where(x.index < "2023-01-01", g.normal(0, .01, len(x)))
    q = S.experiment({k: (mess(a), mess(b)) for k, (a, b) in funds.items()}, {}, spy.where(spy.index < "2023-01-01", spy * g.uniform(.5, 2, len(spy))), cash, .0024, {})
    assert q["checks"] == r["checks"] and q["levels"] == r["levels"]
    live = S.experiment(funds, dict(zip(S.LIVE, list(funds.values()))), spy, cash, .0024, {})
    assert len(live["levels"]) == len(S.NAMES) and list(live["levels"]) == list(S.NAMES)
def test_power_of_events():
    from lab import power
    for held, n, gain, seen in ((5, 200, .005, .23), (5, 500, .005, .85), (20, 200, .01, .57), (20, 500, .005, .23), (63, 200, .02, .75), (63, 500, .01, .38)):     # made-up markets, 40 each
        assert abs(power.events(n, held, gain, .0025) - seen) < .2
    assert abs(power.events(80, 20, power.needed(80, 20, .0025), .0025) - 1 / 3) < 1e-6
    assert power.events(80, 20, .01, .0025) < power.events(80, 20, .01, .01) < power.events(400, 20, .01, .01)
def test_numbers_of_the_week_know_only_what_was_out(monkeypatch, capsys):
    from lab import weeks as W
    g, D = np.random.default_rng(5), W.DAY
    # power: hours after the look and prices sold after tomorrow don't count, and a week later starts at 17:00 in New York
    t = pd.date_range("2026-01-01", "2027-03-01", freq="h", tz="UTC"); real = pd.DataFrame({h: 30 + 5 * g.standard_normal(len(t)) for h in W.HUB.values()}, t); ahead = real + 2
    friday = pd.Timestamp("2027-01-15"); assert len(W.week_hours(friday)) == 168 and len(W.week_hours(pd.Timestamp("2026-11-06"))) == 169 and W.week_hours(friday)[0] == pd.Timestamp("2027-01-08 22:00", tz="UTC")
    for back in (3, 2, 1):
        look = friday - back * D
        for hub, late in (("HB_WEST", 0), ("INDIANA.HUB", 1)):
            r, a = real.copy(), ahead.copy(); r[r.index >= pd.Timestamp(look - late * D, tz="UTC") + pd.Timedelta(hours=6)] = 9e3; a[a.index >= pd.Timestamp(look + 2 * D, tz="UTC") + pd.Timedelta(hours=6)] = 9e3
            p = W.power(real, ahead, hub, friday, look); assert len(p) >= W.LEAST and np.allclose(p, W.power(r, a, hub, friday, look))
    # cash: only statements that were out at that hour
    days = W.open_days(pd.Timestamp("2022-01-03"), pd.Timestamp("2027-01-29")); s = pd.Series(900 + g.normal(0, 20, len(days)).cumsum() * .1, days)
    for at, last in ((pd.Timestamp("2027-01-14 17:00"), "2027-01-12"), (pd.Timestamp("2027-01-15 17:00"), "2027-01-13")):
        x = s.copy(); x[x.index > last] = 5e3; a = W.cash(s, friday, at); assert len(a) == 104 and np.allclose(a, W.cash(x, friday, at))
        x = s.copy(); x[last] += 50; assert not np.allclose(a, W.cash(x, friday, at))
    # wind: the strongest so far is the least it can be, the day of the look isn't known, and forecasts are those of the evening before
    d = pd.date_range("2025-06-01", "2027-01-31"); w = pd.Series(np.round(15 + 8 * g.random(len(d))), d); f = pd.DataFrame({k: w * .8 + g.random(len(d)) for k in (1, 2, 3)}); sunday = pd.Timestamp("2027-01-17"); look = sunday - 3 * D
    w2, f2 = w.copy(), f.copy(); w2[w2.index >= look] = 99; f2[f2.index > sunday] = 99; f2.loc[look + D, [2, 3]] = 99
    a = W.wind(w, f, sunday, look); assert len(a) == 52 and np.allclose(a, W.wind(w2, f2, sunday, look)) and a.min() >= w[sunday - 6 * D:look - D].max()
    # reading the questions
    q = lambda s, code, how, x, rules="": {"ticker": f"{s}-{code}", "event_ticker": f"{s}-{code[:7]}", "strike_type": how, "floor_strike": x, "rules_primary": rules, "result": "yes", "close_time": "2027-01-15T21:59:00Z"}
    m = q("KXERCOTWESTW", "08JAN27-T30", "greater", 30, "for the week ending January 15, 2027, then"); assert W.target_of(m) == friday and W.line_of(m) == 30 and [x.hour for x in W.looks("power", friday)] == [20] * 3 and W.looks("power", friday)[0].day == 12
    m = q("KXTGAW", "27JAN04-T900", "greater", 900, "closing balance as of January 1, 2027 is above"); assert W.target_of(m) == pd.Timestamp("2027-01-01") and str(W.looks("cash", W.target_of(m))[0]) == "2026-12-31 17:00:00+00:00"
    assert W.line_of(q("KXWINDSPEEDBOS", "17JAN27-T39", "greater_or_equal", 39)) == 38.5 and W.line_of(q("KXSUEZWEEKLY", "27JAN17-280", "greater", 280)) == 280.5 and W.kind_of("KXHORMUZWEEKLY") is None and W.kind_of("KXPJMWESTW") is None
    assert not W.due(q("KXSUEZWEEKLY", "26DEC20-280", "greater", 280) | {"close_time": "2026-12-22T15:00:00Z"}) and W.due(q("KXSUEZWEEKLY", "27JAN17-280", "greater", 280))
    c = [W.chance(p, x) for x in (0, p.mean(), 1e4)]; assert c[0] > .999 and .3 < c[1] < .7 and c[2] < .001
    # pages
    page = "<tr>" + "".join(f"<th>{h}</th>" for h in ("Oper Day", "Hour", "HB_BUSAVG", "HB_HOUSTON", "HB_NORTH", "HB_WEST")) + "</tr>"; row = "<tr>" + "<td> 7 </td>" * 6 + "</tr>"
    day = pd.Timestamp("2027-01-05"); assert len(W.ercot_page(page + row * 96, day)) == len(W.ercot_page(page + row * 24, day)) == 24 and W.ercot_page(page + row * 40, day).empty and W.ercot_page(page, day).empty
    assert len(W.miso_file("x\nINDIANA.HUB,Hub,LMP," + ",".join(["5.5"] * 24), day)) == 24 and W.miso_file("x", day).empty
    # one round a week, the first filled bet of a question counts, and until April nobody hears how it went
    monkeypatch.setattr(W.B, "choose", lambda c, t: t); monkeypatch.setattr(W.B, "fill", lambda c, t, w: t.assign(bought=t["at"], closed=t["at"] + 3 * D, won=1.0))
    at = pd.to_datetime(["2027-01-12 20:00", "2027-01-13 20:00", "2027-01-19 20:00"], utc=True); d = W.first_bets(None, pd.DataFrame({"ticker": ["KXTGAW-a", "KXTGAW-b", "KXTGAW-c"], "event": ["E", "E", "F"], "at": at}))
    assert list(d.ticker) == ["KXTGAW-a", "KXTGAW-c"] and d["round"].diff().iloc[1] == 1
    monkeypatch.setattr(W, "fetch", lambda *a: d); monkeypatch.setattr(W.F, "run", lambda *a, **k: 1 / 0)
    W.main(pd.Timestamp("2027-02-01", tz="UTC")); out = capsys.readouterr().out; assert "WAITING" in out and "2 bets" in out and "won" not in out
    with pytest.raises(ZeroDivisionError):
        W.main(pd.Timestamp("2027-04-10", tz="UTC"))


def test_a_test_written_for_later_months_waits_for_its_day(tmp_path, monkeypatch):
    from lab import line
    (tmp_path / "lab").mkdir()
    (tmp_path / "lab/queue-stocks.txt").write_text("")
    (tmp_path / "lab/queue.txt").write_text("now\nsoon\n")
    monkeypatch.setattr(line, "LATER", {"soon": "2999-01-01"})
    assert [x["id"] for x in line.waiting(tmp_path)[0]] == ["now"]
    monkeypatch.setattr(line, "LATER", {"soon": "2020-01-01"})
    assert [x["id"] for x in line.waiting(tmp_path)[0]] == ["now", "soon"]


def test_new_januaries_are_counted_only_when_they_are_over(monkeypatch):
    from lab import januaryfunds_live as V
    close, bond, spy, cash = closed_funds(.03)
    monkeypatch.setattr(V, "BEGIN", 2017)
    monkeypatch.setattr(V.J, "SEALED", 2017)
    cut = lambda d: (close[:d], bond[:d], cash)
    assert V.count(*cut("2017-01-31"))["januaries"] == [] and "ok" not in V.count(*cut("2017-01-31"))
    one = V.count(*cut("2017-02-03"))["januaries"]
    assert [x["year"] for x in one] == [2017] and one[0]["as good"] < .2
    five = V.count(*cut("2021-12-31"))
    assert five["januaries"][0] == one[0] | {"as good": five["januaries"][0]["as good"]} and five["ok"] and five["luck"] <= .10


def test_the_end_of_the_month_before_2003():
    from lab import monthend_old as O
    days = pd.bdate_range("1986-01-02", "2004-12-31")
    g = np.random.default_rng(3)
    r = pd.DataFrame(g.normal(0, .008, (len(days), 2)), days, ["spy", "tlt"])
    close = 100 * (1 + r).cumprod()
    none = O.experiment(close)
    push = O.M.holding(close)["all"]
    good = O.experiment(100 * (1 + r + .004 * push).cumprod())
    luck = lambda x: x["checks"][1]
    assert luck(none)["got"] > .05 and luck(good)["ok"] and good["levels"]["all"]["n"] == good["levels"]["early"]["n"] + good["levels"]["late"]["n"] > 60
    later = close.copy(); later.loc["2003-01-01":] *= g.uniform(.5, 2, later.loc["2003-01-01":].shape)
    assert O.experiment(later) == none
    x = O.recount(100 * (1 + pd.DataFrame(g.normal(.0003, .008, (6000, 2)), pd.bdate_range("2004-01-01", periods=6000), ["spy", "tlt"])).cumprod(), {"2020-01-31": 4.0})
    assert x["with"] > x["without"]


def test_the_map_counts_ideas_about_days_too(tmp_path):
    import json
    from lab import signal_map as G
    (tmp_path / "site").mkdir()
    row = lambda i, z, p, hid=None: {"id": i, "name": i, "checks": [{"check": "luck", "got": p, **({"z": z} if z else {})}], "sealed": hid and {"checks": [{"check": "luck", "got": hid}]}}
    (tmp_path / "site/lab.json").write_text(json.dumps([row(f"a{k}", .5 + k / 9, .3) for k in range(15)] + [row(f"d{k}", None, .001, .5) for k in range(15)] + [row("d_again", None, .001)]))
    k = {x["name"]: x for x in G.look(tmp_path)}
    assert k["Picking companies, by hand"]["n"] == 15 and k["Days to hold a fund, by hand"]["n"] == 15 and k["Days to hold a fund, by hand"]["up"] == 15
    assert k["Days to hold a fund, by hand"]["again"]["then"] == 0 and abs(G.score(.0228) - 2) < .01


def test_a_month_of_interest_paid_on_its_last_day_is_no_gain_at_the_end_of_the_month():
    from lab import monthend_old as O
    days = pd.bdate_range("1986-01-02", "2004-12-31")
    g = np.random.default_rng(8)
    value = 10 * np.cumprod(1 + g.normal(0, .006, len(days)))
    last = O.left(days) == 0
    raw = pd.DataFrame({"close": value, "divCash": np.where(last, .007 * value, 0), "splitFactor": 1.0}, days)
    stocks = 100 * np.cumprod(1 + g.normal(.0004, .009, len(days)))
    adjusted = pd.Series(value, days).pct_change().fillna(0) + .007 * last
    p = {k: O.experiment(pd.DataFrame({"spy": stocks, "tlt": (1 + x).cumprod()}, days))["checks"][1]["got"] for k, x in (("wrong", adjusted), ("right", O.stale.split(raw)[1]))}
    assert p["wrong"] < .05 < p["right"]


def test_new_month_ends_are_counted_only_when_over(monkeypatch):
    from lab import monthend_live as V, monthend as M
    days = pd.bdate_range("2026-01-01", "2034-06-30")
    g = np.random.default_rng(1)
    r = pd.DataFrame(g.normal(0, .01, (len(days), 2)), days, ["spy", "tlt"])
    close = 100 * (1 + r).cumprod()
    assert V.trades(close[:"2027-01-29"]) == [] and all(x["month"] >= "2027-01" for x in V.trades(close))
    part, full = V.trades(close[:"2028-05-15"]), V.trades(close)
    assert full[:len(part)] == part and part[-1]["month"] <= "2028-04"
    good = V.told([{"ahead": x} for x in g.normal(1.2, 1.5, 60)])
    bad = V.told([{"ahead": x} for x in g.normal(0, 2, 60)])
    assert good["says"] == "still there" and good["luck"] < .001 and "says" not in V.told(bad["trades"][:20] if "trades" in bad else [])
    assert np.mean([V.told([{"ahead": x} for x in g.normal(0, 2.3, 60)])["money"] >= 50 for _ in range(300)]) <= .02


def test_shaking_the_end_of_the_month_uses_the_same_days_as_the_rule():
    from lab import monthend as M, monthend_shake as S
    days = pd.bdate_range("2004-01-01", "2012-12-31")
    g = np.random.default_rng(2)
    close = 100 * (1 + pd.DataFrame(g.normal(0, .01, (len(days), 2)), days, ["spy", "tlt"])).cumprod()
    h = M.holding(close)["all"]
    x = close.pct_change().fillna(0); x = x - x.mean()
    assert abs(S.gains(close).sum() - (h * x).to_numpy().sum()) < .03 * abs(S.gains(close)).sum() and abs(len(S.gains(close)) - (h.sum(1) > 0).sum() / 4) <= 2


def test_the_payback_after_the_end_of_the_month():
    from lab import payback as P
    days = pd.bdate_range("1986-01-02", "2026-12-30")
    g = np.random.default_rng(5)
    r = pd.DataFrame(g.normal(0, .008, (len(days), 2)), days, ["spy", "tlt"])
    close = 100 * (1 + r).cumprod()
    cash = {"2000-01-31": 3.0}
    parts = lambda c: (c[:"2023-02-28"], c["2022-01-01":])
    none = P.experiment(*parts(close), cash)
    good = P.experiment(*parts(100 * (1 + r + .0015 * P.days_held(close)).cumprod()), cash)
    assert not none["checks"][1]["ok"] and none["sealed"] is None and all(c["ok"] for c in good["checks"]) and good["sealed"]["levels"]["all"]["n"] < 60
    # what is held is what is measured, and nothing from 2023 on changes the first step
    h, c = P.days_held(close), close[:"2023-02-28"]
    assert set(np.unique(h.sum(1))) <= {0, 1} and abs((h.sum(1) > 0).mean() * 21 / 8 - (P.table(close, days[0], days[-1])[0][:, 0] != 0).mean()) < .05
    late = close.copy(); late.loc["2023-01-02":] *= g.uniform(.5, 2, late.loc["2023-01-02":].shape)
    assert P.experiment(late[:"2023-02-28"], late["2022-01-01":], cash, {})["checks"] == P.experiment(*parts(close), cash, {})["checks"]


def test_swapping_into_bonds_at_the_end_of_a_month():
    from lab import swap as S
    days = pd.bdate_range("1986-01-02", "2026-12-30")
    g = np.random.default_rng(6)
    r = pd.DataFrame(np.c_[g.normal(.0004, .009, len(days)), g.normal(.0002, .007, len(days))], days, ["spy", "tlt"])
    close = 100 * (1 + r).cumprod()
    parts = lambda c: (c[:"2023-02-28"], c["2022-01-01":], .003)
    own, spy = S.money(close, days[0], days[-1], 0)
    push = pd.Series(np.isclose(own, spy, atol=1e-15), days[:-1]).reindex(days, fill_value=True)
    none = S.experiment(*parts(close))
    good_r = r.copy(); good_r["tlt"] += .003 * ~push
    good = S.experiment(*parts(100 * (1 + good_r).cumprod()))
    assert not none["checks"][1]["ok"] and none["sealed"] is None and all(c["ok"] for c in good["checks"]) and good["sealed"]["ok"]
    assert good["levels"]["all"]["n"] == good["levels"]["early"]["n"] + good["levels"]["late"]["n"] + 1 or good["levels"]["all"]["n"] == good["levels"]["early"]["n"] + good["levels"]["late"]["n"]
    # out of stocks on exactly the last four days of a month, and never because of days still to come
    out = days[~push.to_numpy()]
    left = pd.Series(range(len(days)), days).groupby(days.to_period("M")).transform(lambda x: x.max() - x)
    assert left[out].max() == 3 and (left[out].value_counts() == left[out].value_counts().iloc[0]).all()
    late = close.copy(); late.loc["2023-01-02":] *= g.uniform(.5, 2, late.loc["2023-01-02":].shape)
    assert S.experiment(*parts(late), {})["checks"] == S.experiment(*parts(close), {})["checks"]
    assert np.allclose(S.money(close[:"2010-06-23"], days[0], pd.Timestamp("2010-05-31"))[0], S.money(close, days[0], pd.Timestamp("2010-05-31"))[0])


def test_overlapping_other_times_no_longer_make_the_end_of_the_month_look_lucky():
    g, old, new = np.random.default_rng(4), [], []
    for _ in range(600):
        x = np.c_[np.zeros(190), g.standard_t(4, (190, 25)).cumsum(1)]                              # nothing there. Windows of four days, as in fair_luck
        made = np.stack([x[:, 5 + s] - x[:, 1 + s] for s in (0, *range(5, 17))], 1)
        old.append(monthend.drawn(made, 1000)); new.append(monthend.straight(made))
    assert np.mean(np.array(old) <= .01) > .02 and np.mean(np.array(new) <= .01) < .02 and .035 < np.mean(np.array(new) <= .05) < .065
    made[:, 0] += .8
    assert monthend.straight(made) < .01


def test_the_attack_on_the_month_end_buys_what_the_follower_buys_and_knows_no_future():
    from lab import monthend_doubt as D, monthend_live as V
    days = pd.bdate_range("2025-01-01", "2034-12-29")
    g = np.random.default_rng(1)
    r = pd.DataFrame(g.standard_t(4, (len(days), 2)) * .007 + .0002, days, ["spy", "tlt"])
    w = D.windows(r)
    mine, live = w[0]["2027":].dropna(), {x["month"]: x["ahead"] + .1 for x in V.trades((1 + r).cumprod())}
    assert len(mine) > 50 and all(abs(100 * v - live[f"{d:%Y-%m}"]) < .006 for d, v in mine.items())
    late = r.copy(); late.loc["2031-01-01":] += .01
    assert D.windows(late)[:"2030-11"].drop(columns=["last4", "usual"]).equals(w[:"2030-11"].drop(columns=["last4", "usual"]))
    # a bond at par: a year at the same yield earns that yield, and a rise of 1 point costs what a 20-year bond loses
    assert abs(D.par(5.0, 5.0, 365.25, 20) - (1.025 ** 2 - 1)) < 1e-9 and -.13 < D.par(5.0, 6.0, 1, 20) < -.11
    y = pd.Series([5.0, np.nan, 5.0], days[:3])
    b = D.bond({20: y}, days[:3])
    assert b.iloc[1] == 0 and b.iloc[2] > 0


def far_funds(push=0.0, seed=4):
    """Made-up gains for every fund of abroad.py. push: what the loser of each holders' pair gains a day on the last four days of a month, given to the fund that isn't shared."""
    from lab import abroad as A
    days = pd.bdate_range("1986-01-02", "2026-12-30")
    g = np.random.default_rng(seed)
    world = g.normal(.0002, .006, len(days))
    gain = pd.DataFrame({f: world + g.normal(0, .006, len(days)) for f in A.FUNDS}, days)
    gain.loc[:"1994-05-03", "veiex"] = np.nan
    if push:
        month = days.to_period("M")
        last = [i for i in range(len(days) - 1) if month[i] != month[i + 1]]
        for own, other in {"veurx": "vfinx", "vpacx": "vfinx", "veiex": "vfinx", "fresx": "vfinx", "naesx": "vfinx", "vwehx": "vfitx", "vipsx": "vfitx"}.items():
            v = (1 + gain[[own, other]].fillna(0)).cumprod().to_numpy()
            for a, b in zip(last, last[1:]):
                x = v[b - 5] / v[a]
                gain.iloc[b - 3:b + 1, gain.columns.get_loc(own)] -= np.sign(x[0] - x[1]) * push
    return gain


def test_the_end_of_the_month_in_other_places(capsys):
    from lab import abroad as A
    none, good = A.experiment(far_funds()), A.experiment(far_funds(.0016))
    assert not none["checks"][1]["ok"] and none["sealed"] is None
    assert all(c["ok"] for c in good["checks"]) and good["sealed"]["ok"] and good["sealed"]["months"] < 60 and abs(good["kinds"]["sectors"]) < 3 < good["kinds"]["abroad"]
    import json
    assert "NaN" not in json.dumps([none, good]) and len(good["levels"]) == 8 and {c["check"] for c in good["checks"]} <= {"costs", "luck", "eras"} and good["checks"][1].get("z") is None
    assert A.experiment(far_funds(.0016), {"seen": 1})["sealed"] == {"seen": 1}                  # never opened twice


def test_other_places_know_no_future_and_hold_the_last_four_days():
    from lab import abroad as A
    gain, pair, a, z = far_funds(), ("veurx", "vfinx"), A.START, A.C.SEALED
    late = gain.copy(); late.loc["2023-01-02":] *= -3
    first = lambda x: {k: v for k, v in x.items() if k != "sealed"}
    assert first(A.experiment(late, {})) == first(A.experiment(gain, {}))
    # a day inside the four changes the gain, the one before it neither the gain nor the choice, and the size of the stake is known at the choice
    old, when = A.cases(gain, pair, a, z)
    m = int(np.flatnonzero((when >= "2010-06-01") & (when <= "2010-06-30"))[0])
    e = gain.index.get_loc(when[m])
    def bump(back):
        x = gain.copy(); x.iloc[e - back, x.columns.get_loc("veurx")] += .001
        return A.cases(x, pair, a, z)[0]
    for back, moves in ((4, False), (3, True), (0, True), (-1, False)):
        new = bump(back)
        assert (abs(abs(new["any"][m, 0] - old["any"][m, 0]) * 2 > .02) == moves) and new["stake"][m, 0] == old["stake"][m, 0]
    assert bump(5)["stake"][m, 0] != old["stake"][m, 0]
    # a hole in the prices takes the month out, and only that one
    x = gain.copy(); x.iloc[e - 10, x.columns.get_loc("veurx")] = np.nan
    new = A.cases(x, pair, a, z)[0]["any"][:, 0]
    assert np.isnan(new[m]) and np.isfinite(new[m - 1]) and np.isfinite(new[m + 1]) and np.isnan(A.cases(gain, ("veiex", "vfinx"), a, z)[0]["any"][when < "1994-10-01", 0]).all()


def test_interest_of_old_funds_in_other_places_is_told_from_payouts_that_lower_the_value():
    from lab import abroad as A
    days = pd.bdate_range("1987-01-02", "2003-12-31")
    g = np.random.default_rng(9)
    pays = A.O.left(days) == 0
    move = g.normal(0, .003, len(days))
    def raw(drop, size=.005):
        value = pd.Series(10 * np.cumprod(1 + move - drop * size * pays), days)
        return pd.DataFrame({"close": value, "divCash": size * pays * value.shift().fillna(10), "splitFactor": 1.0}, days)
    assert abs(A.falls(raw(0))) < .2 and abs(A.falls(raw(1)) - 1) < .2
    kept, spread = A.owner(raw(1), False), A.owner(raw(0), True)
    assert abs(kept[pays].mean() - kept[~pays].mean()) < .001 and abs(spread[pays].mean() - spread[~pays].mean()) < .001
    split = raw(0).assign(divCash=0.0); split.loc[days[500]:, "close"] /= 2; split.loc[days[500], "splitFactor"] = 2
    assert A.owner(split, False).abs().max() < .02
    high = raw(0, .012)                                                                            # an ordinary month of a fund that pays 14% a year
    x = A.owner(high, True)[days >= "1988-01-01"]; q = pays[days >= "1988-01-01"]
    assert abs(x[q].mean() - x[~q].mean()) < .001
    hole = {"vfinx": raw(0), "vustx": raw(0).drop(days[300])}
    t = A.table(hole)
    assert t.vustx.isna().sum() == 3 and t.vfinx.isna().sum() == 1                                      # the first day, the hole and the day after it


def test_the_low_after_noon_knows_only_the_morning(monkeypatch):
    from lab import colder as C
    H, D, g = C.HOUR, C.DAY, np.random.default_rng(3)
    # a station in New York: reports every hour, bulletins four times a day
    t = pd.date_range("2025-08-01", "2026-03-10", freq="h") - 9 * pd.Timedelta(minutes=1); temp = 50 + 6 * np.sin((t.hour - 14) / 24 * 2 * np.pi) + np.repeat(g.normal(0, 5, len(t) // 12 + 1), 12)[:len(t)]
    obs = pd.DataFrame({"temp": np.round(temp), "six": np.nan}, t); runs = pd.date_range("2025-08-01 01:00", "2026-03-09 19:00", freq="6h")
    mos = pd.DataFrame([(r, f, float(np.interp((f - t[0]) / H, np.arange(len(t)), temp) + g.normal(0, 2))) for r in runs for f in pd.date_range((r + 5 * H).floor("3h"), periods=9, freq="3h")], columns=["ran", "for", "temp"])
    days = pd.date_range("2025-08-01", "2026-03-10"); cli = pd.Series([obs.temp[(obs.index >= d + 5 * H) & (obs.index < d + 29 * H)].min() for d in days], days)
    a = C.daily(obs, mos, cli, -5); day = pd.Timestamp("2026-02-20"); look = day + 19 * H; crowd = lambda x: pd.concat([x] * 4).sort_index()
    # nothing after the look may move that day's forecast, and nothing reported since the day before may move its errors
    o, m, c = obs.copy(), mos.copy(), cli.copy(); o.loc[o.index >= look, "temp"] = 99; m.loc[m.ran > day + 17.5 * H, "temp"] = 99; c[c.index >= day - D] = 99
    b = C.daily(o, m, c, -5); assert (a.loc[day, ["morning", "says"]] == b.loc[day, ["morning", "says"]]).all() and b.evening[day] == 99
    x, y = C.errors(a, crowd(a), day), C.errors(b, crowd(b), day); assert all(np.array_equal(i, j) for i, j in zip(x, y)) and len(x[1]) >= C.LEAST and C.errors(a, crowd(a), a.index[20]) is None
    o = obs.copy(); o.loc[(o.index >= day + 5 * H) & (o.index < look), "temp"] = 20; assert C.daily(o, mos, cli, -5).morning[day] == 20
    # a six-hour low counts if it lies in the day, and a garbled one never does
    for at, low, seen in ((11, -3, True), (11, -40, False), (6, -3, False)):
        o = obs.copy(); base = a.morning[day]; o.loc[day + at * H - pd.Timedelta(minutes=9), "six"] = base + low; assert (C.daily(o, mos, cli, -5).morning[day] == base + low) == seen
    # the chances of all answers add up to one, a warm evening leaves the morning alone, a cold one doesn't
    off = (np.array([0.0, 0, -1]), g.normal(0, 2, 300)); parts = [(-np.inf, 27), (28, 29), (30, 31), (32, np.inf)]
    assert abs(sum(C.chance(l, h, 31, 30, off) for l, h in parts) - 1) < 1e-9 and all(C.chance(l, h, 31, 30, off) >= 0 for l, h in parts)
    assert C.chance(30, 31, 31, 50, off) > .999 and C.chance(30, 31, 31, 20, off) < .01 and C.matters(31, 50, off) < .001 < .99 < C.matters(31, 20, off)
    # reading the pages
    r = C.reports("station,valid,tmpf,metar\nNYC,2026-01-12 17:51,39.00,KNYC 121751Z AUTO 20007KT 10SM CLR 04/M09 RMK AO2 SLP199 T00391089 10044 21006 58022 $\nNYC,2026-01-12 18:51,M,KNYC 121851Z AUTO 20007KT RMK AO2\n")
    assert len(r) == 1 and r.temp.iloc[0] == 39 and abs(r.six.iloc[0] - 30.92) < 1e-9
    r = C.bulletins("runtime,ftime,tmp\n2026-01-12 13:00:00+00:00,2026-01-12 21:00:00+00:00,41\n"); assert r["ran"].iloc[0] == pd.Timestamp("2026-01-12 13:00") and r.temp.iloc[0] == 41
    assert C.official(['{"results": [{"valid": "2026-01-12", "low": 30}, {"valid": "2026-01-13", "low": "M"}]}']).to_dict() == {pd.Timestamp("2026-01-12"): 30.0}
    assert len(C.CITY) == 20 and C.CITY["KXLOWTNYC"] == ("KNYC", -5) and C.START >= pd.Timestamp("2026-01-29", tz="UTC")


def test_the_end_of_the_month_in_japan_and_europe():
    from lab import farshares as A, monthend as M
    g = np.random.default_rng(8)
    days = pd.bdate_range("1990-07-02", "2026-10-30")
    raw = lambda: pd.DataFrame(np.c_[g.normal(.0003, .012, len(days)), g.normal(.0001, .003, len(days))], days, ["spy", "tlt"])
    r = {"japan": raw(), "europe": raw()["1999-01-04":]}
    price = lambda x: 100 * (1 + x).cumprod()
    pairs, us = {k: price(x) for k, x in r.items()}, price(raw())
    pushed = {k: price(x + .002 * A.held(pairs[k])) for k, x in r.items()}
    none, good = A.experiment(pairs, us), A.experiment(pushed, us)
    assert not none["checks"][1]["ok"] and none["sealed"] is None and all(c["ok"] for c in good["checks"]) and good["sealed"]["levels"]["all"]["n"] < 80
    assert good["levels"]["all"]["n"] == good["levels"]["japan"]["n"] + good["levels"]["europe"]["n"] > good["levels"]["own"]["n"] > 0
    # what is measured is what monthend.py holds, and nothing from 2023 on changes the first step
    whole = M.holding(pairs["japan"])["all"]
    assert (whole == A.held(pairs["japan"]))[:"2026-09-30"].all(axis=None)
    t, h = A.table(pairs["japan"], days[0], C_SEALED), whole[:"2022-11-30"]
    x = pairs["japan"][:"2022-12-31"].pct_change().fillna(0); x = x - x.mean()
    assert abs(t[0][:"2022-11"].sum() - (h * x.loc[h.index]).to_numpy().sum()) < 1e-9
    late = {k: c.copy() for k, c in pairs.items()}
    for c in late.values():
        c.loc["2023-01-02":] *= g.uniform(.5, 2, c.loc["2023-01-02":].shape)
    a, b = A.experiment(late, us, {}), A.experiment(pairs, us, {})
    assert a["checks"] == b["checks"] and a["levels"] == b["levels"]
    # a bond: the yield is earned while nothing moves, also at zero and below, and a point more costs about eight percent
    y = pd.Series([5.0, 5.0, 6.0, 0.0, 0.0, -.2, -.2], pd.bdate_range("2020-01-06", periods=7))
    b = A.bond(y)
    assert abs(b.iloc[1] - .05 / 365) < 1e-5 and -.08 < b.iloc[2] < -.07 and abs(b.iloc[4]) < 1e-9 and .015 < b.iloc[5] < .025 and abs(b.iloc[6] + .002 / 365) < 1e-6 and np.isfinite(b).all()
    assert len(A.series(b"day,x\n2020-01-02,1.5\n2020-01-03,.\n2020-01-06,2\n", 1)) == 2


def test_the_end_of_the_month_in_australia_and_switzerland():
    from lab import farmore as F, farshares as A
    swiss = '\ufeff"CubeId";"x"\n"PublishingDate";"2026-12-01 14:30"\n\n"Date";"D0";"Value"\n"2026-06-01";"GDR";"100.5"\n"2026-06-02";"GDR";\n"2026-06-03";"GDR";"101"\n'
    assert F.snb(swiss.encode()).to_dict() == {pd.Timestamp("2026-06-01"): 100.5, pd.Timestamp("2026-06-03"): 101.0}
    aussie = "\ufeffF2 YIELDS\nTitle,a,b\nPublication date,29-Dec-2026,29-Dec-2026\nSeries ID,FCMYGBAG5D,FCMYGBAG10D\n20-May-2013,,3.229\n21-May-2013,3.1,\n22-May-2013,3.1,3.272\n,,\n"
    assert F.rba(aussie.encode()).to_dict() == {pd.Timestamp("2013-05-20"): 3.229, pd.Timestamp("2013-05-22"): 3.272}
    assert F.LATE == .02
    g, days = np.random.default_rng(3), pd.bdate_range("1995-01-02", "2026-10-30")
    raw = lambda: pd.DataFrame(np.c_[g.normal(.0003, .012, len(days)), g.normal(.0001, .003, len(days))], days, ["spy", "tlt"])
    price, r = lambda x: 100 * (1 + x).cumprod(), {"australia": raw(), "swiss": raw()["1998-01-05":]}
    pairs, us = {k: price(x) for k, x in r.items()}, price(raw())
    none, good = F.experiment(pairs, us), F.experiment({k: price(x + .003 * A.held(pairs[k])) for k, x in r.items()}, us)
    assert not none["checks"][1]["ok"] and none["sealed"] is None and all(c["ok"] for c in good["checks"]) and good["sealed"]["ok"]


def test_the_end_of_the_month_in_five_places(monkeypatch, tmp_path):
    from lab import monthend_live as V, monthend_world as W
    days, g = pd.bdate_range("2025-06-02", "2028-06-30"), np.random.default_rng(4)
    made = lambda: 100 * (1 + pd.DataFrame(g.normal(0, .01, (len(days), 2)), days, ["spy", "tlt"])).cumprod()
    close = {k: made() for k in W.COST}
    P, places = lambda x: pd.Period(x, "M"), lambda upto, but=(): {k: (c[:str(P(upto).end_time.date())], P(upto)) for k, c in close.items() if k not in but}
    # each trade is that of monthend_live.py, before its costs
    for x in V.trades(close["america"]):
        t = W.trade(close["america"], P(x["month"]))
        assert abs(t["ahead"] - .1 - x["ahead"]) < .006 and {"shares": "SPY", "bonds": "TLT"}[t["bought"]] == x["bought"]
    # a month is counted once all have it, in order, and never again
    at = pd.Timestamp
    assert W.add([], places("2026-12"), at("2027-02-05")) == [] and W.add([], places("2027-01", ["japan"]), at("2027-03-05")) == []
    one = W.add([], places("2027-01"), at("2027-04-05"))
    assert [r["month"] for r in one] == ["2027-01"] and one[0]["missing"] == []
    changed = {k: (c * g.uniform(.5, 2, c.shape), m) for k, (c, m) in places("2027-03").items()}
    assert W.add(one, changed, at("2027-06-05"))[:1] == one and len(W.add(one, changed, at("2027-06-05"))) == 3
    late = W.add([], places("2027-07", ["japan"]), at("2027-08-05"))
    assert [r["month"] for r in late] == ["2027-01"] and late[0]["missing"] == ["japan"] and "japan" not in late[0]["trades"]
    rows = W.add([], places("2028-05"), at("2028-07-05"))
    r = next(r for r in rows if len(r["trades"]) > 2)
    assert abs(r["ahead"] - np.mean([t["ahead"] for t in r["trades"].values()])) < .001 and .1 < r["ahead"] - r["after"] < .21
    # nothing after a month's end is used
    cut = W.trade(close["japan"][:"2027-05-31"], P("2027-05")); assert cut == W.trade(close["japan"], P("2027-05"))
    # whole months: the next month has begun, or Ken French's file ends with the month
    s = lambda d: pd.Series(1.0, [at(d)])
    assert W.whole(s("2027-02-01"), s("2027-03-02")) == P("2027-01") and W.whole(s("2027-03-02"), library=s("2027-01-29")) == P("2027-01") and W.whole(s("2027-03-02"), library=s("2027-01-14")) == P("2026-12")
    # the reading: only the first 60 months with a trade, a doubter who is right is hardly ever beaten, and shrinking isn't called gone
    rows = lambda x: [{"ahead": None if v is None else float(v)} for v in x]
    good = W.told(rows(g.normal(.9, 1.25, 60))); assert good["says"] == "still there" and good["money"] >= 50 and good["smaller"] < 50
    assert "says" not in W.told(rows([None, *g.normal(0, 1, 59)])) and W.told(rows([*np.tile([1., -1.1], 30), *[9.] * 40]))["says"] == "gone"
    assert np.mean([W.told(rows(g.normal(0, 1.25, 60)))["money"] >= 50 for _ in range(300)]) <= .02
    assert W.told([])["money"] == 1 and W.told([])["done"] == 0
    # a silent source doesn't stop the others and the book is kept
    def broken():
        raise OSError("no answer")
    monkeypatch.setattr(W, "BOOK", tmp_path / "w.json"); monkeypatch.setattr(W, "PLACES", {k: (lambda k=k: places("2027-03")[k]) if k != "swiss" else broken for k in W.COST})
    monkeypatch.setattr(pd.Timestamp, "now", classmethod(lambda c, tz=None: pd.Timestamp("2027-08-05", tz=tz)))
    W.main(); W.main()
    kept = json.loads(W.BOOK.read_text()); assert [r["month"] for r in kept["months"]] == ["2027-01"] and kept["months"][0]["missing"] == ["swiss"]


C_SEALED = pd.Timestamp("2023-01-01")


def test_earnings_knows_only_what_was_answered(monkeypatch, tmp_path):
    from lab import earnings as E
    g, D = np.random.default_rng(3), E.DAY
    say = "As of market creation, X is estimated to release earnings on December 4, 2026. The Street consensus estimate for X's {} EPS for the relevant quarter is {} as of market creation. If X releases earnings without it, other."
    e = lambda how, size, **k: {"title": "Will Build-A-Bear (BBW) beat quarterly earnings?", "startDate": "2026-11-25T18:59:05Z", "markets": [{"conditionId": "0x1", "description": say.format(how, size), "closed": True, "closedTime": "2026-12-04 21:00:00+00", "outcomePrices": '["0", "1"]', **k}]}
    r = E.read(e("GAAP", "$0.43")); assert r["who"] == "BBW" and str(r["at"]) == "2026-12-02 17:00:00+00:00" and r["book"] == 1 and r["loss"] == 0 and abs(np.exp(r["size"]) - .43) < 1e-9 and r["won"] == 0
    r = E.read(e("non-GAAP", "-$0.02")); assert r["book"] == 0 and r["loss"] == 1 and abs(np.exp(r["size"]) - .02) < 1e-9
    assert E.read(e("GAAP", "($1.20)"))["loss"] == 1 and np.isnan(E.read(e("GAAP", "$1", closed=False))["won"]) and np.isnan(E.read(e("GAAP", "$1", outcomePrices='["0.5", "0.5"]'))["won"])
    assert E.read(e("GAAP", "$-0.61") | {"title": "Will CoreWeave (CRWV) beat Q4 2026 quarterly earnings?"})["loss"] == 1 and E.read(e("GAAP", "$1") | {"title": "Will X (X) beat its quarterly EPS estimate?"})["who"] == "X"
    assert E.read(e("GAAP", "$1") | {"title": "Will Nike (NKE) say tariff?"}) is None and E.read(e("GAAP", "$1") | {"markets": []}) is None
    # facts: answers that weren't there yet, or came too lately, can't move a chance
    n = 900; named = pd.Timestamp("2025-10-01", tz="UTC") + pd.to_timedelta(np.sort(g.integers(0, 420, n)), unit="D")
    d = pd.DataFrame({"ticker": [f"q{i}" for i in range(n)], "who": [f"c{i % 150}" for i in range(n)], "named": named, "at": named - 2 * D + pd.Timedelta(hours=17), "made": named - 9 * D, "size": g.normal(0, 1, n), "loss": g.integers(0, 2, n) * 1., "book": g.integers(0, 2, n) * 1., "closed": named + .9 * D})
    d["won"] = (g.random(n) < 1 / (1 + np.exp(-1 + d.book))) * 1.
    a = E.facts(d); cut = pd.Timestamp("2026-07-01", tz="UTC"); x = d.copy(); x.loc[x.closed >= cut, "won"] = 1 - x.won[x.closed >= cut]; b = E.facts(x)
    early = a["at"] < cut + 28 * D; assert early.sum() > 200 and np.allclose(a.facts[early], b.facts[early]) and not np.allclose(a.facts, b.facts) and a.facts[a.book == 0].mean() > a.facts[a.book == 1].mean() + .1
    first = a["at"].min(); assert (d.closed < pd.Timestamp(first.strftime("%Y-%m-01"), tz="UTC")).sum() >= E.LEAST
    two = pd.concat([d.head(1), d.head(1).assign(ticker="again", made=d.made[0] + D), d.head(1).assign(ticker="open", who="z", won=np.nan)]); assert list(E.tidy(two).ticker) == ["q0"]
    # bets: the price is the last one before, only trades on our side afterwards fill, selling no is buying yes, and what comes later than a day is too late
    at = pd.Timestamp("2027-01-12 17:00", tz="UTC"); h = lambda k: int((at + pd.Timedelta(hours=k)).timestamp())
    t = lambda k, side, what, p, size=50: {"timestamp": h(k), "side": side, "outcome": what, "price": p, "size": size}
    book = {"cheap": [t(-60, "BUY", "Yes", .9), t(-3, "BUY", "Yes", .50), t(2, "SELL", "Yes", .40), t(3, "SELL", "No", .55), t(30, "BUY", "Yes", .1)], "late": [t(-3, "BUY", "Yes", .50), t(26, "BUY", "Yes", .45)], "small": [t(-3, "BUY", "Yes", .50), t(2, "BUY", "Yes", .45, 5)], "fair": [t(-3, "BUY", "Yes", .85), t(1, "BUY", "Yes", .85)]}
    monkeypatch.setattr(E, "PAUSE", 0); monkeypatch.setattr(E.B, "CACHE", tmp_path)

    def get(url):
        name = url.split("condition_id=")[1].split("&")[0]
        return json.dumps({"data": book[name][:2] if "cursor" not in url else book[name][2:], "pagination": {"next_cursor": None if "cursor" in url or len(book[name]) < 3 else "n"}})
    monkeypatch.setattr(E.heat, "get", get)
    q = pd.DataFrame({"ticker": list(book), "at": at, "made": at - 9 * D, "closed": at + 2 * D, "won": 1., "facts": .85})
    got, priced = E.bets(q, tmp_path); assert set(priced.ticker) == set(book) and set(priced.seen) == {.5, .85} and list(got.ticker) == ["cheap"] and got.side.iloc[0] == "yes" and abs(got.paid.iloc[0] - .45) < 1e-9 and got.won.iloc[0] == 1
    assert abs(E.mix(.85, .5) - 1 / (1 + (.15 / .85) ** .5)) < 1e-9 and E.bets(q.assign(closed=at - D))[0].empty
    # the sort step sees nothing of 2027, and the proof nothing else
    seen = {}
    monkeypatch.setattr(E, "questions", lambda last: d.assign(named=d.named + 200 * D, at=d["at"] + 200 * D, made=d.made + 200 * D, closed=d.closed + 200 * D)); monkeypatch.setattr(E, "bets", lambda x: (x, x.assign(seen=.7)))
    monkeypatch.setattr(E.F, "run", lambda id, name, early, later, labels, groups, **k: seen.update(early=early, later=later()[0], **k))
    E.main(pd.Timestamp("2027-03-01", tz="UTC")); assert len(seen["early"]) > 50 and seen["early"].named.max() < E.SPLIT <= seen["later"]["at"].min() and seen["later"]["at"].max() < pd.Timestamp("2027-02-27", tz="UTC") and seen["split"] == E.SPLIT
    # every question with a price: nothing is said before 300 are old enough, worthless facts get no yes, good ones do, and a reading stays
    n = 700; p = g.uniform(.3, .9, n); f = g.uniform(.2, .95, n); t = pd.DataFrame({"ticker": [f"z{i:03}" for i in range(n)], "who": [f"c{i % 200}" for i in range(n)], "named": E.SPLIT + pd.to_timedelta(np.arange(n) // 5, unit="D"), "seen": p, "facts": f})
    late = pd.Timestamp("2027-06-01", tz="UTC"); good, bad = t.assign(won=(g.random(n) < f) * 1.), t.assign(won=(g.random(n) < p) * 1.)
    few = E.reading({"readings": []}, good.head(299), late); assert few["readings"] == [] and few["next"] == 300 and "slope" not in json.dumps(few)
    r = E.reading({"readings": []}, good, late); assert r["over"] == "yes" and r["readings"][0]["questions"] == 300 and E.reading(dict(r), bad, late)["readings"] == r["readings"]
    r = E.reading({"readings": []}, bad, late); assert r.get("over") in (None, "no") and len(r["readings"]) == 2 and E.reading({"readings": []}, bad, E.END)["over"] in ("no", "not shown")
    # the follower asks nothing in 2026, and leaves out reports named less than 50 days ago
    monkeypatch.setattr(E, "SHOWN", tmp_path / "e.json"); E.follow(pd.Timestamp("2026-12-31", tz="UTC")); assert not E.SHOWN.exists()
    asked = []; monkeypatch.setattr(E, "bets", lambda x: (asked.append(x), (x, x.assign(seen=.7)))[1]); E.follow(pd.Timestamp("2027-03-30", tz="UTC")); assert asked[0].named.max() <= pd.Timestamp("2027-02-08", tz="UTC") and asked[0].named.min() >= E.SPLIT and json.loads(E.SHOWN.read_text())["questions"] == len(asked[0])
    E.follow(pd.Timestamp.now(tz="UTC") + D); assert len(asked) == 1


def old_market(seed=0, last="2022-12-30"):
    """A made-up market with Saturdays until 1952, a few holidays and swings that come in waves."""
    d = pd.date_range("1926-07-01", last)
    d = d[(d.day_of_week < 5) | (d.day_of_week == 5) & (d < "1952-06-01")]
    d = d[~((d.month == 7) & (d.day == 4)) & ~((d.month == 12) & (d.day == 25)) & ~((d.month == 1) & (d.day == 1))]
    rng = np.random.default_rng(seed)
    swing = .009 * np.exp(.5 * np.sin(np.arange(len(d)) / 700) + .3 * np.sin(np.arange(len(d)) / 90))
    return pd.Series(.0003 + swing * rng.standard_normal(len(d)), d), pd.Series(.0001, d)


def test_old_years_calendar_and_saturdays():
    from lab import oldyears as O
    got = O.rules()
    assert len(got) == len({x["rule"] for x in got}) > 50 and not any({"spy", "vix", "o", "h", "l"} & set("".join(k if k.isalpha() else " " for k in x["rule"]).split()) for x in got)
    x, _ = old_market()
    y = O.five(x)
    assert (y.index.day_of_week < 5).mean() > .9999 and abs(np.log1p(x).sum() - np.log1p(y).sum()) < 1e-9
    assert np.isclose(y["1930-01-10"], (1 + x["1930-01-10"]) * (1 + x["1930-01-11"]) - 1)
    cal = O.calendar(y.index)
    assert "1930-07-05" not in cal.index and cal.eve["1930-07-03"] == 1 and cal.after["1930-07-07"] == 1                  # 4 July 1930 was a Friday: its Saturday counts to the Thursday, the next day is a Monday
    assert cal.eve["1935-07-03"] == 1 and cal.after["1935-07-05"] == 1 and cal.eve["1935-07-05"] == 0
    gone = y.drop(pd.DatetimeIndex(["1963-11-25"]))
    assert O.calendar(gone.index).eve["1963-11-22"] == 0 and O.calendar(y.drop(pd.DatetimeIndex(["1964-11-25"])).index).eve["1964-11-24"] == 1


def test_old_years_blind_planted_and_no_look_ahead():
    from lab import fundmill as F, oldyears as O
    over, idle = (O.five(k) for k in old_market())
    got = O.rules()
    pos = O.days_held(got, over + idle)
    # the scores are those of the mill's own luck check
    p, x = pos["Before a holiday"].fillna(0).to_numpy()[:, None], over.to_numpy()[:, None]
    assert np.isclose(F.checks.tail(O.scores(p, x)[0, 0]), F.plain(p, x))
    # nothing held before a day may depend on that day, or on the one before it, because the trade is made a day late
    cut, other = pd.Timestamp("1987-10-19"), over.copy()
    other[other.index >= cut] = np.random.default_rng(9).standard_normal((other.index >= cut).sum()) * .03
    again, k = O.days_held(got, other + idle), pos.index.searchsorted(cut)
    pd.testing.assert_frame_equal(pos.iloc[:k + 2], again.iloc[:k + 2])
    assert not pos.iloc[k + 2:].equals(again.iloc[k + 2:])
    blind = O.study(got, over, idle, times=300)
    assert blind["all"]["alike_luck"] > .05 and blind["all"]["above2_luck"] > .05 and not any(r["holds"] or r["survives"] for r in blind["rules"])
    # every rule gets a lead of its own that lasts, some good and some bad
    lead = np.random.default_rng(5).normal(0, .0009, pos.shape[1])
    real = O.study(got, over + (pos.fillna(0) @ lead), idle, times=300)
    assert real["all"]["alike"] > .4 and real["all"]["alike_luck"] < .02 and real["all"]["best_luck"] < .02 and any(r["holds"] for r in real["rules"])
    # the years after 2022 are never read
    late = pd.concat([over, pd.Series(.05, pd.bdate_range("2023-01-02", "2023-06-30"))])
    assert O.study(got, late, late * 0 + .0001, times=300)["all"] == O.study(got, over, over * 0 + .0001, times=300)["all"]


def test_strong_industries_in_other_countries(monkeypatch):
    from lab import sectorsabroad as S
    g, months, names = np.random.default_rng(5), pd.period_range("1999-07", "2025-12", freq="M"), [str(k) for k in range(10, 65, 5)]
    def land(slow):
        """Sectors with a drift of their own that changes slowly (slow > 0) or without any."""
        drift = pd.DataFrame(g.normal(0, 1, (len(months), 11))).rolling(12, min_periods=1).mean().to_numpy() * slow
        return pd.DataFrame(g.normal(.005, .04, (len(months), 11)) + drift, months, names), pd.DataFrame(9.0, months, names)
    lands = "usa aus can deu fra gbr bra chn ind kor twn".split()
    none, good = {c: land(0) for c in lands}, {c: land(.05) for c in lands}
    a, b = S.experiment(none, .002), S.experiment(good, .002)
    assert not a["checks"][1]["ok"] and a["sealed"] is None and all(c["ok"] for c in b["checks"]) and b["sealed"]["ok"] and b["levels"]["worst"]["ahead"] < 0 < b["levels"]["best"]["ahead"]
    assert b["months"] == 282 - 7 and b["sealed"]["months"] == 36 and set(b["levels"]) == set(S.NAMES) and S.experiment(good, .002, {"ok": False})["sealed"] == {"ok": False}
    # the hidden months change nothing in the known ones, and no pick knows its own month, the month before, or anything later
    wild = {c: (pd.concat([r[:"2022-12"], r["2023-01":] * 0 + 9]), n) for c, (r, n) in none.items()}
    assert S.experiment(wild, .002) == a
    r, n = good["aus"]
    other = r.copy(); other.iloc[99:] = g.normal(0, .3, other.iloc[99:].shape)
    x, y = S.lead(r, n)[1], S.lead(other, n)[1]
    assert np.allclose(x[:101], y[:101]) and not np.allclose(x[101], y[101]) and np.allclose(x[20:].sum(1), 1)
    # bought after the month of waiting, held six months, a sixth of the money each time
    one = pd.DataFrame(0.0, months[:30], names); one.iloc[5, 3] = .5; one.iloc[5, 7] = .4
    w = S.lead(one, n.iloc[:30])[1]
    assert w[:7].sum() == 0 and w[7, 3] == w[7, 7] == .5 and abs(w[12, 3] - .5) < 1e-9 and abs(w[13, 3] - 5 / 12) < .09
    # too few companies, too few sectors: the country doesn't count. A sector that vanishes earns what the others do
    thin = n.copy(); thin.iloc[:, 5:] = 4
    assert np.isnan(S.lead(r, thin)[0]).all() and np.isnan(S.lead(r, n)[0][:7]).all()
    gone = r.copy(); gone.iloc[60:, 0] = np.nan
    assert np.isfinite(S.lead(gone, n)[0][7:]).all()
    # what is the same as in America is taken out
    us = pd.Series(g.normal(.01, .03, 282), months[:282])
    d = pd.DataFrame({"lead": us * .5 + g.normal(0, .002, 282), "fee": 0.0, "market": g.normal(0, .04, 282), "lands": 9})
    j = S.judge(d, us, .002)
    assert j["checks"][1]["got"] < .002 and j["checks"][1]["own part"] > .05 and not j["checks"][1]["ok"]
    # the file as it comes
    raw = io.BytesIO()
    with zipfile.ZipFile(raw, "w") as z:
        z.writestr("x.csv", "gics,date,n,location,ret,freq,weighting\n10,2000-01-31,7,jpn,0.01,monthly,vw_cap\n15,2000-01-31,8,jpn,-0.02,monthly,vw_cap\n10,2000-02-29,7,jpn,0.03,monthly,vw_cap\n")
    r, n = S.read(raw.getvalue())
    assert r.loc["2000-02", "10"] == .03 and np.isnan(r.loc["2000-02", "15"]) and n.loc["2000-01", "15"] == 8 and list(r) == ["10", "15"]
