"""The fund mill and the question mill, on made-up numbers."""
import json

import numpy as np
import pandas as pd
import pytest

from lab import askmill as K, bets as B, centurymill as C, oddsmill as O, fundmill as F, gamemill as G, pickmill as P, sieve as S


def funds(seed=1, start="2003-01-02", end="2026-12-24"):
    days = pd.bdate_range(start, end)
    days = days[~((days.month == 12) & (days.day == 25)) & ~((days.month == 7) & (days.day == 4)) & ~((days.month == 1) & (days.day == 1))]
    g, own = np.random.default_rng(seed), {}
    m = g.normal(.0003, .008, len(days))
    for f in F.FUNDS:
        c = 50 * np.exp(np.cumsum(m + g.normal(0, .006, len(days))))
        a, b = c * g.uniform(1.001, 1.02, len(days)), c * g.uniform(.98, .999, len(days))
        own[f] = pd.DataFrame({"o": c * g.uniform(.995, 1.005, len(days)), "h": a, "l": b, "c": c}, days)
    others = {f: d["c"] for f, d in own.items()} | {"vix": pd.Series(20 * np.exp(np.cumsum(g.normal(0, .03, len(days))) * .1), days), "baa": pd.Series(2 + np.cumsum(g.normal(0, .02, len(days))), days),
                                                   "slope": pd.Series(np.cumsum(g.normal(0, .03, len(days))), days), "oil": pd.Series(60 * np.exp(np.cumsum(g.normal(0, .02, len(days)))), days)}
    return days, own, others


def test_only_the_given_words_and_no_look_ahead():
    for bad in ("__import__('os')", "c.shape", "lag(c, 0)", "lag(c, -5)", "mean(c, 300)", "x + 1", "c[0]", "lag(c, d=3)", "(lambda: 1)()", "'a'", "lag(c, 2.5)", "c(1, 2)", "0 < c < 1", "gain > 1", "lag(c)"):
        with pytest.raises((ValueError, SyntaxError)):
            S.check(bad, F.WORDS, F.BLOCKS)
    for m, least in ((F, 50), (K, 45), (G, 40), (P, 35), (O, 35), (C, 30)):
        got = m.lines(m.LIST.read_text(encoding="utf-8"))
        assert len(got) >= least and max(sum(x["way"] == w for x in got) for w in {x["way"] for x in got}) <= len(got) * .4
    with pytest.raises(ValueError):
        F.lines("a | b | spyy | c > 1 | why")
    with pytest.raises(ValueError):
        K.lines("a | b | maybe | p > 1 | why")


def test_no_fund_rule_can_see_tomorrow():
    days, own, others = funds()
    cut = 4000
    def later(d):
        d = d.copy()
        d.iloc[cut:] = np.nan
        return d
    own2, others2, cal = {k: later(v).fillna(77.) for k, v in own.items()}, {k: later(v).fillna(3.) for k, v in others.items()}, F.calendar(days)
    for x in F.lines(F.LIST.read_text(encoding="utf-8")):
        a, b = F.held(x, own, others, cal), F.held(x, own2, others2, cal)
        assert a.iloc[:cut + 1].equals(b.iloc[:cut + 1]), x["name"]                       # what is held up to two days after the last known close
        assert a.iloc[300:].notna().all().all(), x["name"]


def test_the_calendar():
    days, _, _ = funds()
    c = F.calendar(days)
    assert c.loc["2024-12-24", "eve"] == 1 and c.loc["2024-12-26", "after"] == 1 and c.loc["2024-12-31", "left"] == 0 and c.loc["2024-12-02", "day"] == 1
    assert c.loc["2024-09-20", "expiry"] == 0 and c.loc["2024-09-18", "expiry"] == 2 and c.loc["2024-09-23", "expiry"] == -1 and c.loc["2024-09-13", "odd"] == 1
    assert 14.8 < c.loc["2024-06-20", "light"] < 15.3 and 9 < c.loc["2024-12-20", "light"] < 9.5 and c.loc["2024-10-01", "dark"] == 1 and c.loc["2024-03-01", "dark"] == 0
    assert F.calendar(days[:-3])["left"].iloc[-1] >= 2                                      # the running month isn't taken for finished
    x = {"funds": "spy", "rule": "day == 1"}
    own = {"spy": pd.DataFrame({k: 1. for k in "ohlc"}, days)}
    p = F.held(x, own, {}, c)["spy"]
    assert (c.day[p == 1] == 1).all() and p.sum() > 200                                      # held on the first trading day itself


