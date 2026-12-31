"""Paper bets on what people will say, on questions nobody knows the answer to yet. Nothing is ever bought.

Started on 30 December 2026. saidbefore_again.py passed every check: 3.0 cents a bet ahead on 4,167 bets from November 2025 to December 2026. But in half of those months the price alone, with its usual mistakes straightened, did
better than with the history of the word. So both are followed, side by side, each with its own count, and new questions decide.

  history   exactly the rules of saidbefore.py
  price     the same with nothing but the price

Once a day, around 17:00 UTC: every open question about a word that is 7, 4, 3, 2 or 1 days away and was asked about this speaker before. The chance comes from a curve learned on all settled questions (words-curve.json, learned anew
every month). A bet needs 5 cents more than its cost after fees at the last price, and is only made if 20 questions are really on offer at a price that leaves 3. One bet a question for each of the two.
Prices and single bets stay encrypted, as in club.py. Only totals are shown.

    python -m lab.words_live          today's round
    python -m lab.words_live learn    the curve, and hard questions to the old result
"""
import json
import sys
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from skud.store import ROOT, now

from . import bets as B, club, heat, later, live, saidbefore as S
from .proof import proof

CURVE, LEDGER, SHOWN = ROOT / "data" / "words-curve.json", ROOT / "data" / "words.bin", ROOT / "site" / "words.json"
ARMS = {"history": ("What they said last time", S.COLS), "price": ("What they’ll say, from the price alone", ["price"])}
FEW = 5


def series():
    return [s["ticker"] for s in json.loads(heat.get(f"{club.API}/series"))["series"] if "MENTION" in s["ticker"]]


# ---- once a month

def fit(d):
    """{days left: {arm: weights}} from every settled question."""
    out = {}
    for left in S.LOOKS:
        past = d[d.left == left]
        if len(past) >= S.LEAST:
            out[str(left)] = {a: [round(float(w), 6) for w in S.curve(past[cols].to_numpy(float), past.won.to_numpy(float))] for a, (_, cols) in ARMS.items()}
    return out


def gain(b):
    return b.won - b.paid - B.fee(b.paid)


def hard(c, d):
    """Where the old result comes from, and what is left of it if we are slower."""
    was, S.BETS, out = S.BETS, pd.Timestamp("2025-11-01", tz="UTC"), {}
    try:
        for a, (_, cols) in ARMS.items():
            p = S.picks(d, S.chances(d, cols))[["ticker", "event", "at", "side", "limit", "seen", "left"]]
            b = B.fill(c, p).sort_values("at").drop_duplicates("ticker")
            slow = B.fill(c, p.assign(at=p["at"] + pd.Timedelta(hours=6))).sort_values("at").drop_duplicates("ticker")
            cents = lambda g: {str(k): [round(float(v) * 100, 1), int(n)] for k, v, n in zip(g.mean().index, g.mean(), g.size())}
            g = gain(b)
            speech = g.groupby(b.event).sum()
            out[a] = {"all": [round(float(g.mean()) * 100, 1), len(b)], "month": cents(g.groupby(b["at"].dt.strftime("%y-%m"))), "side": cents(g.groupby(b.side)), "price of our side": cents(g.groupby(pd.cut(b.paid, [0, .2, .4, .6, .8, 1]).astype(str))),
                      "about": cents(g.groupby(np.where(b.event.str.contains("EARN"), "companies", "others"))), "without the ten best speeches": round(float((g.sum() - speech.nlargest(10).sum()) / len(b)) * 100, 1),
                      "z by speech": round(float(speech.mean() / speech.std() * len(speech) ** .5), 2), "6 hours later": [round(float(gain(slow).mean()) * 100, 1), len(slow)]}
    finally:
        S.BETS = was
    return out


def learn():
    a, b, ms = later.fetch(series(), S.usable, window=lambda m: (S.moment(m["ticker"], 8), S.moment(m["ticker"]) + pd.Timedelta(hours=12)), start=pd.Timestamp("2025-06-01", tz="UTC"))
    c, was = B.db(), (B.MARKETS, B.HOURS)
    B.MARKETS, B.HOURS = a, b
    try:
        t = S.table(ms)
        d = t.merge(B.last_price(c, t, hours=24), on=["ticker", "at"]).assign(price=lambda x: S.logit(x.seen))
        curve = fit(d)
        for arm, said in hard(c, d).items():
            print(f"::notice::HARD {arm} {json.dumps(said)}")
    finally:
        B.MARKETS, B.HOURS = was
    if len(curve) < len(S.LOOKS):
        raise SystemExit("too few settled questions for a curve")
    CURVE.write_text(json.dumps({"at": now(), "questions": len(ms), "curve": curve}), encoding="utf-8")
    print("::notice::CURVE", json.dumps(curve))


# ---- once a day

