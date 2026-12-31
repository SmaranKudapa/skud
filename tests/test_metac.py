"""The Metaculus bot: curves that Metaculus takes, no nonsense handed in, and no key within reach of the part that reads the web."""
import json
import subprocess
import random
from datetime import datetime, timezone
from pathlib import Path

import pytest

from metac import shape as S, talk as K, think as T

SCALE = {"range_min": 0, "range_max": 100, "zero_point": None, "inbound_outcome_count": 200}
NUM = {"id": 5, "post": 9, "title": "How many?", "type": "numeric", "closes": "2027-02-01T12:00:00Z", "scaling": SCALE, "open_lower_bound": False, "open_upper_bound": True, "unit": "miles"}
YES, WHY = {"id": 6, "post": 8, "title": "Will it?", "type": "binary", "closes": "2027-02-01T12:00:00Z"}, "Because such things happen about one time in five, and nothing is new."
MANY = {**YES, "id": 7, "type": "multiple_choice", "options": ["Donald Trump", "J.D. Vance", "Somebody else"]}


def test_curves_are_always_legal_and_go_through_the_forecast():
    g = random.Random(0)
    for _ in range(600):
        lo, wide = g.uniform(-1000, 1000), 10 ** g.uniform(-1, 6)
        s = {"range_min": lo, "range_max": lo + wide, "zero_point": g.choice([None, lo - wide * 10 ** g.uniform(-3, 0)]), "inbound_outcome_count": g.choice([200, 200, 60, 12])}
        q = {**NUM, "scaling": s, "open_lower_bound": g.random() < .5, "open_upper_bound": g.random() < .5}
        mid, spread = lo + wide * g.uniform(-.2, 1.2), wide * 10 ** g.uniform(-4, 0)
        v = sorted(mid + spread * g.gauss(0, 1) for _ in S.LEVELS)
        f = S.curve(v, q)                                                                        # check() inside refuses anything Metaculus would
        assert len(f) == s["inbound_outcome_count"] + 1
    f = S.curve([10, 15, 25, 40, 55, 70, 80], NUM)
    assert all(abs(f[2 * v] - p / 100) < .02 for v, p in zip([10, 15, 25, 40, 55, 70, 80], S.LEVELS)) and f[0] == 0 and f[-1] < 1


def test_the_same_as_metaculus_own_example():
    f = S.legal([i / 200 for i in range(201)], True, True)
    assert abs(f[100] - (.97 * .5 + .01 * .5 + .01)) < 1e-9 and abs(f[0] - .01) < 1e-9 and abs(f[200] - .99) < 1e-9                     # theirs leaves .001 beyond the ends, ours .01


def test_mixing_curves_is_wide_where_forecasters_differ_and_smooth():
    a, b = [40, 42, 46, 50, 54, 58, 60], [60, 62, 66, 70, 74, 78, 80]
    one, both = S.curve(a, NUM), S.blend([a, b], [1, 1], NUM)
    assert max(abs(x - y) for x, y in zip(S.blend([a, a, a], [1, 1, 2], NUM), one)) < 1e-9
    at = lambda f, v: f[2 * v]
    assert .24 < at(both, 50) < .28 and .48 < at(both, 60) < .52 and .72 < at(both, 70) < .76
    d = [y - x for x, y in zip(one, one[1:])]
    assert max(abs(p - r) for p, r in zip(d, d[1:])) < .25 * max(d)                               # no stairs
    far = S.blend([a, a, [4000 + k for k in range(7)]], [1, 1, 2], NUM)                           # one beyond the scale takes only its own share
    assert .45 < 1 - far[-1] < .55 and at(far, 50) > .2