def test_the_fund_mill_finds_what_is_there_and_nothing_else(monkeypatch):
    days, own, others = funds()
    cal = F.calendar(days)
    r = pd.DataFrame({k: v["c"].pct_change() for k, v in own.items()})
    idle = pd.Series(.00005, days)
    r.loc[cal.day == 3, "spy"] += .006
    k = F.steps(own, others, cal, r, idle, r["spy"])
    rule = lambda n, w: {"name": n, "way": "x", "funds": "spy", "rule": w, "why": "y"}
    kept = S.grind([rule("real", "day == 3"), rule("copy", "(day > 2) & (day < 4)"), rule("nothing", "day == 9"), rule("always", "c > 0"), rule("never", "c < 0"), rule("bad", "wild(c, 5) / vote > 1")], [], *k)
    by = {x["name"]: x for x in kept}
    assert by["real"]["exam"]["ok"] and by["real"]["hidden"]["p"] < .01 and by["copy"]["twin"] == "real" and "sorted" not in by["nothing"] and "few" in by["always"] and "few" in by["never"]
    s = S.summary(kept, "a year")
    json.dumps(s)
    assert s["tried"] >= 3 and s["passed"] == 1
    luck = [F.steps(own, others, cal, pd.DataFrame({k: v["c"].pct_change() for k, v in funds(9)[1].items()}), idle, r["spy"])[1](rule("n", f"day == {d}"))["p"] for d in range(1, 19)]
    assert min(luck) > .002 and np.mean(luck) > .25                                          # nothing there: no rule looks sure


def asks(tmp_path, monkeypatch, n=900):
    """Made-up questions with three answers each. In politics a jump comes back."""
    g, ms, hs = np.random.default_rng(3), [], []
    for i in range(n):
        start = pd.Timestamp("2024-01-05", tz="UTC") + pd.Timedelta(days=int(g.integers(0, 700)))
        kind, code = ("KXSENATEX", "politics") if i % 2 else ("KXHIGHNY", "weather")
        event = f"{kind}-{(start + pd.Timedelta(days=6)):%y%b%d}".upper() + f"-{i}"
        p = g.dirichlet([3, 3, 3])
        jump = i % 2 and i % 3 == 0
        win = g.choice(3, p=p)
        for a in range(3):
            t = f"{event}-{a}"
            ms.append((t, event, kind, "yes" if a == win else "no", start, start + pd.Timedelta(days=6, hours=23), 500.))
            for d in range(6):
                q = float(np.clip(p[a] + (.25 if jump and a == 0 and d == 3 else 0), .02, .98)) * 100
                for h in (15, 18):
                    for side in ("yes", "no"):
                        hs.append((t, start.normalize() + pd.Timedelta(days=d + 1, hours=h), side, round(q), round(q), 50))
    m = pd.DataFrame(ms, columns=["ticker", "event_ticker", "series", "result", "open_time", "close_time", "volume"])
    h = pd.DataFrame(hs, columns=["ticker", "hour", "side", "first", "last", "n"])
    m.to_parquet(tmp_path / "m.parquet"); h.to_parquet(tmp_path / "h.parquet")
    monkeypatch.setattr(B, "MARKETS", tmp_path / "m.parquet"); monkeypatch.setattr(B, "HOURS", tmp_path / "h.parquet"); monkeypatch.setattr(B, "CACHE", tmp_path)
    return h


