"""Does it help to know what a company said years ago? A follower beside words_2027.py, on questions nobody knows the answer to yet. Nothing is ever bought.

Written down on 31 December 2026, before the first question of this test was looked at. Nothing below may be changed after seeing a result. words_2027.py goes on untouched and doesn't know of this.

Why           words_2027.py remembers only Kalshi's own old answers. For most companies those are the last few calls, and a word never asked there before is left out. Free transcripts of S&P 500 companies end in May 2025. Too old for the last quarter, but they show what a company always
              talks about and what never. Measured without any price on 898 calls from July 2023 to May 2025 (callfacts.py, rules written first): with one call remembered they take .031 off a log loss of .315 (14 standard errors), with two .016 (12), with four .006 (9). For words Kalshi listed for
              that very company .044, .023 and .006, and for a word never asked before .147 off .674. What others in the industry said this season gave next to nothing, and press releases come a median 1.7 hours before the call, too late for a daily round.
Why it might not  Everybody can read old transcripts, and the price may know it all already. Nothing above says otherwise. The larger the company, the more people look.
Fact          For each question about a company in the set (kurry/sp500_earnings_transcripts on Hugging Face, MIT by its card, one fixed version): its calls held 600 to 1,330 days before the look, about 7 to 14 quarters, at least 4 of them.
                old      share of them on which the company or the operator said the word as often as asked for, pulled towards one half as if by 2 more calls, as log-odds
                much     how often, the average of log(1 + times)
              Said as Kalshi counts: plural and possessive too, analysts not. Only counts are kept, encrypted, never text. That window ages with the questions the curve is learned from exactly as with the new ones.
What is asked Every question about a word on a company's call (EARN in the name), from 4 January 2027 on, also words NEVER asked there before. Not "event does not qualify". A company that comes back after a pause counts here, too.
One look      As in words_2027.py: the first daily round (17:00 to 23:00 UTC) 7 to 1 days before the date in its name at which somebody had traded it in the last 24 hours. Price = the last trade.
Two chances   price    a logistic curve through everything words_2027.py knows (price, own, last, others, talker)
              memory   the same and the two things above
              (The names are those of words_2027.py, whose verdict, readings and money are used unchanged.) One curve each for words asked there before and never asked, and for 7 to 4 and 3 to 1 days ahead, learned ONCE from the first looks of questions settled since June 2025. With fewer than 500
              examples the two kinds share one, and if that isn't enough, all looks do.
Verdict       Exactly that of words_2027.py: the slope of (said or not, minus chance "price") on (chance "memory" minus chance "price"), by speeches and by days, read after 150, 300 and 450 calls with limits 4.08, 2.88 and 2.36, so at most a 1% false yes. A yes means: old transcripts know something the price
              and the last answers don't. Money is judged only after a yes.
Chances       Some 330 to 500 calls a year of the 137 companies in the set can be expected, so the second reading comes in autumn. Tried on the real old calls with a made-up crowd whose price wobbles by 0.5 in log-odds: if it knows the old calls, yes is near certain by 450 calls. If it also knows the last four
              calls and how often the word fell, 46 to 72% with one or two calls remembered, 24% for words never asked. If the crowd makes no mistakes at all, never.
Not a retry   It asks something else (do OLD calls add to the memory?), on questions that partly are the same. A yes here is no yes for words_2027.py, and neither may be stopped or changed because of the other.
If it fails   The version of the set is fixed. If a new word can't be counted because the site is down or has taken the set away, its questions are left out until it can, never guessed.
Private       As in words_live.py: single questions and prices stay encrypted, only totals are shown.

    python -m lab.words_old learn    once, before the first round
    python -m lab.words_old          today's round
"""
import functools
import json
import re
import sys
import tempfile
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from skud.store import ROOT, now

from . import bets as B, club, heat, later, saidbefore as S, words_2027 as F, words_live as W
from .callfacts import Word, sides

CURVE, LEDGER, SHOWN, SAID = ROOT / "data" / "words-old-curve.json", ROOT / "data" / "words-old.bin", ROOT / "site" / "words-old.json", ROOT / "data" / "words-old-said.bin"
SOURCE = "https://huggingface.co/datasets/kurry/sp500_earnings_transcripts/resolve/f3ded372da8d18dc6ad98955c4558e34b5fe6d45/parquet_files/part-0.parquet"
WINDOW, CALLS, SINCE = (1330, 600), 4, "2021-09-01"
ARMS = {"memory": S.COLS + ["old", "much"], "price": S.COLS}
OTHER = {"COINBASE": "COIN", "DOLLARGENERAL": "DG", "DEER": "DE", "ADOBE": "ADBE", "PSKY": "PARA", "SYUM": "YUM"}                # Kalshi's name for a company, where it isn't its symbol