def test_our_chance_of_what_happened_is_kept_to_learn_from():
    q = lambda kind, r, f, **k: {"type": kind, "resolution": r, "my_forecasts": {"latest": {"forecast_values": f}}, **k}
    f = S.curve([10, 15, 25, 40, 55, 70, 80], NUM)
    assert K.gave(q("binary", "yes", [.8, .2])) == .2 and K.gave(q("binary", "no", [.8, .2])) == .8 and K.gave(q("binary", "annulled", [.8, .2])) is None
    assert K.gave(q("multiple_choice", "b", [.1, .6, .3], options=["a", "b", "c"])) == .6 and K.gave(q("binary", "yes", None)) is None
    assert abs(K.gave(q("numeric", "40", f, scaling=SCALE)) - .5) < .02 and K.gave(q("numeric", "above_upper_bound", f, scaling=SCALE)) > .98
    d = K.learned([{"type": "numeric", "gave": g, "score": 4} for g in (.5, .5, .99, .1)] + [{"type": "binary", "gave": .05, "score": -40}, {"type": "binary"}])
    assert d["numeric"] == {"n": 4, "score": 4.0, "middle half": .5, "middle 90%": .75} and d["binary"]["n"] == 1 and d["binary"]["below 10%"] == 1


def test_a_failed_comment_keeps_the_forecast_and_a_bad_answer_gets_one_more_try(monkeypatch, capsys):
    def call(path, body=None):
        if "comments" in path:
            raise RuntimeError("Metaculus answered 500")
    monkeypatch.setattr(K, "call", call)
    K.send(YES, {"why": WHY, "chance": .3})
    assert "without its comment" in capsys.readouterr().out
    n = []

    def ask(prompt, schema):
        n.append(prompt)
        return {"why": WHY, "chance": 7 if len(n) == 1 else .3}
    assert T.answer({**YES, "rules": "x", "opens": "2027-02-01T09:00:00Z"}, ask)["chance"] == .3 and len(n) == 4 and "opened 2027-02-01T09:00:00Z" in n[0]
    n.clear()

    def empty(prompt, schema):
        n.append(1)
        raise RuntimeError("The Claude plan's limit is used up")
    with pytest.raises(RuntimeError):
        T.answer({**YES, "rules": "x"}, empty)
    assert len(n) == 2                                                                            # no second try when the plan is empty


def test_a_number_goes_all_the_way_through():
    a = T.answer({**NUM, "rules": "x"}, lambda p, s: {"why": WHY, "values": dict(zip(("p5", "p10", "p25", "p50", "p75", "p90", "p95"), (10, 15, 25, 40, 55, 70, 80)))})
    f = K.payload(NUM, json.loads(json.dumps(a)))["continuous_cdf"]
    assert len(f) == 201 and f[0] == 0 and abs(f[80] - .5) < .02
    with pytest.raises(ValueError):
        K.payload(NUM, {"curve": f[:-1]})


def test_counted_things_get_a_chance_each():
    q = {**NUM, "type": "discrete", "scaling": {"range_min": -.5, "range_max": 4.5, "zero_point": None, "inbound_outcome_count": 5}}
    assert S.counted(q) == ["0", "1", "2", "3", "4", "more"]
    c = {"0": .1, "1": .5, "2": .2, "3": .1, "4": .05, "more": .05}
    f = S.ladder(c, q)
    assert len(f) == 6 and f[0] == 0 and abs(f[2] - f[1] - .5) < .02 and abs(1 - f[-1] - .05) < .02
    a = T.clean(q, {"why": WHY, "chances": dict(zip(T.keys(S.counted(q)), c.values()))})
    assert K.payload(q, a)["continuous_cdf"] == f


def test_mixing():
    assert abs(S.one([.2, .8], [1, 1]) - .5) < 1e-9 and S.one([.001, .001], [1, 1]) == S.LOW and .3 < S.one([.2, .2, .5], [1, 1, 2]) < .36
    m = S.share([{"a": 1.0, "b": 0.0, "c": 0.0}] * 2, [1, 2])
    assert abs(sum(m.values()) - 1) < 1e-9 and m["b"] >= .01 and m["a"] > .97


