"""The forward test on words: only what is known, each question once, a verdict that luck rarely gets, nothing shown."""
import json
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import pytest

from lab import words_2027 as F, words_audit as A, words_live as W

NOW = datetime(2027, 1, 10, 17, 5, tzinfo=timezone.utc)
FLAT = {k: {"memory": [0, .5, 1.0, 0, 0, 0], "price": [0, 1.0]} for k in ("companies far", "companies near", "others far", "others near")}


def ask(k, day="27JAN12", s="KXEARNINGSMENTIONA", price="0.50", volume="100", opened="2027-01-05T00:00:00Z"):
    return {"ticker": f"{s}-{day}-{k}", "event_ticker": f"{s}-{day}", "yes_sub_title": k, "open_time": opened, "close_time": "2027-01-20T00:00:00Z", "last_price_dollars": price, "volume_24h_fp": volume, "result": ""}


def old(k, n, said, s="KXEARNINGSMENTIONA"):
    return [{"ticker": f"{s}-26DEC{10 + i}-{k}", "event_ticker": f"{s}-26DEC{10 + i}", "yes_sub_title": k, "open_time": "2026-12-01T00:00:00Z", "close_time": f"2026-12-{10 + i}T20:00:00Z", "result": "yes" if said else "no"} for i in range(n)]


def test_a_question_that_ended_early_is_not_forgotten():
    m = {"ticker": "KXAMENTION-27JAN12-X", "open_time": "2027-01-01T00:00:00Z", "close_time": "2027-01-09T00:00:00Z"}
    assert not W.S.usable(m) and F.open_at_a_look(m) and A.open_at_a_look(m)
    assert not F.open_at_a_look({**m, "close_time": "2027-01-05T16:00:00Z"}) and not F.open_at_a_look({**m, "open_time": "2027-01-11T18:00:00Z", "close_time": "2027-01-13T00:00:00Z"})


def test_todays_looks_know_nothing_later():
    today = [ask("Tariff"), ask("Tariff", "27JAN15"), ask("Tariff", "27JAN18"), ask("Quiet", volume="0"), ask("New word"), ask("Event does not qualify")]
    past = old("Tariff", 6, True) + old("Quiet", 3, True) + old("Event does not qualify", 3, False)
    d = F.today_rows(today, past, NOW).set_index("ticker")
    assert list(d.left) == [2, 5] and (d.asked == 6).all()                                               # 8 days is too far, a new word has no past
    later_on = [{**m, "ticker": m["ticker"].replace("26DEC", "27JAN"), "event_ticker": "E", "close_time": "2027-01-10T18:00:00Z", "result": "no"} for m in old("Tariff", 6, True)]
    assert F.today_rows(today, past + later_on, NOW).set_index("ticker")[F.S.COLS].equals(d[F.S.COLS])
    assert F.S.LOOKS == (7, 4, 3, 2, 1)


def rows(seed, knows, speeches=300, words=8, shock=.4, luck=None):
    """Speeches whose words share a shock. knows: the share of the memory's opinion that is true."""
    g, out = np.random.default_rng(seed), []
    for s in range(speeches):
        z = g.normal(0, shock)
        for w in range(words):
            seen = float(g.uniform(.1, .9)); base = np.log(seen / (1 - seen)); push = g.normal(0, .3)
            memory = 1 / (1 + np.exp(-(base + push)))
            out.append({"ticker": f"KX{'EARN' if s % 2 else ''}MENTION{s}-X-{w}", "event": f"E{s}", "day": f"D{s // 4}", "seen": seen, "price": seen, "memory": memory, "won": float(g.random() < 1 / (1 + np.exp(-(base + knows * push + z)))), "bets": {}})
    return out


def test_the_slope_finds_a_memory_and_not_luck():
    b, z = F.slope(rows(0, 1))
    assert .6 < b < 1.4 and z > 2.88
    none = [F.slope(rows(s, 0, speeches=150))[1] for s in range(200)]
    assert abs(np.mean(none)) < .25 and .75 < np.std(none) < 1.2 and np.mean(np.array(none) > 2) < .06


def test_a_tilt_of_the_whole_crowd_is_not_a_memory():
    r = [{**x, "memory": x["price"] * .9} for x in rows(1, 0)]
    g = np.random.default_rng(0)
    r = [{**x, "won": float(g.random() < x["price"] * .9), "memory": x["memory"] + g.normal(0, .02)} for x in r]
    assert F.slope(r)[1] < 2.5