def questions(names):
    """What is open, and everything settled that the history needs."""
    today, old = [], []
    for s in names:
        for m in club.questions(s):
            today.append({**m, "result": "no", "open": True})                                         # the result is a stand-in: it closes later than now, so nothing ever reads it
        for p in ("historical/markets?", "markets?status=settled&"):
            old += [m for m in later.pages(f"{p}series_ticker={s}", "markets") if m.get("result") in ("yes", "no")]
    return today, list({m["ticker"]: m for m in old}.values())


def rows(today, old, t):
    """Today's looks, with what is known now and the last price somebody paid in the last 24 hours."""
    day, seen = pd.Timestamp(t.date()), {}
    for m in today:
        when = heat.when(m["ticker"])
        if not pd.isna(when) and (when - day).days in S.LOOKS and float(m.get("volume_24h_fp") or 0) > 0 and float(m.get("last_price_dollars") or 0) > 0:
            seen[m["ticker"]] = float(m["last_price_dollars"])
    ask = [m for m in today if m["ticker"] in seen]
    if not ask:
        return pd.DataFrame()
    keep = ("ticker", "event_ticker", "result", "yes_sub_title", "open_time", "close_time")
    d = S.table([{k: m.get(k) for k in keep} for m in ask] + [{k: m.get(k) for k in keep} for m in old if pd.Timestamp(m["close_time"]) < pd.Timestamp(t)])
    d = d[d.ticker.isin(seen) & (d["at"].dt.tz_convert(None).dt.normalize() == day)] if len(d) else d
    return d.assign(seen=d.ticker.map(seen), price=lambda x: S.logit(x.seen.to_numpy(float))) if len(d) else d


def wants(d, curve, arm):
    chance = pd.Series(np.nan, d.index)
    for left, g in d.groupby("left"):
        w = np.array(curve[str(left)][arm])
        chance[g.index] = 1 / (1 + np.exp(-(w[0] + g[ARMS[arm][1]].to_numpy(float) @ w[1:])))
    return S.picks(d, chance)


def settle(book):
    for b in book["bets"]:
        if b.get("won") is None:
            r = club.result(b["ticker"])
            if r in ("yes", "no"):
                b["won"] = int(r == b["side"])
                b["gain"] = round(b["won"] - b["paid"] - B.fee(b["paid"]), 4)


def speech_day(b):
    """The day of the speech, not of the bet: words of one speech that were bet on three days apart win and lose together, so they must share one stake (31 December 2026, before any bet had settled)."""
    return str(heat.when(b["ticker"]).date())


def totals(book):
    out = []
    for a, (name, _) in ARMS.items():
        mine = [b for b in book["bets"] if b["arm"] == a]
        done = [b for b in mine if b.get("won") is not None]
        out.append({"id": f"words-{a}", "name": name, "bets": len(mine), "done": len(done), "won": sum(b["won"] for b in done) if len(done) >= FEW else None, "gain": round(sum(b["gain"] for b in done) / len(done), 4) if len(done) >= FEW else None,
                    "proof": proof((speech_day(b), b["paid"] + B.fee(b["paid"]), b.get("won")) for b in mine) if len(done) >= FEW else None})
    return {"at": now(), "since": "2026-12-30", "ideas": out}


def main(t=None):
    t = t or datetime.now(timezone.utc)
    book = json.loads(club.box().decrypt(LEDGER.read_bytes())) if LEDGER.exists() else {"bets": []}
    settle(book)
    if 16 <= t.hour < 23 and CURVE.exists():
        curve = json.loads(CURVE.read_text(encoding="utf-8"))["curve"]
        d, had = rows(*questions(series()), t), {(b["arm"], b["ticker"]) for b in book["bets"]}
        tables, tried = {}, {}
        for arm in ARMS if len(d) else ():
            w = wants(d, curve, arm)
            for x in w[[(arm, k) not in had for k in w.ticker]].itertuples():
                tried[arm] = tried.get(arm, 0) + 1
                try:
                    p = live.cost([{"price": q, "size": n} for q, n in tables.setdefault(x.ticker, club.table(x.ticker))[x.side]])
                except Exception as e:                                                         # one question's trouble must not stop the others
                    print("offers:", type(e).__name__)
                    continue
                if p is not None and .03 <= p <= x.limit:
                    book["bets"].append({"arm": arm, "ticker": x.ticker, "event": x.event, "side": x.side, "paid": round(p, 4), "left": int(x.left), "written": now()})
        print(len(d), "questions looked at, wanted", tried, "made", sum(b["written"][:10] == now()[:10] for b in book["bets"]))
    LEDGER.write_bytes(club.box().encrypt(json.dumps(book).encode()))
    SHOWN.write_text(json.dumps(totals(book), separators=(",", ":"), ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    learn() if sys.argv[1:] == ["learn"] else main()