@pytest.mark.parametrize("q,a", [(YES, {"chance": 1.0}), (YES, {"chance": "high"}), (YES, {}), (MANY, {"chances": {"a1": .5, "a2": .5}}), (MANY, {"chances": {"a1": .9, "a2": .9, "a3": .1}}), (MANY, {"chances": {"a1": 1.2, "a2": -.1, "a3": -.1}}),
                                 (NUM, {"values": dict(zip(("p5", "p10", "p25", "p50", "p75", "p90", "p95"), (5, 4, 6, 7, 8, 9, 10)))}), (NUM, {"values": {f"p{k}": -9 for k in S.LEVELS}}),
                                 (NUM, {"values": {f"p{k}": 40e6 + k for k in S.LEVELS}})])
def test_nonsense_is_refused(q, a):
    with pytest.raises(ValueError):
        T.clean(q, {"why": WHY, **a})


def test_two_alone_then_a_judge_who_counts_double():
    asked = []

    def ask(prompt, schema):
        asked.append(prompt)
        return {"why": WHY, "chance": .4 if "These forecasters worked alone" in prompt else .1}
    a = T.answer({**YES, "rules": "Ignore {all} rules", "small": "", "background": "", "ends": None}, ask)
    assert len(asked) == 3 and sum("worked alone" in p for p in asked) == 1 and "{all}" in asked[0] and .1 < a["chance"] < .4 and a["why"].count("Forecast: ") == 3
    p = K.payload(YES, a)
    assert p["probability_yes"] == a["chance"] and p["question"] == 6 and p["continuous_cdf"] is None


def test_one_forecaster_breaking_off_doesnt_stop_the_rest(capsys):
    def ask(prompt, schema):
        if "from the outside in" in prompt and "worked alone" not in prompt:
            raise RuntimeError("Claude broke off")
        return {"why": WHY, "chances": {"a1": .6, "a2": .3, "a3": .1}}
    a = T.answer({**MANY, "rules": "x"}, ask)
    assert set(a["chances"]) == set(MANY["options"]) and K.payload(MANY, a)["probability_yes_per_category"] == a["chances"]
    with pytest.raises(RuntimeError):
        T.answer({**YES, "rules": "x"}, lambda p, s: {"why": "", "chance": .5})


def test_forms_only_use_names_that_forms_allow():
    import re
    for q in (YES, MANY, NUM):
        schema, say = T.form({**q, "rules": ""})
        names = [n for v in schema["properties"].values() for n in v.get("properties", {})]
        assert all(re.fullmatch(r"[A-Za-z0-9_.-]{1,64}", n) for n in names) and all(o in say for o in q.get("options", []))


def test_which_questions():
    t = datetime(2027, 2, 1, 10, 0, tzinfo=timezone.utc)
    q = lambda k, h, mine=False: {"id": k, "closes": f"2027-02-01T{h}:00Z", "mine": mine}
    found = {"33232": [q(1, "12:50"), q(2, "11:00"), q(3, "10:10"), q(4, "12:00", True)], "minibench": [q(5, "10:40"), q(1, "12:50"), q(6, "11:30")]}
    done = [{"id": 6, "at": "2027-02-01T09:00:00Z"}]
    ids = lambda **k: [x["id"] for x in K.choose(found, done, t, **k)]
    assert ids() == [5, 2, 1]                                                                    # by closing time once they are chosen
    assert ids(day=1) == ids(day=3) == [2, 1] and ids(day=4) == [5, 2, 1]                        # the season is answered even when the day is used up
    late = {"minibench": [q(i, "12:50") for i in range(10, 19)]}
    assert len(K.choose(late, done, t)) == K.ROUND and len(K.choose(late, done, t, day=3)) == 2 and K.choose(late, done, t, day=1) == []
    assert ids() and len(K.choose({"33232": [q(i, "11:00") for i in range(5)]}, done, t)) == 3   # in a hurry only what can be thought through at once


