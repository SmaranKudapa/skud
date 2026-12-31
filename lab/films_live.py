"""Paper bets on film scores a week before they count, on films nobody knows the score of yet. Nothing is ever bought.

Written down on 31 December 2026, before the first bet. Nothing below may be changed after seeing a result.

Question      "Will this film have a Tomatometer above 70?", asked on Kalshi in steps. The number at 10:00 in New York on the Monday after the opening weekend counts.
Why           reviews.py bet "no" on one middle step a film, a week ahead: 11.2 cents a bet ahead on 109 bets, 0.6% likely to be luck where 0.3% was needed. Its films are used up, so only new ones can say more.
              On the films of 2024 (exploring, the same old films, so no proof): a week before, prices expected 2.0 points more than came (standard error 1.4, 51 films), four days before 0.5 (0.8), after that nothing. If there is a mistake, it is gone by Thursday.
Why it might  The first critics are often invited or keen, and Kalshi's own newsletter (May 2024) quotes traders who say that early reviews lean to the good side.
Why it might not  They know it, then. 51 films prove nothing, and reviews.py made only 4.5 cents on the films of 2026.
Moment        The Monday before, from 17:00 UTC, for questions that end on the Monday after. Looked at once. What is wanted and at what price is fixed then, and can be filled for 24 hours, as in the test. If the first look comes later than 20:00 UTC, the film is left out.
Bets          ladder   "No" on EVERY step whose last price in the 48 hours before was 10 to 90 cents. The one that decides. Its steps stand and fall together, so a film counts once, with the average of its steps.
              one      Exactly the rule of reviews.py: "no" on one step at 50 to 90 cents, the one closest to 70, the first by name if two are. For comparison only.
              Limit: 5 cents worse than the last price. Filled only if 20 questions are really on offer within it. Held to the end.
Chances       In 2024 the gain of a film swung by 34 cents with the ladder and by 49 with one step, so the ladder needs half as many films. If the truth is 5 cents, about half of what 2024 showed, a check at 5% finds it 43% of the time after 100 films, and 77% if it is 8 cents.
              With one step it is 27% and 50%. The range of 10 to 90 was taken because it swings least, after looking at three ranges on 2024. About 90 films a year can be expected.
Verdict       Once, when 100 films of the ladder are settled (about the end of January 2028), on the first 100 by the day they were written down: ahead after fees, ahead at double fees plus a cent, and at most a 5% chance of luck counted by film. Nothing before that is a result. The doubter's
              money of proof.py may be looked at every day, and it gets one bet a film.
              Passing would make it believable, not proven. Failing ends the idea for good: no third version.
Private       Prices and single bets stay encrypted, as in club.py. Only totals are shown, from 5 films on.

    python -m lab.films_live      safe to run as often as you like. Needed on Mondays from 17:00 UTC, and again until Tuesday 17:00.
"""
import json
import math
from datetime import datetime, timezone

import pandas as pd

from skud import checks
from skud.store import ROOT, now

from . import bets as B, club, later, live, reviews as R
from .proof import proof

LEDGER, SHOWN = ROOT / "data" / "films.bin", ROOT / "site" / "films.json"
ARMS = {"ladder": "Film scores a week early, every step", "one": "Film scores a week early, one step"}
LOW, HIGH, FEW, ENOUGH, HOUR, LATE = .10, .90, 5, 100, 17, 20
DAY = pd.Timedelta(days=1)


def monday(t):
    """The decision this moment belongs to: Monday 17:00 UTC, for 24 hours. None at any other time."""
    t = pd.Timestamp(t)
    m = (t - pd.Timedelta(hours=HOUR)).normalize() + pd.Timedelta(hours=HOUR)
    return m if m.day_of_week == 0 else None


def due(ms, at):
    """Open steps of films that end on the Monday after `at`. A film whose steps end on different days isn't touched."""
    d = pd.DataFrame([{"ticker": m["ticker"], "event": m["event_ticker"], "opened": pd.Timestamp(m["open_time"]), "closing": pd.Timestamp(m["close_time"])} for m in ms], columns=["ticker", "event", "opened", "closing"])
    if d.empty:
        return d
    same = d.groupby("event").closing.transform("nunique") == 1
    return d[same & (d.closing.dt.normalize() == at.normalize() + 7 * DAY) & (d.opened < at)]


def last(ticker, at):
    """What somebody last paid for yes in the 48 hours before the decision."""
    t = later.pages(f"markets/trades?ticker={ticker}&min_ts={int((at - 2 * DAY).timestamp())}&max_ts={int(at.timestamp())}", "trades")
    t = [x for x in t if at - 2 * DAY <= pd.Timestamp(x["created_time"]) < at]
    return float(max(t, key=lambda x: pd.Timestamp(x["created_time"]))["yes_price_dollars"]) if t else None