def test_the_question_mill(tmp_path, monkeypatch):
    h = asks(tmp_path, monkeypatch)
    d = K.join(K.ready(K.build(B.db())), pd.DataFrame({"ticker": [], "at": pd.to_datetime([], utc=True), "y": [], "n": []}))
    assert {"politics", "weather"} == set(d.kind) and d.many.max() == 3 and (d.due <= 6).all() and d.total.between(.9, 1.35).all()
    odd = d.head(3).assign(ticker=["KXX-25BEF31-A", "KXX-25JAN05-A", "KXX-A"], series="KXX")
    assert K.ready(odd).due.isna().tolist() == [True, False, True]
    one = d[(d.day1 > .2)]
    assert len(one) and (one.no_paid <= 1 - one.p + K.SLACK + 1e-6).all() and (one.no_bought > one["at"]).all()
    first, exam, hidden = K.steps(d)
    x = {"name": "back", "way": "x", "side": "no", "rule": "(politics == 1) & (day1 > 0.15)", "why": "y"}
    b = K.picks(x, d)
    assert len(b) == len(set(d[(d.kind == "politics") & (d.day1 > .15)].event)) and b.gain.mean() > .1
    assert isinstance(exam(x), str) or exam(x)["bets"] >= 100
    # what happens after the look changes the price paid, never the choice
    late = h.copy(); late.loc[late.hour.dt.hour == 18, ["first", "last"]] = 50
    late.to_parquet(tmp_path / "h.parquet")
    e = K.join(K.ready(K.build(B.db())), pd.DataFrame({"ticker": [], "at": pd.to_datetime([], utc=True), "y": [], "n": []}))
    a, c = (z.sort_values(["ticker", "at"]).reset_index(drop=True) for z in (d, e))
    k = a.merge(c, on=["ticker", "at"])
    assert len(k) == len(a) == len(c) and np.allclose(k.p_x, k.p_y) and np.allclose(k.day1_x.dropna(), k.day1_y.dropna()) and np.allclose(k.eager_x, k.eager_y)


def test_every_question_rule_runs(tmp_path, monkeypatch):
    asks(tmp_path, monkeypatch, 200)
    d = K.join(K.ready(K.build(B.db())), pd.DataFrame({"ticker": [], "at": pd.to_datetime([], utc=True), "y": [], "n": []}))
    for x in K.lines(K.LIST.read_text(encoding="utf-8")):
        b = K.picks(x, d)
        assert b.gain.notna().all() and (b["at"] < b.closed).all(), x["name"]


def test_the_third_place_test_uses_the_mills_own_rule(tmp_path, monkeypatch):
    from lab import thirds
    asks(tmp_path, monkeypatch, 300)
    got = []
    monkeypatch.setattr(B, "prepare", B.db); monkeypatch.setattr(K, "TABLE", tmp_path / "t.parquet"); monkeypatch.setattr(K, "BIG", tmp_path / "big.parquet"); pd.DataFrame({"ticker": ["none"], "at": pd.to_datetime(["2024-01-01"], utc=True), "y": [0.0], "n": [0.0]}).to_parquet(tmp_path / "big.parquet"); monkeypatch.setattr(B, "run", lambda id, name, d, groups: got.append((id, d, groups)))
    thirds.main()
    id, d, groups = got[0]
    assert id == "thirds" and {"at", "closed", "bought", "paid", "won"} <= set(d) and d.won.isin([0, 1]).all() and (d.bought >= d["at"]).all() and sum(len(d[f(d)]) for f in groups.values()) == len(d)


def test_subjects():
    s = pd.Series(["KXNFLGAME", "KXBTCD", "KXHIGHNY", "KXCPIYOY", "KXINXD", "KXTRUMPMENTION", "KXSENATETX", "KXSPOTIFYD", "KXRT", "KXWHATEVERZZ", "KXNBAMVP", "HIGHCHI"])
    assert list(K.subject(s)) == ["sport", "crypto", "weather", "economy", "market", "words", "politics", "culture", "culture", "other", "sport", "weather"]


