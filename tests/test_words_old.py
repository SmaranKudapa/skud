"""The follower that knows old calls: counts as Kalshi does, sees only old enough calls, one look a question, nothing shown."""
import json
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from lab import callfacts as C, words_2027 as F, words_live as W, words_old as O

NOW = datetime(2027, 1, 11, 17, 5, tzinfo=timezone.utc)
FLAT = {k: {"memory": [0, .5, 0, 0, 0, 0, 1.0, 0], "price": [0, 1.0, 0, 0, 0, 0]} for k in ("asked far", "asked near", "new far", "new near")}


def ask(k, s="KXEARNINGSMENTIONAAPL", day="27JAN13", price="0.50", volume="100"):
    return {"ticker": f"{s}-{day}-{k}", "event_ticker": f"{s}-{day}", "yes_sub_title": k, "open_time": "2027-01-05T00:00:00Z", "close_time": "2027-01-28T00:00:00Z", "last_price_dollars": price, "volume_24h_fp": volume, "result": ""}


def old(k, n, said, s="KXEARNINGSMENTIONAAPL"):
    return [{"ticker": f"{s}-26DEC{10 + i}-{k}", "event_ticker": f"{s}-26DEC{10 + i}", "yes_sub_title": k, "open_time": "2026-12-01T00:00:00Z", "close_time": f"2026-12-{10 + i}T20:00:00Z", "result": "yes" if said else "no"} for i in range(n)]


def calls(path, days, text, who="AAPL"):
    talk = lambda t: [{"speaker": "Operator", "text": "Welcome."}, {"speaker": "Boss", "text": t + " filler" * 1200}, {"speaker": "Operator", "text": "The first question comes from Ann."}, {"speaker": "Ann", "text": "What about gold?"}]
    pq.write_table(pa.table({"symbol": [who] * len(days), "date": [f"{d} 17:00:00" for d in days], "structured_content": [talk(text(d)) for d in days]}), path)
    return path


def test_a_word_is_counted_as_kalshi_does():
    n = lambda title, text: C.Word(title).count(text.lower())
    assert n("Tariff", "Tariffs, a tariff's cost; tariffed") == 2 and n("Fire", "wildfire, fire-proof") == 1 and n("Battery", "batteries") == 1
    assert n("AI / Artificial Intelligence (3+ times)", "AI and artificial intelligence. Again, said AI") == 3 and C.Word("AI (3+ times)").need == 3 and C.Word("401(k)").need == 1
    own, other = C.sides([{"speaker": "Operator", "text": "Hi"}, {"speaker": "Boss", "text": "Tariff"}, {"speaker": "Operator", "text": "first question"}, {"speaker": "Ann", "text": "Gold?"}, {"speaker": "Boss", "text": "No"}])
    assert "tariff" in own and "no" in own and "gold" not in own and "gold" in other


def test_only_calls_old_enough_count_and_later_ones_change_nothing(tmp_path):
    days = [str(d.date()) for d in pd.date_range("2022-01-20", "2025-04-25", freq="91D")]
    said, at = {}, pd.Timestamp("2027-01-08 17:00", tz="UTC")
    n = O.count(said, {("AAPL", "Tariff"), ("AAPL", "Gold"), ("NOPE", "Gold")}, lambda: calls(tmp_path / "a.parquet", days, lambda d: "Tariff" if d > "2024-06-01" else "Nothing"))
    assert n == 3 and said["NOPE"] == {"days": [], "words": {}} and O.count(said, {("NOPE", "Silver"), ("AAPL", "Gold")}, None) == 0
    a, b = str((at - pd.Timedelta(days=1330)).date()), str((at - pd.Timedelta(days=600)).date())
    use = [d for d in days if a <= d < b]; yes = sum(d > "2024-06-01" for d in use)
    assert O.facts(said, "AAPL", "Tariff", at)[0] == pytest.approx(O.S.logit((yes + 1) / (len(use) + 2))) and O.facts(said, "AAPL", "Gold", at)[1] == 0                 # asked by an analyst only
    then = pd.Timestamp("2025-07-10 17:00", tz="UTC")                                       # a look of the learning time may not know the calls of the 600 days before it
    was = O.facts(said, "AAPL", "Tariff", then)
    said["AAPL"]["words"]["Tariff"] = [k if d < str((then - pd.Timedelta(days=600)).date()) else 99 for d, k in zip(said["AAPL"]["days"], said["AAPL"]["words"]["Tariff"])]
    assert O.facts(said, "AAPL", "Tariff", then) == was and O.facts(said, "AAPL", "Silver", at) is None
    assert O.facts(said, "AAPL", "Tariff", pd.Timestamp("2029-01-01", tz="UTC")) is None


