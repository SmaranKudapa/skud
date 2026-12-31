"""Does it help to remember what a speaker said before? One test on questions nobody knows the answer to yet. Nothing is ever bought.

Written down on 31 December 2026, before the first question of this test was looked at. Nothing below may be changed after seeing a result.

Why a new test    words_live.py goes on unchanged. But its curve was learned from all kinds of questions since June 2025, mostly sports announcers (taken off by Kalshi in August 2026) and Trump (halted in November 2026). On company calls from April to November 2026
                  YES at 30 to 70 cents was 2 points too dear a week ahead (totals published with arXiv 2611.41813), and that curve believes 10. And profit is a slow teacher: with about four bets a speech it takes several hundred speeches.
Research          The totals published with arXiv 2611.41813 (corrected on 15 December 2026) hold what its authors don't discuss: the history of the word together with the price made 4.3 cents a bet a week ahead (522 bets, 185 calls, 2.0 standard errors), the price alone
                  0.5. Measured by the slope below, the same history was 4.9 standard errors from nothing on 242 calls a week ahead and 3.3 a day ahead. Against it: somebody else found next to nothing a day ahead from the last answer alone (wetoyo, pull request 9).
Question          Of two words with the same price, is the one the memory likes better said more often?
What is asked     Every Kalshi question about a word (series with MENTION in the name) that this speaker was asked about before, from 4 January 2027 on. Not "event does not qualify". Not the kinds that had nothing settled or open since 1 December 2026 (sports, Trump), even
                  if they come back.
One look          Each question counts once: at the first daily round (17:00 to 23:00 UTC) 7 to 1 days before the date in its name at which somebody had traded it in the last 24 hours. Price = the last trade.
Two chances       price    a logistic curve through the price
                  memory   the same with the four things of saidbefore.py (own, last, others, talker), as they stood at 17:00 UTC
                  One curve each for companies and for others, and for 7 to 4 and 3 to 1 days ahead, learned ONCE from the first looks of questions settled since June 2025, and then never again. With fewer than 500 examples both kinds share one, and if that isn't enough, all looks do.
Verdict           Regress (said or not, minus the chance by price) on (chance by memory minus chance by price), next to a constant, the log-odds of the price and the kind. The slope is 0 if the memory knows nothing and 1 if it is exactly right. Its standard error counts
                  speeches, and once more days, and the worse of the two is taken.
When it is read   Three times: after the first 150, 300 and 450 speeches by date, all settled. "Yes" if the slope is 4.08, 2.88 or 2.36 standard errors above 0. That is a 1% chance of a false yes for all three together. At 300 with less than 0.5: "no", and it ends.
                  At 450 without a yes: "not shown". On 31 December 2027 the last reading is made with what there is, at 2.36. A question unsettled 21 days after its date is left out for good. Nothing but counts is shown between readings.
                  With the strength of the published history a day ahead (0.18 standard errors per root speech) it says yes by 300 speeches 59% of the time and by 450 93%, with half of that 9% and 33%.
Money             At the same look, both chances bet on paper where the last trade was already too cheap after fees and 20 questions are on offer at a price that leaves 3 cents after fees, 5 to 95 cents, one bet a question. Shown with each reading. Only if the memory has its yes does its money get a verdict, at the last
                  reading or at 450 speeches: ahead by 1.64 standard errors, by speeches and by days. A yes without money means: true, but not worth its price.
Private           As in words_live.py: single questions and prices stay encrypted, only totals are shown.
Seen before the   (31 December 2026, no rule changed) The curve was learned from 3,521 questions in 332 speeches, 3,356 of them on companies, so this is in truth a test on company calls. Learned from living kinds alone it still puts a question last traded at 50 cents at 41 to 45.
start             So the tilt blamed on dead kinds above is mostly there on companies too: last trades run higher than the middle of the offers. And in the memory it is "others" (what other speakers said in the last 60 days) that weighs most, not what this speaker said. A yes
                  would therefore not prove the speaker's own habit. The four things are kept with each question, so that they can be told apart afterwards, as a description only.

    python -m lab.words_2027 learn    once, before the first round
    python -m lab.words_2027          today's round
"""
import functools
import json
import sys
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from skud.store import ROOT, now

