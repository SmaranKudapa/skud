"""Paper bets that nothing happens in time: the right questions, one vote a storyline, and nothing counted before its deadline is past."""
import json
from datetime import datetime, timedelta, timezone

import pytest

from lab import bythen_live as L

NOW = datetime(2027, 2, 10, 17, 5, tzinfo=timezone.utc)
BOOK = {"yes": [(.51, 50.0)], "no": [(.52, 50.0)]}


def q(id, title, group=None, age=1.5, left=60, place="kalshi"):
    return {"place": place, "id": id, "group": group or id, "title": title, "opened": (NOW - timedelta(days=age)).isoformat(), "ends": (NOW + timedelta(days=left)).isoformat(), "offers": id}


def test_titles():
    for t in ("Will Iran and Israel sign a treaty before Jul 1, 2027?", "Ceasefire by March 31?", "OpenAI IPO in 2027?", "Will the bill become law by end of 2027?"):
        assert L.fits(t), t
    for t in ("Will Bitcoin hit $200,000 by December 31?", "Will there be at least 5 executive orders in May?", "Will 40 to 59 tornadoes occur in May?", "Will he still be CEO by June 30?", "Will Ann win the election in 2027?", "Who will leave?", "What will he say by June?"):
        assert not L.fits(t), t


def test_offers_that_may_be_bought():
    assert L.price(BOOK) == pytest.approx((.495, .52))
    assert L.price({"yes": [(.56, 50.0)], "no": [(.52, 50.0)]}) is None                       # too far apart
    assert L.price({"yes": [(.51, 50.0)], "no": [(.52, 5.0)]}) is None                        # not enough on offer
    assert L.price({"yes": [(.51, 50.0)], "no": [(.52, 1.0), (.70, 50.0)]}) is None           # the rest is too dear
    assert L.price({"yes": [(.11, 50.0)], "no": [(.90, 50.0)]}) is None and L.price({"yes": [], "no": [(.5, 50.0)]}) is None


def test_one_vote_a_storyline_and_only_at_its_moment(monkeypatch):
    monkeypatch.setattr(L, "table", lambda x: {"yes": [(.41, 50.0)], "no": [(.62, 50.0)]} if x["id"] == "far" else BOOK)
    found = [q("far", "Will Iran and Israel sign a treaty by June 30, 2027?", "T"), q("near", "Will Iran and Israel sign a treaty by May 31, 2027?", "T"), q("else", "Israel and Iran sign treaty by April 30?", place="polymarket"),
             q("other", "Will Apple release a foldable phone by June 30?"), q("old", "Will Congress abolish the penny by June 30?", age=4), q("soon", "Will the pope resign by March?", left=5), q("week", "Will Turkey leave NATO by June 30?", age=7.5)]
    new = L.look(found, [], NOW)
    assert {(b["id"], b["arm"]) for b in new} == {("near", "day"), ("other", "day"), ("week", "week")}      # of one treaty only the date nearest 50 cents, on either market
    assert L.look(found, new, NOW) == []


def test_nothing_counts_before_its_deadline(monkeypatch):
    b = [{"arm": "day", "place": "kalshi", "id": str(k), "group": str(k), "words": [], "ends": "2027-02-01T00:00:00+00:00", "written": "2027-01-05T17:00:00Z", "paid": .5} for k in range(7)]
    b += [{**b[0], "id": "early", "ends": "2027-06-01T00:00:00+00:00"}]
    monkeypatch.setattr(L.club, "result", lambda i: {"0": "yes", "early": "yes", "6": None}.get(i, "no"))
    L.settle(b)
    r = L.totals(b, NOW)["ideas"][0]
    assert (r["bets"], r["done"], r["late"], r["won"]) == (8, 6, 1, 5) and b[-1]["won"] == 0 and r["gain"] == pytest.approx(5 / 6 - .5 - .07 * .25, abs=1e-4)


def test_a_late_answer_costs_the_doubters_money():
    """Until it comes, what was staked on it counts as lost."""
    b = [{"arm": "day", "written": f"2027-01-0{k + 1}T17:00:00Z", "settled": f"2027-01-{k + 10}T17:00:00Z", "ends": f"2027-01-{k + 10}T00:00:00+00:00", "paid": .5, "won": 1, "gain": .48} for k in range(8)]
    all_in = L.totals(b, NOW)["ideas"][0]["proof"]
    b[0].pop("won")
    assert all_in > 1 and L.totals(b, NOW)["ideas"][0]["proof"] < all_in - .4


def test_annulled_on_polymarket(monkeypatch):
    say = {"closed": True, "outcomePrices": '["0.5","0.5"]'}
    monkeypatch.setattr(L.heat, "get", lambda u: json.dumps(say))
    b = {"place": "polymarket", "id": "1"}
    assert L.won(b) == .5
    say["outcomePrices"] = '["0","1"]'
    assert L.won(b) == 1
    say["closed"] = False
    assert L.won(b) is None


def test_a_day_from_start_to_finish(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("TIINGO_KEY", "x")
    for n in ("LEDGER", "SHOWN"):
        monkeypatch.setattr(L, n, tmp_path / n)
    m = lambda k, title, **more: {"ticker": k, "title": title, "yes_sub_title": "", "can_close_early": True, "volume_fp": "5000", "open_time": (NOW - timedelta(days=1.5)).isoformat(), "close_time": (NOW + timedelta(days=60)).isoformat(), **more}
    events = [{"category": "Politics", "series_ticker": "KXPOPE", "title": "Pope", "markets": [m("KXPOPE-27", "Will the pope resign before Jul 1, 2027?"), m("KXPOPE-28", "Will the pope resign before Dec 1, 2027?", can_close_early=False)]},
              {"category": "Sports", "series_ticker": "KXBALL", "title": "Ball", "markets": [m("KXBALL-27", "Will he retire before Jul 1, 2027?")]}]
    monkeypatch.setattr(L.club, "ask", lambda p: {"events": events, "cursor": ""})
    monkeypatch.setattr(L.club, "table", lambda k: BOOK)
    monkeypatch.setattr(L.club, "result", lambda k: None)
    monkeypatch.setattr(L.heat, "get", lambda u: (_ for _ in ()).throw(OSError()))              # Polymarket is down
    L.main(NOW); L.main(NOW)
    bets = json.loads(L.club.box().decrypt(L.LEDGER.read_bytes()))["bets"]
    assert [b["id"] for b in bets] == ["KXPOPE-27"] and bets[0]["paid"] == .52
    shown = L.SHOWN.read_text() + capsys.readouterr().out
    assert "POPE" not in shown and "0.52" not in shown
    L.SHOWN.unlink(); L.LEDGER.unlink()
    L.main(datetime(2026, 12, 31, 17, tzinfo=timezone.utc))
    assert [x["bets"] for x in json.loads(L.SHOWN.read_text())["ideas"]] == [0, 0]               # nothing before the first day