def test_which_company():
    assert O.company("KXEARNINGSMENTIONDEER-27FEB18-X") == "DE" and O.company("KXMENTIONEARNMU-27MAR20-X") == "MU" and O.company("KXTRUMPMENTION-27JAN12-X") is None
    assert not O.asks({"ticker": "KXEARNINGSMENTIONDE-27FEB18-X", "yes_sub_title": "Event does not qualify"})


def test_todays_looks_know_nothing_later():
    today = [ask("Tariff"), ask("New word"), ask("Tariff", day="27JAN19"), ask("Quiet", volume="0")]
    d = O.today_rows(today, old("Tariff", 6, True), NOW).set_index("ticker")
    assert sorted(d.asked) == [0, 6] and set(O.cell(d)) == {"asked near", "new near"}
    later_on = [{**m, "ticker": m["ticker"].replace("26DEC", "27JAN"), "event_ticker": "E", "close_time": "2027-01-11T18:00:00Z", "result": "no"} for m in old("Tariff", 6, True) + old("New word", 3, True)]
    assert O.today_rows(today, old("Tariff", 6, True) + later_on, NOW).set_index("ticker")[O.S.COLS].equals(d[O.S.COLS])


def test_a_day_from_start_to_finish(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("TIINGO_KEY", "x")
    for n in ("CURVE", "LEDGER", "SHOWN", "SAID"):
        monkeypatch.setattr(O, n, tmp_path / n)
    O.main(NOW)
    assert not O.LEDGER.exists()
    O.CURVE.write_text(json.dumps({"curve": FLAT}))
    O.save_said({})
    days, answers, fetched = [str(d.date()) for d in pd.date_range("2023-06-20", "2025-04-25", freq="91D")], old("Tariff", 6, True), []
    monkeypatch.setattr(W, "series", lambda: [])
    monkeypatch.setattr(W, "questions", lambda names: ([ask("Tariff"), ask("New word"), ask("Tariff", s="KXEARNINGSMENTIONNOPE")], answers))
    monkeypatch.setattr(O.club, "table", lambda t: {"yes": [(.52, 50.0)], "no": [(.52, 50.0)]})
    real = O.count
    broken = lambda: (_ for _ in ()).throw(OSError("down"))
    monkeypatch.setattr(O, "count", lambda said, pairs: real(said, pairs, broken))
    O.main(NOW)
    book = lambda: json.loads(O.club.box().decrypt(O.LEDGER.read_bytes()))
    assert book()["rows"] == []                                                             # the set can't be read: nothing is guessed, and tomorrow is another day
    monkeypatch.setattr(O, "count", lambda said, pairs: real(said, pairs, lambda: fetched.append(1) or calls(tmp_path / "a.parquet", days, lambda d: "Tariff tariff")))
    O.main(NOW.replace(day=12)); O.main(NOW.replace(day=12, hour=20))
    assert len(fetched) == 1 and [(r["ticker"][-8:], r["asked"], {a: b["side"] for a, b in r["bets"].items()}) for r in book()["rows"]] == [("New word", 0, {"memory": "no"}), ("3-Tariff", 6, {"memory": "yes"})]
    answers += [{**ask("Tariff"), "result": "yes", "close_time": "2027-01-13T22:00:00Z"}]
    O.main(NOW.replace(day=14, hour=3))
    assert [r.get("won") for r in book()["rows"]] == [None, 1.0]
    shown = O.SHOWN.read_text() + capsys.readouterr().out
    assert not any(x in shown for x in ("Tariff", "New word", "KXE", "0.52", "AAPL")) and json.loads(O.SHOWN.read_text())["never asked before"] == 1
    with pytest.raises(SystemExit):
        O.learn()


def test_the_curve_finds_what_old_calls_know(tmp_path, monkeypatch, capsys):
    """A made-up exchange whose price knows half of what the old calls say."""
    monkeypatch.setenv("TIINGO_KEY", "x")
    g, ms, said, trades = np.random.default_rng(1), [], {}, []
    firms = [f"F{k:02d}" for k in range(30)]; days = [str(d.date()) for d in pd.date_range("2022-01-20", "2025-04-25", freq="91D")]
    for f in firms:
        love = g.normal(0, 1.5, 12); said[f] = {"days": days, "words": {f"W{f}{w}": [int(g.random() < 1 / (1 + np.exp(-x))) for _ in days] for w, x in enumerate(love)}}
        for q, day in enumerate(("2025-08-12", "2025-11-12", "2026-02-12", "2026-05-12")):
            at = pd.Timestamp(day, tz="UTC"); code = at.strftime("%y%b%d").upper()
            for w, x in enumerate(love):
                m = {"ticker": f"KXEARNINGSMENTION{f}-{code}-{w}", "event_ticker": f"KXEARNINGSMENTION{f}-{code}", "yes_sub_title": f"W{f}{w}", "open_time": (at - pd.Timedelta(days=12)).isoformat(), "close_time": (at + pd.Timedelta(hours=22)).isoformat(), "result": "yes" if g.random() < 1 / (1 + np.exp(-x)) else "no", "volume_fp": "100"}
                ms.append(m); p = 1 / (1 + np.exp(-x / 2 - g.normal()))
                trades += [{"ticker": m["ticker"], "created_time": (F.S.moment(m["ticker"], 7) - pd.Timedelta(hours=2)).isoformat(), "taker_outcome_side": "yes", "yes_price_dollars": f"{float(np.clip(p, .03, .97)):.2f}", "count_fp": "50.00", "trade_id": m["ticker"]}]
    for n in ("CURVE", "SAID"):
        monkeypatch.setattr(O, n, tmp_path / n)
    monkeypatch.setattr(W, "series", lambda: [f"KXEARNINGSMENTION{f}" for f in firms])
    monkeypatch.setattr(W, "questions", lambda n: ([], ms))
    monkeypatch.setattr(O, "count", lambda had, pairs: had.update(said))

    def fetch(names, keep, window, start):
        got = [m for m in ms if m["ticker"].split("-")[0] in names and keep(m)]
        pd.DataFrame({"ticker": [m["ticker"] for m in got]}).to_parquet(tmp_path / "m.parquet"); F.later.hours(trades).to_parquet(tmp_path / "h.parquet")
        return tmp_path / "m.parquet", tmp_path / "h.parquet", got
    monkeypatch.setattr(O.later, "fetch", fetch)
    O.learn()
    c = json.loads(O.CURVE.read_text())
    assert c["questions"] == len(ms) and sum(c["curve"]["new far"]["memory"][6:]) > .3 and "WF" not in O.CURVE.read_text() + capsys.readouterr().out


def test_the_dry_run_prints_totals_only(capsys, monkeypatch):
    from lab import words_dry as D
    today = [{**ask("Tariff"), "yes_bid_dollars": "0.30", "yes_ask_dollars": "0.34", "volume_fp": "5"}, {**ask("Tariffs / Duties", day="27JAN20", volume="0"), "yes_bid_dollars": "0.30", "yes_ask_dollars": "0.40", "volume_fp": "9"}, ask("Gold", s="KXEARNINGSMENTIONGONE")]
    flat = {k: {"memory": [0, .5, 1.0, 0, 0, 0], "price": [0, 1.0]} for k in ("companies far", "companies near", "others far", "others near")}
    monkeypatch.setattr(D.W, "questions", None)
    D.main((today, old("Tariff", 6, True) + old("Gold", 2, True, s="KXEARNINGSMENTIONGONE")), {"gone": ["KXEARNINGSMENTIONGONE"], "curve": flat})
    shown = capsys.readouterr().out
    assert not any(x in shown for x in ("Tariff", "Gold", "KX", "AAPL")) and '"open questions": 2' in shown and "1 questions of 1 kinds" in shown and '"never asked in these words, but nearly": 1' in shown and '"bets, memory": 1' in shown