def fill(book, seed, knows, speeches):
    for k, r in enumerate(rows(seed, knows, speeches)):
        s = int(r["event"][1:])
        r["day"] = str((pd.Timestamp("2027-01-04") + pd.Timedelta(days=s // 3)).date())
        r["bets"] = {"memory": {"side": "yes" if r["memory"] > r["price"] else "no", "paid": .5}} if k % 3 == 0 else {}
        book["rows"].append(r)


def test_readings_come_when_due_and_stay():
    t, book = datetime(2027, 9, 1, tzinfo=timezone.utc), {"rows": [], "readings": []}
    fill(book, 3, 1.5, 310)
    first = [r for r in book["rows"] if r["event"] == "E149"]
    first[0]["won"] = None
    F.read(book, t)
    assert book["readings"] == [] and len(F.finished(book)) == 149                                        # one answer missing holds the reading up
    F.settle(book, [], t)                                                                                 # and after three weeks it is left out
    F.read(book, t)
    assert [r["speeches"] for r in book["readings"]] == [150, 300] and first[0]["late"] and not book.get("over")
    was = json.dumps(book["readings"])
    F.read(book, t)
    assert json.dumps(book["readings"]) == was and book["readings"][1]["verdict"] == "yes"
    F.read(book, datetime(2027, 12, 31, tzinfo=timezone.utc))
    assert book["over"] == "yes" and book["readings"][-1]["speeches"] == 310 and book["readings"][-1]["money"] in ("yes", "not shown")
    lost = {"rows": [], "readings": []}
    for seed in range(20):
        lost = {"rows": [], "readings": []}
        fill(lost, seed, -1, 300)
        F.read(lost, t)
        if lost.get("over"):
            break
    assert lost["over"] == "no" and "money" not in lost["readings"][-1]


def test_a_day_from_start_to_finish(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("TIINGO_KEY", "x")
    for n in ("CURVE", "LEDGER", "SHOWN"):
        monkeypatch.setattr(F, n, tmp_path / n)
    F.main(NOW)
    assert not F.LEDGER.exists()
    F.CURVE.write_text(json.dumps({"curve": FLAT, "gone": ["KXNFLMENTION"]}))
    asked, answers = [], old("Tariff", 6, True) + old("Gold", 6, False)
    monkeypatch.setattr(W, "series", lambda: ["KXEARNINGSMENTIONA", "KXNFLMENTION"])
    monkeypatch.setattr(W, "questions", lambda names: asked.append(names) or ([ask("Tariff"), ask("Gold"), ask("New word")], answers))
    monkeypatch.setattr(F.club, "table", lambda t: {"yes": [(.52, 50.0)], "no": [(.52, 50.0)]})
    F.main(NOW); F.main(NOW.replace(day=11))
    book = lambda: json.loads(F.club.box().decrypt(F.LEDGER.read_bytes()))
    assert asked[0] == ["KXEARNINGSMENTIONA"] and [(r["ticker"][-4:], r["left"], {a: b["side"] for a, b in r["bets"].items()}) for r in book()["rows"]] == [("Gold", 2, {"memory": "no"}), ("riff", 2, {"memory": "yes"})]
    answers += [{**ask("Tariff"), "result": "yes", "close_time": "2027-01-12T22:00:00Z"}]
    F.main(NOW.replace(day=13, hour=3))
    assert [r.get("won") for r in book()["rows"]] == [None, 1.0] and [len(r["knew"]) for r in book()["rows"]] == [4, 4]
    shown = F.SHOWN.read_text() + capsys.readouterr().out
    assert not any(x in shown for x in ("Tariff", "Gold", "KXE", "0.52")) and json.loads(F.SHOWN.read_text())["bets"] == {"memory": 2, "price": 0}
    with pytest.raises(SystemExit):
        F.learn()


def test_the_curve_is_learned_from_living_kinds_only(tmp_path, monkeypatch, capsys):
    from test_saidbefore import world
    ms, seen = world(5, .5, speakers=30, words=8)
    ms = [{**m, "ticker": m["ticker"].replace("KXMENTION", "KXEARNINGSMENTION"), "event_ticker": m["event_ticker"].replace("KXMENTION", "KXEARNINGSMENTION")} for m in ms]
    ms = [m for m in ms if not ("MENTION07" in m["ticker"] and "26NOV" in m["ticker"])]
    ends = max(pd.Timestamp(m["close_time"]) for m in ms if "MENTION07" in m["ticker"])
    monkeypatch.setattr(F, "ALIVE", ends + pd.Timedelta(hours=1))
    monkeypatch.setattr(F, "CURVE", tmp_path / "c.json")
    monkeypatch.setattr(W, "series", lambda: [])
    monkeypatch.setattr(W, "questions", lambda n: ([], ms))
    trades = [{"ticker": m["ticker"], "created_time": (F.S.moment(m["ticker"], k) - pd.Timedelta(hours=2)).isoformat(), "taker_outcome_side": "yes", "yes_price_dollars": f"{float(np.clip(seen[m['ticker'].replace('KXEARNINGSMENTION', 'KXMENTION')], .03, .97)):.2f}", "count_fp": "50.00", "trade_id": f"{m['ticker']}{k}"} for m in ms for k in F.LOOKS]

    def fetch(names, keep, window, start):
        got = [m for m in ms if m["ticker"].split("-")[0] in names and keep(m)]
        pd.DataFrame({"ticker": [m["ticker"] for m in got]}).to_parquet(tmp_path / "m.parquet")
        F.later.hours(trades).to_parquet(tmp_path / "h.parquet")
        return tmp_path / "m.parquet", tmp_path / "h.parquet", got
    monkeypatch.setattr(F.later, "fetch", fetch)
    F.learn()
    got = json.loads(F.CURVE.read_text())
    assert got["gone"] == ["KXEARNINGSMENTION07X"] and set(got["curve"]) == set(FLAT) and got["curve"]["companies far"]["price"][1] > 1.5 and "Word" not in capsys.readouterr().out


def test_words_of_one_speech_are_no_proof_by_themselves():
    """Six words of one speech, bought on six days and all said, are one lucky event: at even money that can never do more than double the doubter's money."""
    bet = lambda d, k: {"arm": "price", "ticker": f"KXAMENTION-27JAN12-{k}", "written": f"2027-01-{d}T17:00:00Z", "settled": "2027-01-12", "paid": .5, "won": 1, "gain": .48}
    assert 1 < W.totals({"bets": [bet(f"{5 + k:02d}", k) for k in range(6)]})["ideas"][1]["proof"] < 2