from . import bets as B, club, heat, later, live, saidbefore as S, words_live as W

CURVE, LEDGER, SHOWN = ROOT / "data" / "words-2027-curve.json", ROOT / "data" / "words-2027.bin", ROOT / "site" / "words-2027.json"
LOOKS, ALIVE, BEGIN, END = (7, 6, 5, 4, 3, 2, 1), pd.Timestamp("2026-12-01", tz="UTC"), pd.Timestamp("2027-01-04"), pd.Timestamp("2027-12-31")
ARMS, READ, LIMIT = {"memory": S.COLS, "price": ["price"]}, (150, 300, 450), (4.08, 2.88, 2.36)
HOPELESS, KEEP, LATE, LEAST, MONEY = .5, .03, 21, 500, 1.64


def counts(m):
    return "qualif" not in S.word(m.get("yes_sub_title"))


def open_at_a_look(m):
    """Open at any look. saidbefore.usable asks whether it was still open the day before, which nobody can know earlier: a question that ends as soon as the word is said would be missing from the past, and its YES with it."""
    a, b = pd.Timestamp(m["open_time"]), pd.Timestamp(m["close_time"])
    return any(not pd.isna(at) and a < at < b for at in (S.moment(m["ticker"], k) for k in LOOKS))


def cell(d):
    return np.where(d.ticker.str.contains("EARN"), "companies", "others") + np.where(d.left >= 4, " far", " near")


def looks(ms):
    """saidbefore.table for every day of the last week."""
    was, S.LOOKS = S.LOOKS, LOOKS
    try:
        return S.table(ms)
    finally:
        S.LOOKS = was


def first(d):
    """The first look of each question that has a price and a past."""
    d = d[(d.asked > 0) & d.seen.notna()]
    return d.sort_values(["at", "ticker"]).drop_duplicates("ticker").reset_index(drop=True)


# ---- once

def fit(d):
    out, c = {}, cell(d)
    for k in ("companies far", "companies near", "others far", "others near"):
        g = d[c == k]
        if len(g) < LEAST:
            g = d[[x.endswith(k.split()[1]) for x in c]]
        g = d if len(g) < LEAST else g
        if len(g) < LEAST:
            raise SystemExit("too few settled questions for a curve")
        out[k] = {a: [round(float(w), 6) for w in S.curve(g[cols].to_numpy(float), g.won.to_numpy(float))] for a, cols in ARMS.items()}
    return out


def learn():
    if CURVE.exists():
        raise SystemExit("the curve is learned once and stays")
    today, old = W.questions(W.series())
    old = [m for m in old if counts(m)]
    name = lambda m: m["ticker"].split("-")[0]
    alive = {name(m) for m in today} | {name(m) for m in old if pd.Timestamp(m["close_time"]) >= ALIVE}
    gone = sorted({name(m) for m in old} - alive)
    a, b, ms = later.fetch(sorted(alive), lambda m: counts(m) and open_at_a_look(m), window=lambda m: (S.moment(m["ticker"], 8), S.moment(m["ticker"]) + pd.Timedelta(hours=1)), start=pd.Timestamp("2025-06-01", tz="UTC"))
    c, was = B.db(), (B.MARKETS, B.HOURS)
    B.MARKETS, B.HOURS = a, b
    try:
        t = looks([m for m in old if name(m) in alive])
        t = t[t.ticker.isin({m["ticker"] for m in ms})]
        d = first(t.merge(B.last_price(c, t, hours=24), on=["ticker", "at"])).assign(price=lambda x: S.logit(x.seen))
    finally:
        B.MARKETS, B.HOURS = was
    curve = fit(d)
    CURVE.write_text(json.dumps({"at": now(), "questions": len(d), "speeches": int(d.event.nunique()), "gone": gone, "curve": curve}), encoding="utf-8")
    print("::notice::CURVE 2027", len(d), "questions", d.event.nunique(), "speeches,", dict(pd.Series(cell(d)).value_counts()), "|", len(alive), "kinds asked,", len(gone), "gone |", json.dumps(curve))


# ---- once a day