def wants(d):
    """d: ticker, event, seen. Always no."""
    d = d.dropna(subset=["seen"]).assign(side="no", limit=lambda x: 1 - x.seen + R.WORSE)
    ladder = d[(d.seen >= LOW - 1e-9) & (d.seen <= HIGH + 1e-9)].assign(arm="ladder")
    one = d[(d.seen >= R.LOW - 1e-9) & (d.seen <= R.HIGH + 1e-9)].assign(arm="one", far=lambda x: (x.seen - R.MIDDLE).abs().round(6)).sort_values(["far", "ticker"]).drop_duplicates("event")
    return pd.concat([ladder, one])[["arm", "ticker", "event", "side", "limit", "seen"]]


def look(book, t):
    """The one look of the week."""
    at = monday(t)
    if at is None or str(at) in book["looks"] or pd.Timestamp(t) >= at.normalize() + pd.Timedelta(hours=LATE):
        return
    d = due(club.questions("KXRT"), at)
    d = d.assign(seen=[last(k, at) for k in d.ticker])
    w = wants(d.astype({"seen": float})) if len(d) else pd.DataFrame()
    book["bets"] += [{"arm": x.arm, "ticker": x.ticker, "event": x.event, "side": x.side, "limit": round(x.limit, 4), "seen": round(x.seen, 4), "at": str(at), "paid": None} for x in w.itertuples()]
    book["looks"].append(str(at))
    print(d.event.nunique() if len(d) else 0, "films a week before their score counts,", len(w), "steps wanted", flush=True)


def fill(book, t):
    tables = {}
    for b in book["bets"]:
        if b["paid"] is None and pd.Timestamp(b["at"]) <= pd.Timestamp(t) < pd.Timestamp(b["at"]) + DAY:
            try:
                p = live.cost([{"price": q, "size": n} for q, n in tables.setdefault(b["ticker"], club.table(b["ticker"]))[b["side"]]])
            except Exception as e:                                                                 # one question's trouble must not stop the others
                print("offers:", type(e).__name__)
                continue
            if p is not None and p <= b["limit"] + 1e-9:
                b |= {"paid": round(p, 4), "written": now()}


def settle(book):
    for b in book["bets"]:
        if b["paid"] is not None and b.get("won") is None and (r := club.result(b["ticker"])) in ("yes", "no"):
            b["won"] = int(r == b["side"])


def films(book, arm):
    """One row a film whose bought steps are all settled, oldest first."""
    d = pd.DataFrame([b for b in book["bets"] if b["arm"] == arm and b["paid"] is not None])
    if d.empty:
        return pd.DataFrame(columns=["at", "gain", "worse", "cost", "won"])
    d = d.assign(won=pd.to_numeric(d["won"] if "won" in d else None), fee=B.fee(d.paid), at=pd.to_datetime(d["at"], utc=True))
    d = d.assign(gain=d.won - d.paid - d.fee, worse=d.won - d.paid - 2 * d.fee - .01, cost=d.paid + d.fee)
    d = d[d.groupby("event").won.transform(lambda x: x.notna().all())]
    return d.groupby("event").agg(at=("at", "min"), gain=("gain", "mean"), worse=("worse", "mean"), cost=("cost", "mean"), won=("won", "mean")).reset_index().sort_values(["at", "event"])


def verdict(f):
    """Read once, on the first 100 films."""
    if len(f) < ENOUGH:
        return None
    f = f.head(ENOUGH)
    luck = checks.tail(float(f.gain.mean() / f.gain.std() * math.sqrt(len(f))))
    return {"films": len(f), "ahead": round(float(f.gain.mean()), 4), "luck": round(luck, 4), "ok": bool(f.gain.mean() > 0 and f.worse.mean() > 0 and luck <= .05)}


def totals(book):
    out = []
    for a, name in ARMS.items():
        f, mine = films(book, a), {b["event"] for b in book["bets"] if b["arm"] == a and b["paid"] is not None}
        show = len(f) >= FEW
        out.append({"id": f"films-{a}", "name": name, "bets": len(mine), "done": len(f), "won": round(float(f.won.sum()), 1) if show else None, "gain": round(float(f.gain.mean()), 4) if show else None,
                    "proof": proof((str(x["at"])[:10], x.cost, x.won) for _, x in f.iterrows()) if show else None, "verdict": verdict(f) if a == "ladder" else None})
    return {"at": now(), "since": "2027-01-04", "unit": "films", "ideas": out}


def main(t=None):
    t = t or datetime.now(timezone.utc)
    book = json.loads(club.box().decrypt(LEDGER.read_bytes())) if LEDGER.exists() else {"looks": [], "bets": []}
    settle(book)
    look(book, t)
    fill(book, t)
    LEDGER.write_bytes(club.box().encrypt(json.dumps(book).encode()))
    SHOWN.write_text(json.dumps(totals(book), separators=(",", ":"), ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
