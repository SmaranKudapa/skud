"""The fund mill and the question mill, on made-up numbers."""
import json

import numpy as np
import pandas as pd
import pytest

from lab import askmill as K, bets as B, fundmill as F, sieve as S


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
    for m, least in ((F, 50), (K, 45)):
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
    d = K.ready(K.build(B.db()))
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
    e = K.ready(K.build(B.db()))
    a, c = (z.sort_values(["ticker", "at"]).reset_index(drop=True) for z in (d, e))
    k = a.merge(c, on=["ticker", "at"])
    assert len(k) == len(a) == len(c) and np.allclose(k.p_x, k.p_y) and np.allclose(k.day1_x.dropna(), k.day1_y.dropna()) and np.allclose(k.eager_x, k.eager_y)


def test_every_question_rule_runs(tmp_path, monkeypatch):
    asks(tmp_path, monkeypatch, 200)
    d = K.ready(K.build(B.db()))
    for x in K.lines(K.LIST.read_text(encoding="utf-8")):
        b = K.picks(x, d)
        assert b.gain.notna().all() and (b["at"] < b.closed).all(), x["name"]


def test_the_third_place_test_uses_the_mills_own_rule(tmp_path, monkeypatch):
    from lab import thirds
    asks(tmp_path, monkeypatch, 300)
    got = []
    monkeypatch.setattr(B, "prepare", B.db); monkeypatch.setattr(K, "TABLE", tmp_path / "t.parquet"); monkeypatch.setattr(B, "run", lambda id, name, d, groups: got.append((id, d, groups)))
    thirds.main()
    id, d, groups = got[0]
    assert id == "thirds" and {"at", "closed", "bought", "paid", "won"} <= set(d) and d.won.isin([0, 1]).all() and (d.bought >= d["at"]).all() and sum(len(d[f(d)]) for f in groups.values()) == len(d)


def test_subjects():
    s = pd.Series(["KXNFLGAME", "KXBTCD", "KXHIGHNY", "KXCPIYOY", "KXINXD", "KXTRUMPMENTION", "KXSENATETX", "KXSPOTIFYD", "KXRT", "KXWHATEVERZZ", "KXNBAMVP", "HIGHCHI"])
    assert list(K.subject(s)) == ["sport", "crypto", "weather", "economy", "market", "words", "politics", "culture", "culture", "other", "sport", "weather"]
