"""From $5 as high as it gets."""
import json
import random

import pytest

from lab import climb as C, coach


def book():
    b = {"lives": []}
    C.begin(b, "2026-12-26")
    return b


def deep(p):
    return {"yes": [(p, 1e6)], "no": [(round(1.02 - p, 2), 1e6)]}


def test_five_tries_start_each_in_another_way():
    t = book()["tries"]
    assert len({x["how"] for x in t}) == 5 and all(x["cash"] == 5 for x in t) and set(C.WAYS) == set(C.NAMES)


def test_bets_stay_within_the_money_and_the_taste():
    b, asked = book(), []
    found = [("rain", str(i), {f"T{i}": c}, {f"T{i}": deep(p)}) for i, (c, p) in enumerate([(.95, .70), (.75, .40), (.70, .42), (.68, .40), (.45, .20), (.66, .40), (.67, .40), (.50, .50)])]
    C.play(b, found, lambda t: asked.append(t) or deep({f"T{i}": f[3][f"T{i}"]["yes"][0][0] for i, f in enumerate(found)}[t]), "2026-12-26")
    by = {x["how"]: x for x in b["tries"]}
    assert all(x["cash"] >= 0 and C.worth(x) == pytest.approx(5) for x in b["tries"]) and len(asked) == len(set(asked)) and "T7" not in asked
    assert by["all-likely"]["bets"][0]["ticker"] == "T0" and by["all-long"]["bets"][0]["ticker"] == "T4" and by["all-value"]["bets"][0]["ticker"] == "T1"
    assert len(by["half-value"]["bets"]) >= 2 and len(by["fifth-value"]["bets"]) >= 5 and max(x["cost"] for x in by["fifth-value"]["bets"]) <= 1
    assert all(len({x["key"] for x in t["bets"]}) == len(t["bets"]) for t in b["tries"])


def test_an_offer_that_is_gone_is_not_taken():
    b = book()
    C.play(b, [("rain", "a", {"T": .8}, {"T": deep(.4)})], lambda t: {"yes": [(.4, 3), (.79, 1e6)], "no": []}, "2026-12-26")
    got = [x["bets"][0]["n"] for x in b["tries"] if x["bets"]]
    assert got and max(got) == 3


def test_a_lost_try_ends_stays_and_the_next_starts_at_once():
    b = book()
    C.play(b, [("heat", "a", {"T": .8}, {"T": deep(.4)})], lambda t: deep(.4), "2026-12-26")
    C.settle(b, lambda t: None, "2026-12-27"); assert not any(x["ended"] for x in b["tries"])
    C.settle(b, lambda t: "no", "2026-12-27"); C.begin(b, "2026-12-27")
    x = next(x for x in b["tries"] if x["how"] == "all-value")
    assert x["ended"] == "2026-12-27" and "temperature" in x["why"] and x["peak"] == 5 and len(b["tries"]) > 5 and sum(not y["ended"] for y in b["tries"]) == 5
    n = len(x["curve"]); C.settle(b, lambda t: "no", "2026-12-28"); assert len(x["curve"]) == n
    w = book(); C.play(w, [("heat", "a", {"T": .8}, {"T": deep(.4)})], lambda t: deep(.4), "2026-12-26"); C.settle(w, lambda t: "yes", "2026-12-27")
    y = next(x for x in w["tries"] if x["how"] == "all-value")
    assert y["peak"] == C.worth(y) > 11 and not y["ended"]


def test_trust_follows_what_happened():
    lot = random.Random(1)
    says = lambda real, n: [("rain", .6, .45, int(lot.random() < real)) for _ in range(n)]
    assert C.trust([]) == .5 and .3 < C.trust(says(.6, 3)) < .7
    assert C.trust(says(.60, 1500)) > .75 and C.trust(says(.45, 1500)) < .25 and C.trust(says(.30, 1500)) == 0


def test_a_subject_that_loses_is_left_alone_and_can_come_back():
    b = book()
    b["lives"] = [{"how": "full", "bets": [{"idea": "rain", "ticker": str(i), "side": "yes", "n": 10, "cost": 4.5, "fair": .7, "won": int(i % 4 == 0)} for i in range(120)]}]
    found = [("rain", "a", {"T": .7}, {"T": deep(.45)})]
    C.play(b, found, lambda t: deep(.45), "2026-12-26"); assert not any(x["bets"] for x in b["tries"])
    b["lives"][0]["bets"] += [{"idea": "rain", "ticker": "n" + str(i), "side": "yes", "n": 10, "cost": 4.5, "fair": .7, "won": int(i % 10 < 8)} for i in range(400)]
    C.play(b, found, lambda t: deep(.45), "2026-12-26"); assert any(x["bets"] for x in b["tries"])


def test_a_forecast_mixed_with_the_price_teaches_nothing():
    bet = {"idea": "forecasts", "ticker": "Q", "side": "yes", "n": 1, "cost": .4, "fair": .5, "won": 1}
    assert C.evidence({"lives": [{"how": "careful", "bets": [bet]}]}) == [] and len(C.evidence({"lives": [{"how": "full", "bets": [bet]}, {"how": "full", "bets": [bet]}]})) == 1


def test_new_tries_go_the_way_that_climbs():
    t = [{"how": w, "peak": 40. if w == "half-long" else 5.} for w in C.WAYS for _ in range(6)]
    s = C.heights(t)
    assert max(C.WAYS, key=lambda w: s[w][2]) == "half-long" and s["half-long"][1] == 3


def test_the_page_hides_the_bets_and_the_coach_hears_of_it(tmp_path, monkeypatch):
    b = book()
    C.play(b, [("rain", "a", {"SECRET": .8}, {"SECRET": deep(.4)})], lambda t: deep(.4), "2026-12-26")
    p = C.page(b); assert "SECRET" not in json.dumps(p) and p["best"] == 5 and all(x["value"] == 5 for x in p["tries"]) and coach.climbed(p) == [] and coach.climbed(None) == []
    b["lives"] = [{"how": "full", "bets": [{"idea": "rain", "ticker": str(i), "side": "yes", "n": 10, "cost": 4.5, "fair": .7, "won": int(i % 4 == 0)} for i in range(40)]}]
    C.settle(b, lambda t: "no", "2026-12-27"); C.begin(b, "2026-12-27"); p = C.page(b)
    said = coach.climbed(p)
    assert said[0]["text"].startswith(("Rain: expected to win 70% of 41", "Middling")) and p["live"]["rain"][1] < -2
    R = [{"id": "rain", "name": "Rain", "at": "x", "checks": [{"check": "luck", "z": 1.5, "got": .1}]}]
    assert coach.kinds(R, {"weather": ["rain"]}, p["live"])[0]["score"] < coach.kinds(R, {"weather": ["rain"]})[0]["score"]
    monkeypatch.setattr(C, "SHOWN", tmp_path / "c.json"); C.save(b)
    old = {"lives": [], "tries": C.told()}; C.begin(old, "2026-12-29")
    assert len(old["tries"]) == len(b["tries"]) + 5 and C.page(old)["tries"]


def test_money_is_shown_rounded():
    assert [C.about(v) for v in (5, 7.31, 0, 23.4, 1234.)] == [5, 7.5, 0, 23, 1200]