def today_rows(today, old, t):
    """Today's looks with what is known now, as in words_live.rows, for every day of the last week."""
    day, seen = pd.Timestamp(t.date()), {}
    for m in today:
        when = heat.when(m["ticker"])
        if counts(m) and not pd.isna(when) and (when - day).days in LOOKS and float(m.get("volume_24h_fp") or 0) > 0 and float(m.get("last_price_dollars") or 0) > 0:
            seen[m["ticker"]] = float(m["last_price_dollars"])
    ask = [m for m in today if m["ticker"] in seen]
    if not ask:
        return pd.DataFrame()
    d = looks([{**m, "result": "no"} for m in ask] + [m for m in old if counts(m) and pd.Timestamp(m["close_time"]) < pd.Timestamp(t)])
    if not len(d):
        return d
    d = d[d.ticker.isin(seen) & (d["at"].dt.tz_convert(None).dt.normalize() == day)]
    return first(d.assign(seen=d.ticker.map(seen))).assign(price=lambda x: S.logit(x.seen.to_numpy(float)))


def chances(d, curve):
    out, c = {a: np.full(len(d), np.nan) for a in ARMS}, cell(d)
    for k in set(c):
        for a, cols in ARMS.items():
            w = np.array(curve[k][a])
            out[a][c == k] = 1 / (1 + np.exp(-(w[0] + d[c == k][cols].to_numpy(float) @ w[1:])))
    return out


def offer(chance, seen, table):
    """The side and price of a paper bet, or None. The offers are only asked for if the last trade doesn't already rule it out."""
    for side, fair, last in (("yes", chance, seen), ("no", 1 - chance, 1 - seen)):
        if fair - last - B.fee(last) > 0:
            p = live.cost([{"price": q, "size": n} for q, n in table()[side]])
            if p is not None and .05 <= p <= .95 and fair - p - B.fee(p) >= KEEP - 1e-9:
                return {"side": side, "paid": round(p, 4)}


def settle(book, old, t):
    said = {m["ticker"]: float(m["result"] == "yes") for m in old}
    for r in book["rows"]:
        if r.get("won") is None and not r.get("late"):
            if r["ticker"] in said:
                r["won"] = said[r["ticker"]]
            elif (pd.Timestamp(t.date()) - pd.Timestamp(r["day"])).days > LATE:
                r["late"] = True


def finished(book):
    """The speeches in order of date, up to the first with an answer still missing."""
    out, by = [], {}
    for r in book["rows"]:
        by.setdefault((r["day"], r["event"]), []).append(r)
    for k in sorted(by):
        if any(r.get("won") is None and not r.get("late") for r in by[k]):
            break
        if any(r.get("won") is not None for r in by[k]):
            out.append([r for r in by[k] if r.get("won") is not None])
    return out


# ---- the verdict

def grouped(x, u, groups, xx):
    """Variance of a regression's coefficients when everything of one group may move together."""
    g = pd.factorize(pd.Series(groups))[0]
    n, k, m = len(x), x.shape[1], g.max() + 1
    s = np.zeros((m, k))
    np.add.at(s, g, x * u[:, None])
    return xx @ (s.T @ s) @ xx * m / max(m - 1, 1) * (n - 1) / max(n - k, 1)


def slope(rows):
    """(slope, standard errors above nothing), the worse of speeches and days."""
    d = pd.DataFrame(rows)
    other = (~d.ticker.str.contains("EARN")).to_numpy(float)
    x = np.column_stack([d.memory - d.price, np.ones(len(d)), S.logit(d.seen.to_numpy(float))] + ([other] if 0 < other.mean() < 1 else []))
    xx, y = np.linalg.pinv(x.T @ x), (d.won - d.price).to_numpy(float)
    w = xx @ x.T @ y
    var = max(grouped(x, y - x @ w, d[k], xx)[0, 0] for k in ("event", "day"))
    return float(w[0]), float(w[0] / var ** .5) if var > 0 else 0.0