def test_the_rotation_mill():
    days, own, _ = funds(5)
    g = np.random.default_rng(2)
    for f in sorted(set(sum(P.GROUPS.values(), [])) - set(own)):
        own[f] = own["spy"] * np.exp(np.cumsum(g.normal(0, .006, len(days))))[:, None]
    own["fxi"] = own["fxi"].copy(); own["fxi"].loc[days < "2004-10-08"] = np.nan
    cut = 4000
    late = {f: d.where(np.repeat(np.arange(len(d))[:, None] < cut, 4, 1), 77.) for f, d in own.items()}
    for x in P.lines(P.LIST.read_text(encoding="utf-8")):
        a, b = P.held(x, own), P.held(x, late)
        assert a.iloc[:cut + 1].equals(b.iloc[:cut + 1]), x["name"]                       # nothing after the last known close is used
        full = a.sum(axis=1).iloc[1100:]
        assert full.between(.99, 1.001).all() and (a >= 0).all().all(), x["name"]
    r, idle = pd.DataFrame({f: d["c"].pct_change(fill_method=None) for f, d in own.items()}), pd.Series(.00005, days)
    rule = lambda n, f: {"name": n, "way": "x", "funds": "sectors", "best": "3", "hold": "5", "rule": f, "why": "y"}
    k = P.steps(own, r, idle, r["spy"])
    assert abs(k[0](rule("nothing", "-total(r, 40)"))[0]["z"]) < 3
    fees = k[0](rule("nothing", "-r"))[0]["fees"]
    assert .01 < fees < .06                                                                  # a fifth of the money moves every day at most, both ways
    wild = {f: d.copy() for f, d in own.items()}
    z = r[P.SECTORS].shift(2).rank(axis=1) >= 7                                              # what rose two days ago earns a little more
    r2 = r.copy(); r2[P.SECTORS] = r[P.SECTORS] + z * .002
    kept = S.grind([rule("real", "r"), rule("copy", "r * 2")], [], *P.steps(wild, r2, idle, r["spy"]))
    assert kept[0]["exam"]["ok"] and kept[0]["hidden"]["p"] < .01 and kept[1]["twin"] == "real"
    m = P.look(rule("same", "-total(r, 20)"), own, r, idle, P.F.START, P.F.EXAM)
    assert abs(np.corrcoef(m.extra, m.usual)[0, 1]) < .01                                    # nothing left of moving with the group


def games(n=260):
    """Four teams that play each other daily, as the table of askmill.py: one row per side."""
    g, rows, names = np.random.default_rng(4), [], ["AA", "BB", "CC", "DD"]
    for i in range(n):
        day = pd.Timestamp("2025-04-01", tz="UTC") + pd.Timedelta(days=i)
        for a, b in ((0, 1), (2, 3)) if i % 2 else ((0, 2), (1, 3)):
            e, win = f"KXMLBGAME-{day:%y%b%d}".upper() + names[a] + names[b], g.integers(0, 2)
            for j, side in enumerate((a, b)):
                rows.append({"ticker": f"{e}-{names[side]}", "event": e, "series": "KXMLBGAME", "at": day + pd.Timedelta(hours=17), "p": .5, "day1": .0, "day7": np.nan, "age": 1., "size": 100. + j, "size1": 50., "eager": .5, "result": "yes" if j == win else "no",
                             "closed": day + pd.Timedelta(hours=27), "many": 2, "rank": 1, "total": 1., "due": 0., "kind": "sport", "weekday": day.day_of_week, "yes_paid": .5, "no_paid": .5, "yes_bought": day + pd.Timedelta(hours=18), "no_bought": day + pd.Timedelta(hours=18)})
    return pd.DataFrame(rows)


def test_the_game_mill_knows_only_the_past():
    raw = games()
    d = G.ready(raw)
    assert set(d.what) == {"mlb"} and (d.game == 1).all() and d.groupby("event").second.sum().eq(1).all() and d[d.second == 1].apply(lambda x: x.event.endswith(x.ticker[-2:]), axis=1).all()
    for team, t in d.groupby("team"):
        t = t.sort_values("at")
        w, run = (t.result == "yes").astype(float).tolist(), 0
        assert np.isnan(t.won.iloc[0]) and t.won.tolist()[1:] == w[:-1] and np.allclose(t.rest.iloc[1:], 14 / 24)
        for k in range(1, len(w)):
            run = (run + 1 if run > 0 else 1) if w[k - 1] else (run - 1 if run < 0 else -1)
            assert t.streak.iloc[k] == run
            assert np.isnan(t.form.iloc[k]) if k < 3 else np.isclose(t.form.iloc[k], np.mean(w[max(0, k - 5):k]) - .5)
    flipped = raw.copy()                                                                     # how today's and later games end changes nothing that is known today
    cut = pd.Timestamp("2025-08-01", tz="UTC")
    flipped.loc[flipped["at"] > cut, "result"] = "yes"
    e = G.ready(flipped)
    known = d["at"] < cut + pd.Timedelta(days=1)
    assert d.loc[known, G.OWN].equals(e.loc[known, G.OWN])
    first, exam, _ = K.steps(d, G.EXAM, G.HIDDEN, G.picks)
    x = {"name": "a", "way": "b", "side": "yes", "rule": "(game == 1) & (p > 0.4)", "why": "c"}
    b = G.picks(x, d)
    assert len(b) == d.event.nunique() and b.won.isin([0, 1]).all() and first(x)[0]["bets"] == d[d["at"] < G.EXAM].event.nunique() and isinstance(exam(x), dict)
    for x in G.lines(G.LIST.read_text(encoding="utf-8")):
        b = G.picks(x, d)
        assert b.gain.notna().all() and (b["at"] < b.closed).all(), x["name"]
    assert list(G.sport(pd.Series(["KXNCAAFGAME", "KXNCAAMBGAME", "KXWNBAGAME", "KXNBAGAME", "KXATPMATCH", "KXUFCFIGHT", "KXEPLGAME", "KXPGATOUR", "KXNFLGAME"]))) == ["college", "college", "women", "nba", "tennis", "fight", "soccer", "other", "nfl"]