def company(ticker):
    m = re.match(r"KX(?:EARNINGSMENTION|MENTIONEARN|EARNIGNSMENTION)([A-Z0-9]+)-", ticker)
    return OTHER.get(m[1], m[1]) if m else None


def asks(m):
    return company(m["ticker"]) is not None and F.counts(m)


# ---- the old calls

def fetch_set():
    """The set is 1.8 GB and is thrown away after counting."""
    f = Path(tempfile.mkdtemp()) / "calls.parquet"
    urllib.request.urlretrieve(SOURCE, f)
    return f


def count(said, pairs, file=fetch_set):
    """said: {company: {"days": [...], "words": {title: [times, ...]}}}. Adds the titles that aren't in it yet. A company that isn't in the set gets no days, so it isn't looked for again."""
    import pyarrow.parquet as pq
    new = {}
    for c, title in pairs:
        if title not in said.get(c, {"words": {}})["words"] and not (c in said and not said[c]["days"]):
            new.setdefault(c, set()).add(title)
    if not new:
        return 0
    f = file()
    known = {}
    for b in pq.ParquetFile(f).iter_batches(batch_size=50, columns=["symbol", "date", "structured_content"]):
        for i in range(b.num_rows):
            c, day = b.column(0)[i].as_py(), b.column(1)[i].as_py()[:10]
            if c in new and day >= SINCE:
                own, _ = sides(b.column(2)[i].as_py())
                if len(own) >= 5000:
                    known.setdefault(c, {})[day] = {t: Word(t).count(own) for t in new[c]}
    if not known:
        raise ValueError("no calls in the set")
    for c, titles in new.items():
        days = sorted(known.get(c, {}))
        x = said.setdefault(c, {"days": days, "words": {}})
        for t in titles if days else ():
            x["words"][t] = [known[c][d][t] for d in days]
    f.unlink()
    return sum(map(len, new.values()))


def facts(said, c, title, at):
    """(old, much) from the calls 600 to 1,330 days before, or None."""
    x = said.get(c)
    if not x or title not in x["words"]:
        return None
    a, b = (str((at - pd.Timedelta(days=k)).date()) for k in WINDOW)
    n = [k for d, k in zip(x["days"], x["words"][title]) if a <= d < b]
    if len(n) < CALLS:
        return None
    return float(S.logit((sum(k >= Word(title).need for k in n) + 1) / (len(n) + 2))), float(np.mean(np.log1p(n)))


def add(d, said, titles):
    got = [facts(said, company(t), titles[t], at) for t, at in zip(d.ticker, d["at"])]
    d = d.assign(old=[g[0] if g else np.nan for g in got], much=[g[1] if g else np.nan for g in got])
    return d.dropna(subset=["old", "much"]).reset_index(drop=True)


def first(d):
    """The first look of each question that has a price, asked there before or not."""
    return d[d.seen.notna()].sort_values(["at", "ticker"]).drop_duplicates("ticker").reset_index(drop=True)


def title(m):
    return (m.get("yes_sub_title") or "").strip()


# ---- once

def cell(d):
    return np.where(d.asked > 0, "asked", "new") + np.where(d.left >= 4, " far", " near")


def fit(d):
    out, c = {}, cell(d)
    for k in ("asked far", "asked near", "new far", "new near"):
        g = d[c == k]
        if len(g) < F.LEAST:
            g = d[[x.endswith(k.split()[1]) for x in c]]
        g = d if len(g) < F.LEAST else g
        if len(g) < F.LEAST:
            raise SystemExit("too few settled questions for a curve")
        out[k] = {a: [round(float(w), 6) for w in S.curve(g[cols].to_numpy(float), g.won.to_numpy(float))] for a, cols in ARMS.items()}
    return out


def save_said(said):
    SAID.write_bytes(club.box().encrypt(json.dumps(said, separators=(",", ":")).encode()))


