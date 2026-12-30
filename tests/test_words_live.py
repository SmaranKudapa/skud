"""Paper bets on words: the same choice as in the test, nothing twice, nothing shown."""
import json
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from lab import words_live as W

NOW = datetime(2027, 1, 10, 17, 5, tzinfo=timezone.utc)
CURVE = {str(k): {"history": [0, .5, 1.0, 0, 0, 0], "price": [-1.0, 1.0]} for k in W.S.LOOKS}


def ask(k, day="27JAN12", price="0.50", volume="100", opened="2027-01-05T00:00:00Z", **more):
    return {"ticker": f"KXAMENTION-{day}-{k}", "event_ticker": f"KXAMENTION-{day}", "yes_sub_title": k, "open_time": opened, "close_time": "2027-01-20T00:00:00Z", "last_price_dollars": price, "volume_24h_fp": volume, "result": "no", **more}


def old(k, n, said):
    return [{"ticker": f"KXAMENTION-26DEC{10 + i}-{k}", "event_ticker": f"KXAMENTION-26DEC{10 + i}", "yes_sub_title": k, "open_time": "2026-12-01T00:00:00Z", "close_time": f"2026-12-{10 + i}T20:00:00Z", "result": "yes" if said else "no"} for i in range(n)]


def test_only_todays_looks_and_only_what_is_known():
    today = [ask("Tariff"), ask("Tariff", "27JAN15"), ask("Tariff", "27JAN11", volume="0"), ask("New word"), ask("Late", opened="2027-01-10T17:03:00Z")]
    d = W.rows(today, old("Tariff", 6, True) + old("Gold", 6, False), NOW).set_index("ticker")
    assert set(d.index) == {"KXAMENTION-27JAN12-Tariff", "KXAMENTION-27JAN12-New word"} and (d.left == 2).all()             # 5 days away isn't a look, and one that wasn't open at 17:00 isn't there
    assert d.loc["KXAMENTION-27JAN12-Tariff", "asked"] == 6 and d.loc["KXAMENTION-27JAN12-Tariff", "last"] == 1 and d.loc["KXAMENTION-27JAN12-New word", "asked"] == 0
    assert W.rows([ask("Tariff", "27JAN30")], [], NOW).empty


def test_a_day_from_start_to_finish(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("TIINGO_KEY", "x")
    for n in ("CURVE", "LEDGER", "SHOWN"):
        monkeypatch.setattr(W, n, tmp_path / n)
    W.CURVE.write_text(json.dumps({"curve": CURVE}))
    monkeypatch.setattr(W, "series", lambda: ["KXAMENTION"])
    monkeypatch.setattr(W, "questions", lambda names: ([ask("Tariff"), ask("New word"), ask("Dear")], old("Tariff", 6, True) + old("Dear", 6, True)))
    monkeypatch.setattr(W.club, "table", lambda t: {"yes": [(.95 if "Dear" in t else .52, 50.0)], "no": [(.95 if "Dear" in t else .50, 50.0)]})
    monkeypatch.setattr(W.club, "result", lambda t: None)
    W.main(NOW); W.main(NOW)
    book = json.loads(W.club.box().decrypt(W.LEDGER.read_bytes()))["bets"]
    assert [(b["arm"], b["side"], b["paid"]) for b in book] == [("history", "yes", .52), ("price", "no", .50)] and all("Tariff" in b["ticker"] for b in book)      # once each, never a word new to the speaker, never at a bad price
    shown = W.SHOWN.read_text() + capsys.readouterr().out
    assert "Tariff" not in shown and "KXA" not in shown and "0.52" not in shown and [x["bets"] for x in json.loads(W.SHOWN.read_text())["ideas"]] == [1, 1]
    monkeypatch.setattr(W.club, "result", lambda t: "yes")
    W.main(NOW.replace(hour=3))
    book = json.loads(W.club.box().decrypt(W.LEDGER.read_bytes()))["bets"]
    assert [b["won"] for b in book] == [1, 0] and book[0]["gain"] == round(.48 - W.B.fee(.52), 4)


def test_the_curve_is_the_one_of_the_test():
    g = np.random.default_rng(0)
    n = 3000
    d = pd.DataFrame({c: g.normal(0, 1, n) for c in W.S.COLS} | {"left": g.choice(W.S.LOOKS, n), "seen": g.uniform(.1, .9, n), "at": pd.Timestamp("2027-01-10 17:00", tz="UTC"), "asked": 3, "ticker": [f"T{k}" for k in range(n)], "event": "E"})
    d["won"] = (g.random(n) < 1 / (1 + np.exp(-d.price))).astype(float)
    curve = W.fit(d)
    assert set(curve) == {str(k) for k in W.S.LOOKS}
    one = d[d.left == 3]
    w = W.S.curve(one[W.S.COLS].to_numpy(float), one.won.to_numpy(float))
    mine = W.wants(one, curve, "history")
    p = 1 / (1 + np.exp(-(w[0] + one[W.S.COLS].to_numpy(float) @ w[1:])))
    assert np.allclose(mine.chance, pd.Series(p, one.index)[mine.index], atol=1e-4) and len(mine) > 10