def soccer_file(seed=0, days=420):
    """Six teams, everybody against everybody, in the columns of football-data.co.uk. Prices are fair with 6% on top."""
    g, rows = np.random.default_rng(seed), []
    for i in range(days):
        t = g.permutation(6)
        for a, b in ((t[0], t[1]), (t[2], t[3]), (t[4], t[5])):
            p = np.array([.45, .27, .28]); k = g.choice(3, p=p)
            h, w = {0: (2, 0), 1: (1, 1), 2: (0, 1)}[k]
            rows.append({"Date": (pd.Timestamp("2010-08-01") + pd.Timedelta(days=4 * i)).strftime("%d/%m/%y"), "HomeTeam": f"T{a}", "AwayTeam": f"T{b}", "FTHG": h, "FTAG": w, "HST": g.integers(1, 9), "AST": g.integers(1, 9), **{c: 1 / (q * 1.06) for c, q in zip(("B365H", "B365D", "B365A"), p)}})
    return pd.DataFrame(rows)


def test_fair_prices_add_up_and_undo_a_margin():
    p = np.array([[.5, .3, .2], [.9, .07, .03]])
    f = O.fair(1 / p ** .93)
    assert np.allclose(f, p, atol=1e-6) and np.allclose(O.fair([[1.9, 1.9]]), .5)


def test_the_odds_mill_knows_only_earlier_days():
    raw = soccer_file()
    d = O.ready(O.soccer(raw, "England", 1, "1011"))
    assert d.groupby("game").p.sum().between(.999, 1.001).all() and d.groupby("game").result.sum().eq(1).all() and set(d.draw) == {0, 1}
    for who, t in d[d.draw == 0].groupby("who"):
        t = t.sort_values("at"); w = t.result.tolist()
        assert np.isnan(t.won.iloc[0]) and t.won.tolist()[1:] == w[:-1] and t.lastp.tolist()[1:] == t.p.tolist()[:-1] and (t.rest.iloc[1:] == t["at"].diff().dt.days.iloc[1:]).all() and t.played.tolist() == list(range(len(t)))
        assert np.allclose(t.lucky.iloc[5:], [(t.margin_ - 0).iloc[k - 5:k].mean() - (t.margin_ - t.lucky_).iloc[k - 5:k].mean() for k in range(5, len(t))])
    other = raw.copy(); cut = 900
    other.loc[cut:, ["FTHG", "FTAG", "HST", "AST"]] = [5, 0, 1, 9]
    e = O.ready(O.soccer(other, "England", 1, "1011"))
    early = d["at"] <= pd.to_datetime(raw.Date[cut], dayfirst=True)
    assert d.loc[early, [*O.OWN, "foelucky", "foeform"]].equals(e.loc[early, [*O.OWN, "foelucky", "foeform"]])      # not even on the day itself
    x = {"side": "yes", "rule": "(home == 1) & (p > 0.1)"}
    b = O.picks(x, d)
    assert len(b) == d.game.nunique() and abs(b.gain.mean() + 2.2) < 4 and len(O.picks({"side": "no", "rule": "draw == 1"}, d)) == d.game.nunique()
    for x in O.lines(O.LIST.read_text(encoding="utf-8")):
        O.picks(x, d)