def learn():
    if CURVE.exists():
        raise SystemExit("the curve is learned once and stays")
    names = W.series()
    _, old = W.questions(names)
    old = [m for m in old if F.counts(m)]
    mine = [s for s in names if company(s + "-")]
    a, b, ms = later.fetch(mine, lambda m: asks(m) and F.open_at_a_look(m), window=lambda m: (S.moment(m["ticker"], 8), S.moment(m["ticker"]) + pd.Timedelta(hours=1)), start=pd.Timestamp("2025-06-01", tz="UTC"))
    said, titles = {}, {m["ticker"]: title(m) for m in ms}
    count(said, {(company(m["ticker"]), title(m)) for m in ms})
    c, was = B.db(), (B.MARKETS, B.HOURS)
    B.MARKETS, B.HOURS = a, b
    try:
        t = F.looks(old)
        t = t[t.ticker.isin(titles)]
        d = first(t.merge(B.last_price(c, t, hours=24), on=["ticker", "at"])).assign(price=lambda x: S.logit(x.seen))
    finally:
        B.MARKETS, B.HOURS = was
    e = add(d, said, titles)
    curve = fit(e)
    save_said(said)
    CURVE.write_text(json.dumps({"at": now(), "questions": len(e), "speeches": int(e.event.nunique()), "curve": curve}), encoding="utf-8")
    print("::notice::CURVE OLD CALLS", len(e), "questions of", len(d), "in", e.event.nunique(), "calls,", dict(pd.Series(cell(e)).value_counts()), "|", json.dumps(curve))


# ---- once a day

def today_rows(today, old, t):
    """As in words_2027.py, but a word never asked there before counts, too."""
    day, seen = pd.Timestamp(t.date()), {}
    for m in today:
        when = heat.when(m["ticker"])
        if asks(m) and not pd.isna(when) and (when - day).days in F.LOOKS and float(m.get("volume_24h_fp") or 0) > 0 and float(m.get("last_price_dollars") or 0) > 0:
            seen[m["ticker"]] = float(m["last_price_dollars"])
    ask = [m for m in today if m["ticker"] in seen]
    if not ask:
        return pd.DataFrame()
    d = F.looks([{**m, "result": "no"} for m in ask] + [m for m in old if F.counts(m) and pd.Timestamp(m["close_time"]) < pd.Timestamp(t)])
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


def main(t=None):
    t = t or datetime.now(timezone.utc)
    if not CURVE.exists() or pd.Timestamp(t.date()) < F.BEGIN:
        return print("not begun")
    lock = club.box()
    book = json.loads(lock.decrypt(LEDGER.read_bytes())) if LEDGER.exists() else {"rows": [], "readings": []}
    if book.get("over"):
        return print("over:", book["over"])
    know = json.loads(CURVE.read_text(encoding="utf-8"))
    today, old = W.questions(W.series())
    F.settle(book, old, t)
    if 17 <= t.hour < 23 and pd.Timestamp(t.date()) < F.END:
        d, had, said = today_rows(today, old, t), {r["ticker"] for r in book["rows"]}, json.loads(lock.decrypt(SAID.read_bytes()))
        d = d[~d.ticker.isin(had)].reset_index(drop=True) if len(d) else d
        looked, trouble = len(d), 0
        if len(d):
            titles = {m["ticker"]: title(m) for m in today}
            try:
                if count(said, {(company(k), titles[k]) for k in d.ticker}):
                    save_said(said)
            except Exception as e:                                                           # what was counted before still counts
                print("old calls:", type(e).__name__)
            d = add(d, said, titles)
        ch = chances(d, know["curve"]) if len(d) else {}
        for i, x in enumerate(d.itertuples()):
            table = functools.cache(functools.partial(club.table, x.ticker))
            row = {"ticker": x.ticker, "event": x.event, "day": str(heat.when(x.ticker).date()), "left": int(x.left), "asked": int(x.asked), "seen": round(float(x.seen), 4), **{a: round(float(ch[a][i]), 5) for a in ARMS}, "knew": [round(float(getattr(x, k)), 4) for k in ARMS["memory"][1:]], "bets": {}, "written": now()}
            for a in ARMS:
                try:
                    got = F.offer(row[a], row["seen"], table)
                except Exception as e:                                                       # no offers seen, no bet, but the question still counts
                    trouble += 1
                    print("offers:", type(e).__name__)
                    continue
                if got:
                    row["bets"][a] = got
            book["rows"].append(row)
        print(looked, "new questions,", len(d), "with old calls,", trouble, "without offers")
    F.read(book, t)
    LEDGER.write_bytes(lock.encrypt(json.dumps(book).encode()))
    SHOWN.write_text(json.dumps(F.totals(book) | {"never asked before": sum(r["asked"] == 0 for r in book["rows"])}, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    learn() if sys.argv[1:] == ["learn"] else main()