def money(rows, arm):
    b = pd.DataFrame([{"event": r["event"], "day": r["day"], "gain": (r["won"] == (r["bets"][arm]["side"] == "yes")) - r["bets"][arm]["paid"] - B.fee(r["bets"][arm]["paid"])} for r in rows if r["bets"].get(arm)])
    if len(b) < 5:
        return {"bets": len(b), "gain": None, "z": None}
    x, u = np.ones((len(b), 1)), (b.gain - b.gain.mean()).to_numpy(float)
    var = max(grouped(x, u, b[k], np.array([[1 / len(b)]]))[0, 0] for k in ("event", "day"))
    return {"bets": len(b), "gain": round(float(b.gain.mean()), 4), "z": round(float(b.gain.mean() / var ** .5), 2) if var > 0 else 0.0}


def read(book, t):
    """A reading is made once and stays."""
    done, last = finished(book), pd.Timestamp(t.date()) >= END
    while not book.get("over") and len(book["readings"]) < len(READ):
        k = len(book["readings"])
        if len(done) < READ[k] and not last:
            return
        n = min(READ[k], len(done))
        final = k == len(READ) - 1 or (last and len(done) <= READ[k])
        rows = [r for s in done[:n] for r in s]
        if len(rows) < 50:
            book["over"] = "too few questions"
            return
        b, z = slope(rows)
        limit = LIMIT[-1] if final else LIMIT[k]
        yes = book.get("yes") or z >= limit
        got = {"at": now(), "speeches": n, "questions": len(rows), "slope": round(b, 3), "z": round(z, 2), "limit": limit, "verdict": "yes" if yes else "not shown" if final else "no" if n >= 300 and z < HOPELESS else "open", "bets": {a: money(rows, a) for a in ARMS}}
        if yes:
            book["yes"] = True                                                                                 # the memory's verdict stands, and the money is still counted to the end
        if final and yes:
            got["money"] = "yes" if (money(rows, "memory")["z"] or 0) >= MONEY else "not shown"
        book["readings"].append(got)
        if final or got["verdict"] == "no":
            book["over"] = got["verdict"]


def totals(book):
    r = book["rows"]
    return {"at": now(), "since": str(BEGIN.date()), "questions": len(r), "speeches": len({x["event"] for x in r}), "ready": len(finished(book)), "next": next((n for n in READ[len(book["readings"]):]), None) if not book.get("over") else None,
            "bets": {a: sum(bool(x["bets"].get(a)) for x in r) for a in ARMS}, "over": book.get("over"), "readings": book["readings"]}


def main(t=None):
    t = t or datetime.now(timezone.utc)
    if not CURVE.exists() or pd.Timestamp(t.date()) < BEGIN:
        return print("not begun")
    book = json.loads(club.box().decrypt(LEDGER.read_bytes())) if LEDGER.exists() else {"rows": [], "readings": []}
    if book.get("over"):
        return print("over:", book["over"])
    know = json.loads(CURVE.read_text(encoding="utf-8"))
    today, old = W.questions([s for s in W.series() if s not in set(know["gone"])])
    settle(book, old, t)
    if 17 <= t.hour < 23 and pd.Timestamp(t.date()) < END:
        d, had = today_rows(today, old, t), {r["ticker"] for r in book["rows"]}
        d = d[~d.ticker.isin(had)].reset_index(drop=True) if len(d) else d
        ch, trouble = chances(d, know["curve"]) if len(d) else {}, 0
        for i, x in enumerate(d.itertuples()):
            table = functools.cache(functools.partial(club.table, x.ticker))
            row = {"ticker": x.ticker, "event": x.event, "day": str(heat.when(x.ticker).date()), "left": int(x.left), "seen": round(float(x.seen), 4), **{a: round(float(ch[a][i]), 5) for a in ARMS}, "knew": [round(float(getattr(x, k)), 4) for k in S.COLS[1:]], "bets": {}, "written": now()}
            for a in ARMS:
                try:
                    got = offer(row[a], row["seen"], table)
                except Exception as e:                                                       # no offers seen, no bet, but the question still counts
                    trouble += 1
                    print("offers:", type(e).__name__)
                    continue
                if got:
                    row["bets"][a] = got
            book["rows"].append(row)
        print(len(d), "new questions,", trouble, "without offers")
    read(book, t)
    LEDGER.write_bytes(club.box().encrypt(json.dumps(book).encode()))
    SHOWN.write_text(json.dumps(totals(book), separators=(",", ":"), ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    learn() if sys.argv[1:] == ["learn"] else main()