def test_tennis_doesnt_give_the_winner_away():
    g = np.random.default_rng(3); n = 400; names = np.array([f"P{i:02}" for i in range(30)])
    w = g.integers(0, 30, n); l = (w + g.integers(1, 30, n)) % 30
    raw = pd.DataFrame({"Date": pd.date_range("2010-01-04", periods=n), "Winner": names[w], "Loser": names[l], "WRank": w + 1, "LRank": l + 1, "Wsets": 2, "Lsets": g.integers(0, 2, n), "Best of": 3, "Surface": g.choice(["Clay", "Hard"], n), "Round": "1st Round", "Comment": ["Walkover" if i == 5 else "Completed" for i in range(n)], "B365W": 1.9, "B365L": 1.9})
    t = O.tennis(raw, False)
    d = O.ready(t)
    assert len(t) == n - 1 and .4 < t["first"].mean() < .6 and d.groupby("game").result.sum().eq(1).all() and np.allclose(d.p, .5)
    assert np.allclose(d.groupby("game").ranks.sum(), 0) and d.home.eq(0).all() and set(d.sets.dropna()) == {2, 3}
    assert (t.a < t.b).all()


def test_promotion_is_read_from_last_season():
    a, b = soccer_file(1, 40), soccer_file(2, 40)
    b.Date = (pd.to_datetime(b.Date, dayfirst=True) + pd.Timedelta(days=365)).dt.strftime("%d/%m/%Y")
    d = O.ready(pd.concat([O.soccer(a, "England", 2, "1011"), O.soccer(b, "England", 1, "1112")], ignore_index=True))
    assert d[d.season == "1112"].new.dropna().eq(1).all() and d[d.season == "1011"].new.dropna().eq(0).all()


def test_the_century_mill():
    import io, zipfile
    g = np.random.default_rng(0); days = pd.bdate_range("1926-07-01", "2005-12-31")
    r = pd.DataFrame(g.normal(.0004, .01, (len(days), 49)), days, [f"i{k}" for k in range(49)]); r.iloc[:15000, 48] = np.nan
    f, e, h = C.steps(r, pd.Series(.0001, days), r.mean(axis=1))
    x = lambda n, rule, hold="5": {"name": n, "way": "w", "best": "8", "hold": hold, "rule": rule, "why": "y"}
    assert abs(f(x("a", "total(r, 20)"))[0]["z"]) < 3.5 and set(e(x("a", "total(r, 20)"))) >= {"ahead", "z", "p", "paid"} and "spy" in h(x("a", "total(r, 20)"))
    up = r.shift(2).rank(axis=1) > 41
    better = r + up * .002
    assert C.steps(better, pd.Series(.0001, days), r.mean(axis=1))[1](x("b", "r", "1"))["z"] > 5
    text = "made up\n\n  Average Value Weighted Returns -- Daily\n,Agric,Food \n19260701,   0.56,  -0.07\n19260702,  -99.99,   1.00\n\n  Average Equal Weighted Returns -- Daily\n,Agric,Food\n19260701, 9, 9\n"
    z = io.BytesIO(); zf = zipfile.ZipFile(z, "w"); zf.writestr("a.csv", text); zf.close()
    d = C.read(z.getvalue())
    assert list(d.columns) == ["agric", "food"] and len(d) == 2 and np.isnan(d.iloc[1, 0]) and np.isclose(d.iloc[0, 0], .0056)


def test_us_games():
    g, rows = np.random.default_rng(1), []
    for i in range(300):
        day = (pd.Timestamp("2010-10-01") + pd.Timedelta(days=i)).strftime("%Y-%m-%d")
        for h, a in (("A", "B"), ("C", "D")):
            x, y = 100 + g.integers(1, 9), 100
            if g.random() < .5: x, y = y, x
            rows += [{"game_id": f"{i}{h}", "date": day, "season": 2010, "team": t, "opponent": o, "home_away": w, "score_for": f, "score_against": s, "moneyline": m} for t, o, w, f, s, m in ((h, a, "H", x, y, -150), (a, h, "A", y, x, 130))]
    raw = pd.DataFrame(rows)
    assert np.allclose(O.american(pd.Series([150, -200, 100, -100])), [2.5, 1.5, 2, 2])
    d = O.ready(O.league(raw, "nba"))
    assert len(d) == 1200 and d.us.eq(1).all() and d.nba.eq(1).all() and d.draw.eq(0).all() and d.groupby("game").p.sum().between(.999, 1.001).all() and d.groupby("game").home.sum().eq(1).all()
    t = d[d.who == "nba A"].sort_values("at"); w = t.result.to_numpy()
    assert t.record.iloc[:25].isna().all() and t.won.iloc[1:].tolist() == w[:-1].tolist() and (t.rest.iloc[1:] == 1).all()
    k = 60; f, s = t["for_"].iloc[k - 40:k].mean(), t["against_"].iloc[k - 40:k].mean(); q = (f / s) ** 13.9
    assert np.isclose(t.record.iloc[k], w[k - 40:k].mean() - q / (1 + q))
    both = O.ready(pd.concat([O.league(raw, "nba"), O.soccer(soccer_file(3, 100), "England", 1, "1011")], ignore_index=True))
    assert both.groupby("sport").game.nunique().to_dict() == {"nba": 600, "soccer": 300} and both[both.sport == "nba"].result.sum() == 600