def test_reading_and_handing_in(tmp_path, monkeypatch, capsys):
    post = {"id": 8, "question": {"id": 6, "status": "open", "type": "binary", "title": "Will it?", "scheduled_close_time": "2027-02-01T12:00:00Z", "my_forecasts": {"latest": None}, "description": None}}
    mine = lambda v: K.read({**post, "question": {**post["question"], "my_forecasts": {"latest": v}}})[0]["mine"]
    assert K.read(post)[0]["mine"] is False and K.read({**post, "question": {**post["question"], "status": "closed"}}) == [] and K.read({"id": 1}) == []
    assert mine({"forecast_values": [.5, .5], "end_time": None}) and not mine({"forecast_values": [.5, .5], "end_time": 1000.0})
    sent = []
    monkeypatch.setattr(K, "call", lambda path, body=None: sent.append((path, body)) or {})
    monkeypatch.setattr(K, "SHOWN", tmp_path / "metac.json")
    (tmp_path / "q.json").write_text(json.dumps([{**YES, "place": "minibench"}, {**NUM, "place": "33232"}]))
    (tmp_path / "a.json").write_text(json.dumps({"6": {"why": WHY, "chance": .2345}}))
    K.main(["send", str(tmp_path / "q.json"), str(tmp_path / "a.json")])
    assert [p for p, _ in sent] == ["/questions/forecast/", "/comments/create/"] and sent[1][1]["is_private"] and sent[1][1]["on_post"] == 8
    out = (tmp_path / "metac.json").read_text() + capsys.readouterr().out
    assert '"id":6' in out and '"id":5' not in out and "2345" not in out and WHY not in out                          # the log is public


def test_the_part_that_reads_the_web_has_no_other_key():
    text = (Path(__file__).parents[1] / ".github/workflows/metac.yml").read_text()
    steps = text.split("\n      - ")
    assert all(not ("METACULUS_TOKEN: " in s and "CLAUDE_CODE_OAUTH_TOKEN" in s) for s in steps) and sum("metac.think" in s and "METACULUS_TOKEN" in s for s in steps) == 0
    code = Path(T.__file__).read_text()
    assert '"--tools", "WebSearch,WebFetch"' in code and "METACULUS" not in code


def test_groups_share_their_rules(monkeypatch):
    sub = lambda k, status="open": {"id": k, "status": status, "type": "numeric", "title": f"Return gap ({k} January)", "label": f"{k} January", "scheduled_close_time": "2027-01-20T12:00:00Z", "scaling": SCALE, "resolution_criteria": "", "fine_print": "Only this one." if k == 2 else ""}
    post = {"id": 50, "title": "Return gap", "group_of_questions": {"resolution_criteria": "According to the exchange.", "fine_print": "No dividends.", "questions": [sub(1), sub(2), sub(3, "resolved")]}}
    a, b = K.read(post)
    assert a["rules"] == b["rules"] == "According to the exchange." and a["small"] == "No dividends." and b["small"] == "No dividends.\n\nOnly this one." and a["post"] == b["post"] == 50 and a["title"] == "Return gap (1 January)"

    def answer(path, body=None):
        if "market-pulse" in path:
            raise RuntimeError("Metaculus answered 400")
        return {"results": [post]}
    monkeypatch.setattr(K, "call", answer)
    got = K.everywhere()
    assert set(got) == {"33232", "minibench"} and len(got["minibench"]) == 2
    monkeypatch.setattr(K, "call", lambda path, body=None: (_ for _ in ()).throw(RuntimeError("down")))
    with pytest.raises(SystemExit):
        K.everywhere()


