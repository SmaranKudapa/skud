"""Film scores: the look on Monday, a film counts once, nothing twice, nothing shown. And reading a score off an article."""
import json
from datetime import datetime, timezone

import pandas as pd

from lab import film_scores as S, films_live as F

NOW = datetime(2027, 1, 4, 17, 5, tzinfo=timezone.utc)                                          # a Monday
SEEN = {"40": .96, "60": .88, "70": .66, "80": .45, "90": .15}


def steps(film, close="2027-01-11T15:00:00Z", opened="2026-12-20T00:00:00Z"):
    return [{"ticker": f"KXRT-{film}-{k}", "event_ticker": f"KXRT-{film}", "open_time": opened, "close_time": close} for k in SEEN]


def trades(after):
    """A price before the look, an older one, and one after it that nobody could know."""
    return lambda path, key: [{"created_time": t, "yes_price_dollars": p} for t, p in (("2027-01-04T16:00:00Z", str(SEEN[path.split("ticker=")[1].split("&")[0][-2:]])), ("2027-01-03T10:00:00Z", "0.50"), ("2027-01-04T17:03:00Z", str(after)))]


def setup(monkeypatch, tmp_path, after=.5):
    monkeypatch.setenv("TIINGO_KEY", "x")
    for n in ("LEDGER", "SHOWN"):
        monkeypatch.setattr(F, n, tmp_path / n)
    monkeypatch.setattr(F.club, "questions", lambda s: steps("AAA") + steps("LATER", "2027-01-18T15:00:00Z") + steps("SOON", "2027-01-08T15:00:00Z") + steps("NEW", opened="2027-01-04T17:01:00Z"))
    monkeypatch.setattr(F.later, "pages", trades(after))
    monkeypatch.setattr(F.club, "table", lambda t: {"yes": [(.99, 50.0)], "no": [(round(1 - SEEN[t[-2:]] + (.09 if t.endswith("90") else .02), 2), 50.0)]})
    monkeypatch.setattr(F.club, "result", lambda t: None)


def book():
    return json.loads(F.club.box().decrypt(F.LEDGER.read_bytes()))


def test_one_look_a_week_and_no_future(monkeypatch, tmp_path, capsys):
    got = []
    for after in (.5, .01):
        F.LEDGER.unlink(missing_ok=True)
        setup(monkeypatch, tmp_path, after)
        F.main(NOW); F.main(NOW)
        got.append([(b["arm"], b["ticker"], b["limit"], b["paid"]) for b in book()["bets"]])
    assert got[0] == got[1] == [("ladder", "KXRT-AAA-60", .17, .14), ("ladder", "KXRT-AAA-70", .39, .36), ("ladder", "KXRT-AAA-80", .60, .57), ("ladder", "KXRT-AAA-90", .90, None), ("one", "KXRT-AAA-70", .39, .36)]
    monkeypatch.setattr(F.club, "table", lambda t: {"yes": [], "no": [(.10, 50.0)]})
    F.main(datetime(2027, 1, 5, 18, 0, tzinfo=timezone.utc))
    assert book()["bets"][3]["paid"] is None                                                       # a day later it is too late
    shown = F.SHOWN.read_text() + capsys.readouterr().out
    assert "AAA" not in shown and "0.36" not in shown and [x["bets"] for x in json.loads(F.SHOWN.read_text())["ideas"]] == [1, 1]


def test_no_look_on_other_days_or_too_late():
    b = {"looks": [], "bets": []}
    for t in ("2027-01-05 17:30", "2027-01-04 16:59", "2027-01-04 20:00", "2027-01-05 09:00"):
        F.look(b, pd.Timestamp(t, tz="UTC"))                                                       # would ask Kalshi if it looked
    assert b == {"looks": [], "bets": []}


def test_a_film_counts_once_and_the_verdict_waits_for_a_hundred():
    def made(n):
        return {"looks": [], "bets": [{"arm": "ladder", "ticker": f"F{k:03}-{s}", "event": f"F{k:03}", "side": "no", "paid": .4, "at": f"{pd.Timestamp('2027-01-04 17:00', tz='UTC') + pd.Timedelta(days=7 * k)}", "won": int(k % 3 > 0)} for k in range(n) for s in range(4)]}
    f = F.films(made(99), "ladder")
    assert len(f) == 99 and F.verdict(f) is None and abs(f.gain.mean() - (2 / 3 - .4 - F.B.fee(.4))) < 1e-9
    b = made(130)
    b["bets"][0].pop("won")                                                                        # one step still open: the film waits
    f = F.films(b, "ladder")
    v = F.verdict(f)
    assert len(f) == 129 and "F000" not in set(f.event) and v["films"] == 100 and v["ok"]
    assert F.films({"bets": []}, "ladder").empty and F.totals({"bets": []})["ideas"][0]["gain"] is None


def test_reading_a_score():
    assert S.score("On the [[review aggregator]] website [[Rotten Tomatoes]], 15% of 158 critics' reviews are positive, with an average rating of 4/10.<ref>x 99% of 12 critics</ref> [[Metacritic]] gave it 35 out of 100, based on 40 critics.") == (15, 158)
    assert S.score("{{RT prose|85|7.2|1,020|Good.|ref=yes}}") == (85, 1020) and S.score("{{Rotten Tomatoes prose|85|7.2|220|Good.}}") == (85, 220)
    assert S.score("On Rotten Tomatoes, the film holds an approval rating of 72% based on 95 reviews, with an average rating of 6.5/10.") == (72, 95)
    assert S.score("Metacritic says 60% of 30 critics liked it.") is None and S.score("") is None
    box = "{{Infobox film\n| released = {{Film date|2024|12|11|[[Paris]]|2024|12|13|United States}}\n| runtime = 127 minutes}}"
    assert S.friday(box) == pd.Timestamp("2024-12-13", tz="UTC") and S.friday(box.replace("|13|", "|12|")) is None and S.friday("nothing") is None


def test_moves_count_only_films_with_both(monkeypatch):
    d = pd.DataFrame({"title": list("abcd"), "day": pd.to_datetime(["2024-12-13"] * 4, utc=True), "monday": [(90, 20), (80, 3), None, (70, 50)], "thursday": [None] * 4, "end": [(84, 150), (80, 100), (50, 90), (70, 45)]})
    assert S.moves(d, "monday").change.tolist() == [-6] and S.moves(d, "thursday").empty
    m = S.moments(pd.Timestamp("2024-12-13", tz="UTC"))
    assert m["monday"].day_of_week == 0 and m["monday"].hour == 17 and m["end"] > m["thursday"]