def test_bookmakers_find_their_games():
    from lab import books
    for league, names in {"mlb": ["St.Louis Cardinals", "Athletics", "Chicago White Sox", "Boston Red Sox"], "nba": ["Portland Trail Blazers", "Philadelphia 76ers"], "nfl": ["Los Angeles Rams", "Washington Commanders"], "nhl": ["Utah Mammoth", "Vegas Golden Knights", "Columbus Blue Jackets"]}.items():
        assert all(books.codes(league, n) for n in names)
    assert books.codes("mlb", "Chicago White Sox") == ["CWS", "CHW"] and [len(t.split("|")) for t in books.TEAMS.values()] == [30, 30, 32, 34]
    b = pd.DataFrame({"league": "mlb", "date_et": ["2025-06-03", "2025-06-03", "2025-06-04", "2025-06-04"], "start_time_utc": ["2025-06-03T23:00:00Z", "2025-06-03T16:00:00Z", "2025-06-04T23:00:00Z", "2025-06-04T18:00:00Z"],
                      "home_team": ["Chicago Cubs", "San Diego Padres", "Chicago Cubs", "Chicago Cubs"], "away_team": ["Athletics", "New York Mets", "Athletics", "Athletics"], "open_home_win_prob": [.6, .55, .6, .6]})
    look, unknown = books.lookup(b)
    d = pd.DataFrame([("KXMLBGAME-25JUN03ATHCHC", "ATH", "2025-06-03"), ("KXMLBGAME-25JUN03ATHCHC", "CHC", "2025-06-03"), ("KXMLBGAME-25JUN031200NYMSD", "SD", "2025-06-03"), ("KXMLBGAME-25JUN04ATHCHC", "CHC", "2025-06-04"), ("KXMLBGAME-25JUN03ATHCHC", "CHC", "2025-06-02")], columns=["event", "code", "day"])
    d = d.assign(ticker=d.event + "-" + d.code, what="mlb", game=1, at=pd.to_datetime(d.day, utc=True) + pd.Timedelta(hours=17))
    book, hours = books.join(d, look)
    assert not unknown and np.allclose(book[[0, 1, 4]], [.4, .6, .6]) and np.isnan(book[[2, 3]]).all() and hours[0] == 6 and hours[4] == 30      # a game that has begun and two on one day are left out


def test_big_money_is_counted_by_side_and_only_until_five(tmp_path):
    t = pd.DataFrame({"ticker": ["A"] * 5 + ["B"], "count": [1000, 1000, 100, 2000, 500, 900], "yes_price": [40, 40, 40, 90, 40, 20], "taker_side": ["yes", "no", "yes", "no", "yes", "no"],
                      "created_time": pd.to_datetime(["2024-05-01 18:00", "2024-05-02 16:59", "2024-05-02 12:00", "2024-05-02 12:00", "2024-05-02 17:00", "2024-05-02 09:00"], utc=True)})
    t.to_parquet(tmp_path / "t.parquet")
    w = K.big(B.db(), tmp_path / "t.parquet")                                             # 400 yes, 600 no, 40 too small, 200 too small; 200 too small; 720 no
    at = pd.Timestamp("2024-05-02 17:00", tz="UTC")
    d = K.join(pd.DataFrame({"ticker": ["A", "B", "C"], "at": [at] * 3}), w)
    assert d.whales.round(6).tolist() == [1000, 720, 0] and d.whale.round(6).tolist() == [.4, 0, .5]
    assert len(w) == 2