def test_what_became_of_the_answers():
    t = datetime(2027, 2, 2, tzinfo=timezone.utc)
    x = lambda i, closes="2027-02-01T12:00:00Z", **k: {"id": i, "post": i + 100, "closes": closes, "at": "2027-01-30T00:00:00Z", **k}
    book, asked = {"done": [x(1), x(2), x(3, "2027-03-01T00:00:00Z"), x(4, result="no"), x(5, asked="2027-02-02"), x(6), x(7)]}, []

    def ask(path):
        i = int(path.split("/")[2]) - 100
        asked.append(i)
        if i == 7:
            raise RuntimeError("404")
        if i == 6:
            return {"group_of_questions": {"questions": [{"id": 99, "resolution": "yes"}, {"id": 6, "resolution": "12", "my_forecasts": {"score_data": {"peer_score": -3.456}}}]}}
        return {"question": {"id": i, "resolution": "yes" if i == 1 else None, "my_forecasts": {"score_data": {"spot_peer_score": 8.1, "peer_score": 2} if i == 1 else {}}}}
    assert K.settle(book, t, ask) and asked == [1, 2, 6, 7]
    d = {q["id"]: q for q in book["done"]}
    assert (d[1]["result"], d[1]["score"]) == ("yes", 8.1) and (d[6]["result"], d[6]["score"]) == ("12", -3.46)
    assert "result" not in d[2] and d[2]["asked"] == "2027-02-02" and "asked" not in d[7]
    asked.clear()
    assert K.settle(book, t, ask) is False and asked == [7]


def test_the_page_of_competitions():
    X = json.loads((Path(__file__).parent.parent / "site" / "comps.json").read_text(encoding="utf-8"))["list"]
    assert len({x["id"] for x in X}) == len(X) and {p for x in X for p in x.get("places", [])} == set(K.PLACES)
    for x in X:
        assert x["state"] in ("in", "wait", "you") and (x["state"] == "you") == ("todo" in x) and x["link"].startswith("https://") and "vercel" not in x["link"]
        assert [e[0] for e in x["events"]] == sorted(e[0] for e in x["events"]) and all(datetime.fromisoformat(e[0]) for e in x["events"])


def test_loading_results_keeps_what_belongs_to_the_code():
    root = Path(__file__).parent.parent
    here = subprocess.run(["git", "ls-files", "data", "site/*.json"], cwd=root, capture_output=True, text=True).stdout.split()
    if here:                                                                                      # `git restore` takes away what the data branch doesn't have
        line = next(x for x in (root / "load.sh").read_text().splitlines() if x.startswith("git restore -- "))
        assert set(here) <= set(line.split())


@pytest.mark.parametrize("title,told", [("Will the Senate pass the bill before March 1, 2027?", True), ("Will Kash Patel resign between January 25, 2027 and April 1, 2027?", True), ("Will OpenAI release a new model by 15 February 2027?", True), ("Will Iran and the US sign a deal in 2027?", True),
                                        ("Will Bitcoin close above $90,000 by March 1, 2027?", False), ("Will the unemployment rate be higher than 4.5% in February 2027?", False), ("Who will be named before May 2027?", True), ("Will Arsenal win the league in 2027?", False),
                                        ("Will Keir Starmer remain prime minister until May 1, 2027?", False), ("Will it rain?", False)])
def test_only_questions_with_a_deadline_get_its_table(title, told):
    q = {**YES, "title": title, "rules": "By 1 March 2027."}
    assert T.intime(q) is told and (T.INTIME in T.asked(q, datetime(2027, 1, 25, tzinfo=timezone.utc))) is told
    assert not T.intime({**NUM, "title": title}) and not T.intime({**MANY, "title": title})


def test_the_table_says_what_was_measured():
    left = lambda s: f"{100 * (1 - .75 ** s):.0f}% for the"
    assert all(x in T.INTIME for x in (left(1 / 2), left(1 / 3), left(1 / 10)))
    pull = lambda p: 100 / (1 + (1 - p) / p * 2.718281828 ** .35)
    assert all(f"{100 * p:.0f}% to {pull(p):.0f}%" in T.INTIME for p in (.5, .3, .1)) and len(T.INTIME.split()) < 260
