"""The three lives that bet pretend money on Kalshi's questions."""
import json

import pytest
from cryptography.fernet import Fernet

from lab import stakes as S


def book():
    b = {"lives": []}
    S.begin(b, "2026-12-26")
    return b


def test_only_good_offers_are_taken_and_only_what_is_there():
    good = lambda p: .55 - p - S.B.fee(p) >= .08
    n, cost = S.fill([(.40, 10), (.44, 7), (.47, 1000)], good, 1000)
    assert n == 17 and cost == pytest.approx(4 + 3.08 + .29)                  # at 47 cents too little is left after fees
    assert S.fill([(.40, 1000)], good, 50)[0] == 119 and S.fill([(.40, 1000)], good, 50)[1] <= 50
    assert S.fill([(.01, 1000)], good, 50) == (0, 0.0) and S.fill([], good, 50) == (0, 0.0) and S.fill([(.4, 9)], good, .2) == (0, 0.0)


def test_every_life_bets_in_its_own_way_and_within_its_limits():
    b, asked = book(), []
    look = lambda t: asked.append(t) or {"yes": [(.40, 1e6)], "no": [(.62, 1e6)]}
    S.take(b, "rain", "NYC", {"A": .8, "B": .57}, {"A": .8, "B": .57}, look, "2026-12-26")
    by = {x["how"]: x for x in b["lives"]}
    assert {h: [x["ticker"] for x in v["bets"]] for h, v in by.items()} | {"monkey": 0} == {"weather": ["A"], "forecaster": [], "careful": ["A"], "full": ["A", "B"], "favourite": [], "monkey": 0} and sorted(asked) == ["A", "B"]
    spent = {h: sum(x["cost"] for x in v["bets"]) for h, v in by.items()}
    assert 495 < spent["weather"] <= 500 and 245 < spent["careful"] <= 250 and 1000 < spent["full"] <= 2000 and 195 < spent["monkey"] <= 200 and all(S.worth(x) == pytest.approx(10000) for x in b["lives"])
    S.take(b, "forecasts", "Q", {"C": .45}, {"C": .1}, look, "2026-12-26")
    assert not by["forecaster"]["bets"] and by["full"]["bets"][-1]["side"] == "no" and len(by["weather"]["bets"]) == 1               # half the price: nothing looks cheap enough. On its own opinion it does
    S.take(b, "heat", "X", {"D": .5}, {"D": .5}, lambda t: {"yes": [(.12, 50)], "no": [(.88, 30), (.90, 500)]}, "2026-12-26")
    f = by["favourite"]["bets"]
    assert len(f) == 1 and f[0]["n"] == 30 and f[0]["side"] == "no"          # only what is there


def test_a_lost_life_ends_and_its_open_bets_run_out():
    b = book()
    a = next(x for x in b["lives"] if x["how"] == "full")
    a["cash"] = 6000.; a["bets"] = [{"idea": "rain", "key": "k", "ticker": t, "side": "yes", "n": 4000, "cost": 2000., "fair": .7, "day": "2026-12-26", "won": None} for t in "AB"]
    S.settle(b, lambda t: "no" if t == "A" else None, "2026-12-27")
    S.begin(b, "2026-12-27")
    assert a["ended"] is None and S.worth(a) == 8000
    a["cash"] -= 1500
    S.settle(b, lambda t: None, "2026-12-27"); S.begin(b, "2026-12-27")
    assert a["ended"] == "2026-12-27" and len(b["lives"]) == 6
    S.settle(b, lambda t: "yes", "2026-12-28"); S.begin(b, "2026-12-28")
    assert a["cash"] == 8500 and [x["n"] for x in b["lives"] if x["how"] == "full"] == [1, 2]


def test_nothing_private_is_shown_and_a_new_key_does_not_lose_the_past(tmp_path, monkeypatch):
    monkeypatch.setattr(S, "BOOK", tmp_path / "s.bin"); monkeypatch.setattr(S, "SHOWN", tmp_path / "s.json")
    b, box = book(), Fernet(Fernet.generate_key())
    S.take(b, "rain", "NYC", {"SECRET": .8}, {"SECRET": .8}, lambda t: {"yes": [(.4, 1e6)], "no": []}, "2026-12-26")
    S.settle(b, lambda t: "no", "2026-12-27"); S.mark(b, "2026-12-27"); S.save(b, box)
    text = S.SHOWN.read_text()
    assert "SECRET" not in text and b"SECRET" not in S.BOOK.read_bytes()
    p = json.loads(text)
    assert all(x["value"] is None and x["curve"] == [] and x["won"] is None for x in p["lives"]) and p["subjects"] == [] and p["lives"][0]["done"] == 1      # one bet alone would give the price away
    assert S.load(box) == b
    new = S.load(Fernet(Fernet.generate_key()))
    assert all(x["ended"] for x in new["lives"]); S.begin(new, "2026-12-29"); assert len(new["lives"]) == 12; S.save(new, box)
    for i in range(5):
        b["lives"][0]["bets"].append({"idea": "rain", "key": str(i), "ticker": str(i), "side": "yes", "n": 10, "cost": 4., "fair": .6, "day": "2026-12-27", "won": 1})
    q = S.page(b)
    assert q["lives"][0]["value"] is not None and q["subjects"][0][0] == "Rain" and q["subjects"][0][2] == 5


def test_a_locked_book_is_packed_and_not_locked_again_for_nothing(tmp_path, monkeypatch):
    from lab import club
    monkeypatch.setenv("TIINGO_KEY", "k"); monkeypatch.setattr(S, "BOOK", tmp_path / "s.bin"); monkeypatch.setattr(S, "SHOWN", tmp_path / "s.json")
    b, plain = book(), Fernet(club.base64.urlsafe_b64encode(club.hashlib.sha256(b"skud ledger k").digest()))
    b["lives"][0]["curve"] = [[f"2027-01-{k:02}", 10000.0] for k in range(1, 29)] * 9
    S.save(b, plain); long = len(S.BOOK.read_bytes())
    assert S.load(club.box()) == b                                   # a book from before 31 December 2026
    b["lives"][0]["cash"] = 1.0
    S.save(b, club.box()); first = S.BOOK.read_bytes()
    assert len(first) < long / 4 and S.load(club.box()) == b
    S.save(b, club.box()); assert S.BOOK.read_bytes() == first
    b["lives"][0]["cash"] = 2.0
    S.save(b, club.box()); assert S.load(club.box()) == b
