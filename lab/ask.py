"""Picks a few open questions a day for the forecaster, and writes down what it answers.

Why     The best result reported for a program betting on Kalshi (arXiv 2607.06166, 2026) came from writing its own chance down first and only then looking at the price. Six other AI models, trading freely, lost 16 to 31% (arXiv 2604.07355).
        People who live from this say the same: read the rules, work out the chance, and only then see what the crowd says. So the forecaster never sees a price. It is told only that the crowd isn't sure.
Which   Twelve a day, drawn by lot. Up to eight of them are about economics, companies, transport and science, because Predict Bench (Time Seventeen, 2026) finds machines good at numbers that somebody publishes, and the crowd far ahead on
        wars and policy. The rest come from politics, entertainment, health and the world. No sports, weather, prices of stocks or coins, or what somebody will say.
        Ending in 2 to 30 days, asked at a price from 10 to 90 cents with at most 10 cents between buyer and seller, and one per kind of question.
Then    club.py bets on paper against the crowd, and keeps score of who was closer, the forecaster or the price.

python -m lab.ask                       on GitHub: today's questions, in site/ask.json, without prices
python -m lab.ask write < answers.json  the forecaster: [{"ticker": ..., "chance": .35, "why": "one sentence"}]
"""
import json
import random
import sys
from datetime import datetime, timedelta, timezone

from skud.store import ROOT

ASK, SAID = ROOT / "site" / "ask.json", ROOT / "data" / "forecasts.json"
SUBJECTS = {"Politics", "Economics", "Entertainment", "Companies", "Science and Technology", "Health", "Transportation", "World", "AI", "Business", "Social"}
NUMBERS, MANY, MOST = {"Economics", "Companies", "Transportation", "Science and Technology"}, 12, 8


def fits(m, now):
    try:
        lo, hi = float(m["yes_bid_dollars"]), float(m["yes_ask_dollars"])
    except (KeyError, TypeError, ValueError):
        return False
    ends = m.get("expected_expiration_time") or m["close_time"]
    return .10 <= lo and hi <= .90 and hi - lo <= .10 and (now + timedelta(days=2)).isoformat() < ends < (now + timedelta(days=30)).isoformat()


def pick(events, old, now):
    """old: tickers already asked about. Never says anything about the price."""
    lot, kinds, out = random.Random(now.strftime("%Y-%m-%d")), set(), []
    events = sorted((e for e in events if e.get("category") in SUBJECTS and "MENTION" not in e["series_ticker"]), key=lambda e: e["event_ticker"])
    lot.shuffle(events)
    events.sort(key=lambda e: e["category"] not in NUMBERS)                                     # keeps the order drawn within each half
    for e in events:
        ms = sorted((m for m in e.get("markets", []) if fits(m, now) and m["ticker"] not in old), key=lambda m: m["ticker"])
        if ms and e["series_ticker"] not in kinds and len(out) < (MOST if e["category"] in NUMBERS else MANY):
            m = lot.choice(ms)
            kinds.add(e["series_ticker"])
            out.append({"ticker": m["ticker"], "question": e["title"], "answer": m.get("yes_sub_title"), "rules": (m.get("rules_primary") or "")[:1500], "more": (m.get("rules_secondary") or "")[:1500],
                        "ends": m.get("expected_expiration_time") or m["close_time"], "subject": e["category"]})
    return out


def said():
    return json.loads(SAID.read_text(encoding="utf-8")) if SAID.exists() else []


def write(answers, now):
    book, asked = said(), {q["ticker"] for q in json.loads(ASK.read_text(encoding="utf-8"))["questions"]}
    for a in answers:
        p = float(a["chance"])
        if a["ticker"] not in asked or not .01 <= p <= .99:
            raise SystemExit(f"{a['ticker']}: not one of today's questions, or no chance between .01 and .99")
        if a["ticker"] not in {b["ticker"] for b in book}:                                     # the first answer stands
            book.append({"ticker": a["ticker"], "chance": p, "why": str(a.get("why", ""))[:300], "written": now.isoformat(timespec="seconds")})
    SAID.write_text(json.dumps(book, indent=0, ensure_ascii=False), encoding="utf-8")
    print(len(book), "forecasts written down so far")


def main(now=None):
    now = now or datetime.now(timezone.utc)
    if sys.argv[1:] == ["write"]:                                                              # needs no packages, so it comes before the import
        return write(json.load(sys.stdin), now)
    from .club import ask
    last = json.loads(ASK.read_text(encoding="utf-8")) if ASK.exists() else {"at": ""}
    if last["at"][:10] == now.strftime("%Y-%m-%d"):
        return print("already asked today")
    events, cursor = [], ""
    while True:
        d = ask(f"events?status=open&with_nested_markets=true&limit=200&cursor={cursor}")
        events, cursor = events + d["events"], d.get("cursor")
        if not cursor:
            break
    q = pick(events, {b["ticker"] for b in said()} | {x["ticker"] for x in last.get("questions", [])}, now)
    ASK.write_text(json.dumps({"at": now.isoformat(timespec="seconds"), "questions": q}, indent=0, ensure_ascii=False), encoding="utf-8")
    print(len(events), "open questions looked at,", len(q), "picked")


if __name__ == "__main__":
    main()
