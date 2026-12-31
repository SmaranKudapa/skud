"""Did "nothing happens in time" pay on Polymarket at prices somebody really paid? An independent repeat of bythen_past.py.

Written down on 31 December 2026, before any price of these questions was compared with an answer. Nothing below may be changed after seeing a result.

Why         On Kalshi's past questions "no" bought at real offers was 11.5 cents ahead after fees a week after opening (standard error 3.0, 219 storylines) and 5.4 (2.9) a day after. The same rules are asked here of the other market.
Used up     lab/ledger.py: bythen-table measured this very idea on Polymarket's MIDDLE prices, opened 2024 to June 2026, everything that ended or was due from 1 July 2026 on left out. So:
              seen     deadline before 1 July 2026. Shown, proves nothing, whatever comes out
              new      deadline from 1 July to 30 November 2026. The deadline is known at opening, so the split knows nothing of the answer. THE VERDICT RESTS ON THESE ALONE
            wallets.py, seventeen and earnings.py read other Polymarket questions or other things about them. Kalshi's test covers deadlines up to October 2026, partly on the same events: a yes here is not a second, separate world.
Questions   Opened (the time from which orders were accepted) from 1 January 2025 on. Title as in bythen_live.py, answers Yes and No. Not from the tags sports, esports, games, weather, up-or-down, which Kalshi's subjects leave out as well.
            The deadline is read from the title, the year being the first that fits after opening, and only if that fails from the end date in the list. No rule about money traded in all, because only the final number is known.
Survivors   Closed AND still open questions are listed. Whoever was closed before the moment is left out, which was known then. Whatever isn't settled yet is counted and shown. Annulled at half counts 50 cents. Titles changed later can't be
            seen, but the address of a question keeps its first wording, so the share whose address no longer resembles the title is shown.
Moments     The first 17:00 UTC at least 24 hours after opening ("day") and at least 7 days after ("week"), at least 7 days before the deadline, as in bythen_past.py.
Price       Yes at 20 to 80 cents by the last real trade of the 24 hours before the moment. To save requests only questions whose price in Polymarket's 3-hour history (last piece that ENDED before the moment) is 10 to 90 are asked for trades.
            The history ends with a made-up point that holds the ANSWER, even in the middle of a question's life ("resolution_seconds" 0). It is thrown away before anything else.
            The gap between offers isn't known for the past. In its place stands the limit below.
Fill        The first trade in the 6 hours after the moment in which somebody TOOK an offer for no (bought no, or sold yes, which meets the same offers), of 20 or more, at most 5 cents above 100 minus the price of yes. Its price is what we pay. None: no bet.
Fees        Kalshi's 7% x price x (1 - price), as everywhere here. Also shown without fees.
One vote    One bet a storyline and moment: same event, same series, or titles that share 60% of their words without dates. Of several at the same moment the one priced nearest to 50 cents by the price BEFORE the moment, filled or not. A storyline
            whose bet wasn't filled may be tried again at a later moment. Seen and new are counted apart.
Errors      Three: every bet one case; looser storylines (titles linked by 40% shared words, also through others; first written as 30%, which made one story of all resignations, changed before any price was fetched) one case each; calendar months of the moment one case each. The largest counts.
Marks       New questions, each moment on its own, "week" first:
              under 30 settled bets                                                       too few to tell
              ahead by 2 errors or more                                                   holds up on Polymarket
              behind by more than 1 error, or the upper end (2 errors) under 3 cents      not worth following on Polymarket
              anything else                                                               can't tell
            Beside it: is it further than 2 joint errors from Kalshi's number? Then the two markets disagree.
Sample      Everything new if time allows. Events are taken in an order drawn by the seed 20261231, first the new, then the seen, until the time given beforehand is over. An event is taken whole or not at all, so the sample doesn't know the answers.
            Questions with more than 60 pages of trades are given up and counted.
Private     Public lists and trades, no key, a request every half second, end after three refusals in a row. No names of traders are kept, and only totals are printed.

python -m lab.bythen_poly WORKFOLDER 13:05 13:15       until when (UTC) new and seen questions are fetched
"""
import gzip
import hashlib
import json
import re
import sys
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlencode

import numpy as np
import pandas as pd

from . import bets as B, bythen_live as L
from .bythen_past import moment

GAMMA, DATA, SEED = "https://gamma-api.polymarket.com", "https://data-api.polymarket.com/v2", 20261231
OPENED, NEW, LAST = (pd.Timestamp(x, tz="UTC") for x in ("2025-01-01", "2026-07-01", "2026-11-30"))
H, DAY = 3600, pd.Timedelta(days=1)
ARMS, SKIP, SIZE, HOURS, PAGES, WIDE = {"week": 7 * DAY, "day": DAY}, (1, 64, 100639, 84, 102127), 20, 6, 60, (.10, .90)
KALSHI = {"week": (11.5, 3.0), "day": (5.4, 2.9)}
MON = {m: i + 1 for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split())}
NAMED = re.compile(rf"\b(by|before|in)\b (?:the )?(end of )?(?:({L.MONTH})\.?(?: (\d\d?)(?:st|nd|rd|th)?\b)?(?:,? (20\d\d))?|q([1-4])(?: (20\d\d))?|(20\d\d)|(?:the )?year\b)", re.I)


class Refused(Exception):
    pass


class Line:
    """One request every half second, whoever asks. Three refusals in a row end everything."""
    def __init__(self, pause=.5):
        self.pause, self.next, self.no, self.lock, self.asked = pause, 0.0, 0, threading.Lock(), 0

    def get(self, url):
        for k in range(4):
            with self.lock:
                if self.no >= 3:
                    raise Refused(url.split("?")[0])
                wait = max(0.0, self.next - time.time())
                self.next, self.asked = time.time() + wait + self.pause, self.asked + 1
            time.sleep(wait)
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (research)", "Accept-Encoding": "gzip"}), timeout=60) as r:
                    b = r.read()
                    self.no = 0
                    return json.loads(gzip.decompress(b) if r.headers.get("Content-Encoding") == "gzip" else b)
            except urllib.error.HTTPError as e:
                if e.code in (401, 403, 429):
                    self.no += 1
                    time.sleep(10)
                elif e.code < 500 or k == 3:
                    raise
            except (OSError, ValueError):
                if k == 3:
                    raise
            time.sleep(2 * (k + 1))
        raise Refused(url.split("?")[0])


# ---- the questions

def deadline(title, opened, ends):
    """The last day the title names, the first that fits after opening, or the end date of the list."""
    m = NAMED.search(title)
    if m:
        before, year = m[1].lower() == "before" and not m[2], m[5] or m[7] or m[8]
        for y in [int(year)] if year else [opened.year, opened.year + 1]:
            try:
                if m[3] and m[4]:
                    d = pd.Timestamp(y, MON[m[3][:3].lower()], int(m[4]), tz="UTC")
                else:
                    a = MON[m[3][:3].lower()] if m[3] else 3 * int(m[6]) - 2 if m[6] else 1
                    first = pd.Timestamp(y, a, 1, tz="UTC")
                    d = first if before else first + pd.DateOffset(months=1 if m[3] else 3 if m[6] else 12) - DAY
            except ValueError:
                return ends
            if year or d >= opened.normalize():
                return d
    return ends


def answer(m):
    """1 if no won, 0 if yes did, .5 if annulled at half, NaN if it isn't known."""
    p = [float(x) for x in json.loads(m.get("outcomePrices") or "[]")]
    if not m.get("closed") or len(p) != 2:
        return np.nan
    return 1.0 if p[1] > .99 else 0.0 if p[0] > .99 else .5 if abs(p[0] - .5) < .01 and abs(p[1] - .5) < .01 else np.nan


def question(m, e):
    """One question of the list, or None if it isn't one of ours."""
    title, opened, ends = m.get("question") or "", m.get("acceptingOrdersTimestamp") or m.get("startDate"), m.get("endDate")
    if not L.fits(title) or json.loads(m.get("outcomes") or "[]") != ["Yes", "No"] or not opened or not ends or not m.get("conditionId") or not m.get("clobTokenIds"):
        return None
    opened = pd.Timestamp(opened)
    ends = deadline(title, opened, pd.Timestamp(ends))
    if opened < OPENED or ends > LAST:
        return None
    s = (e.get("series") or [{}])[0].get("slug") or f"event {e['id']}"
    slug = re.sub(r"-\d{3,}(-\d+)*$", "", m.get("slug") or "").replace("-", " ")
    return {"ticker": m["conditionId"], "token": json.loads(m["clobTokenIds"])[0], "event": str(e["id"]), "series": s, "title": title, "opened": opened, "ends": ends, "closed": pd.to_datetime(m.get("closedTime"), utc=True), "won": answer(m),
            "same_words": L.alike(L.words(slug), L.words(title)), "new": ends >= NEW}


def listed(line, a, b, limit=100):
    """The questions of all events that began from a to b, closed or not."""
    out = []
    for closed in ("true", "false"):
        q = [("limit", limit), ("closed", closed), ("start_date_min", f"{a:%Y-%m-%dT%H:%M:%SZ}"), ("start_date_max", f"{b:%Y-%m-%dT%H:%M:%SZ}"), *(("exclude_tag_id", x) for x in SKIP)]
        cursor = None
        while True:
            got = line.get(f"{GAMMA}/events/keyset?{urlencode(q + ([('after_cursor', cursor)] if cursor else []))}")
            out += [r for e in got["events"] for m in e.get("markets") or [] if (r := question(m, e))]
            cursor = got.get("next_cursor")
            if not cursor:
                break
    return out


def piece(line, a, b, parts):
    """The same, kept in a file. The list sometimes breaks down over a large page, then it is asked for in smaller ones. If that fails too, the run ends: nothing may be missing unseen."""
    f = parts / f"{a:%Y-%m-%d}.pkl"
    if not f.exists():
        for limit in (100, 25, 5):
            try:
                pd.to_pickle(listed(line, a, b, limit), f)
                break
            except urllib.error.HTTPError as e:
                print("list from", f.stem, "error", e.code, "with pages of", limit, flush=True)
                if limit == 5:
                    raise
    return pd.read_pickle(f)


def looks(d):
    """One row a question and moment. What was closed by then falls out, as it would have on the day."""
    out = []
    for a, wait in ARMS.items():
        t = d.assign(arm=a, at=[moment(x, wait) for x in d.opened])
        out.append(t[(t.ends - t["at"] >= 7 * DAY) & ~(pd.to_datetime(t.closed, utc=True) <= t["at"])])
    return pd.concat(out, ignore_index=True)


# ---- the prices

def before(points, at):
    """Yes in the 3-hour history, by the last piece that ended before the moment. The point with the answer is thrown away."""
    ok = [p for p in points if p["resolution_seconds"] > 0 and p["timestamp"] + p["resolution_seconds"] <= at]
    return max(ok, key=lambda p: p["timestamp"])["price"] if ok else None


def history(line, token):
    return line.get(f"{DATA}/prices-history?{urlencode({'token_id': token, 'interval': 'max', 'bucket_seconds': 10800})}")["data"]


def trades(line, ticker, since):
    """[(time, price of yes, True if somebody took an offer for no, size)] back to `since`, or None if there are too many. Each trade once, from the side that took the offer."""
    q, out = {"condition": ticker, "limit": 1000, "filter_type": "TOKENS", "filter_amount": SIZE}, []
    for _ in range(PAGES):
        got = line.get(f"{DATA}/trades?{urlencode(q)}")
        for t in got["data"]:
            yes = t["outcome"].lower() == "yes"
            out.append((t["timestamp"], t["price"] if yes else 1 - t["price"], (t["side"] == "BUY") != yes, t["size"]))
        q["cursor"] = (got.get("pagination") or {}).get("next_cursor")
        if not q["cursor"] or out and out[-1][0] < since:
            return out
    return None


def deal(rows, at):
    """(price of yes before the moment, what no cost after it). Either can be None."""
    past = [r for r in rows if at - 24 * H <= r[0] < at]
    if not past:
        return None, None
    seen = max(past, key=lambda r: r[0])[1]
    after = sorted((r for r in rows if at < r[0] <= at + HOURS * H and r[2] and r[3] >= SIZE and 1 - r[1] <= 1 - seen + L.WORSE + 1e-9), key=lambda r: r[0])
    return seen, 1 - after[0][1] if after else None


def priced(line, d):
    """d: the looks at one question. The same rows with seen and paid."""
    at = [int(t.timestamp()) for t in d["at"]]
    h = history(line, d.token.iloc[0])
    was = [before(h, t) for t in at]
    d = d.assign(rough=was, seen=np.nan, paid=np.nan, given_up=False)
    want = [t for t, p in zip(at, was) if p is not None and WIDE[0] <= p <= WIDE[1]]
    if not want:
        return d
    rows = trades(line, d.ticker.iloc[0], min(want) - 24 * H)
    if rows is None:
        return d.assign(given_up=True)
    got = [deal(rows, t) if t in want else (None, None) for t in at]
    return d.assign(seen=[np.nan if g[0] is None else g[0] for g in got], paid=[np.nan if g[1] is None else g[1] for g in got])


# ---- the bets

def votes(d):
    """The tries: one a storyline and moment until one is filled. d: looks with seen and paid."""
    d, keep = d[(d.seen >= L.LOW) & (d.seen <= L.HIGH)], []
    for _, g in d.groupby("arm"):
        held = []
        for _, day in g.groupby("at", sort=True):
            tried = []
            for i, x in day.assign(far=(day.seen - .5).abs().round(6)).sort_values(["far", "ticker"]).iterrows():
                w = L.words(x.title)
                if any(x.series == s or x.event == e or L.alike(w, v) for s, e, v in held + tried):
                    continue
                tried.append((x.series, x.event, w))
                keep.append(i)
                if x.paid == x.paid:
                    held.append(tried[-1])
    return d.loc[keep]


def families(titles, least=.4):
    """A number for each title, the same for those linked by shared words, also through others."""
    w = [set(L.words(t)) for t in titles]
    f = list(range(len(w)))

    def top(i):
        while f[i] != i:
            i = f[i]
        return i
    for i in range(len(w)):
        for j in range(i):
            if w[i] and w[j] and len(w[i] & w[j]) / len(w[i] | w[j]) >= least:
                f[top(i)] = top(j)
    return [top(i) for i in range(len(w))]


def error(g, groups):
    s = pd.Series(np.asarray(g) - np.mean(g)).groupby(np.asarray(groups)).sum()
    return float(np.sqrt(len(s) / (len(s) - 1) * (s ** 2).sum()) / len(g)) if len(s) > 1 else float("inf")


def told(d, arm=None, verdict=True):
    """d: tries with seen, paid (NaN: not filled), won, title, at."""
    b = d[d.paid.notna()]
    s, none = b[b.won.notna()], d[d.paid.isna() & d.won.notna()]
    out = {"bets": len(s), "unsettled": int(b.won.isna().sum()), "not filled": int(d.paid.isna().sum()), "annulled": int((s.won == .5).sum())}
    if len(s) < 5:
        return out | ({"says": "too few to tell"} if verdict else {})
    raw = (s.won - s.paid).to_numpy()
    g = raw - B.fee(s.paid).to_numpy()
    e = {"bet": error(g, range(len(s))), "storyline": error(g, families(list(s.title))), "month": error(g, s["at"].dt.strftime("%Y-%m"))}
    gain, worst = 100 * g.mean(), 100 * max(e.values())
    out |= {"won": round(float((s.won == 1).mean()), 3), "paid": round(100 * float(s.paid.mean()), 1), "gain": round(gain, 1), "errors": {k: round(100 * v, 1) for k, v in e.items()}, "gain without fees": round(100 * raw.mean(), 1),
            "looser storylines": len(set(families(list(s.title)))), "months": int(s["at"].dt.strftime("%Y-%m").nunique())}
    if len(none) > 4:
        out["not filled, at the price before, without fees"] = round(100 * float((none.won - 1 + none.seen).mean()), 1)
    if verdict:
        out["says"] = "too few to tell" if len(s) < 30 else "holds up on Polymarket" if gain >= 2 * worst else "not worth following on Polymarket" if gain < -worst or gain + 2 * worst < 3 else "can't tell"
        if arm:
            k, ke = KALSHI[arm]
            out["errors away from Kalshi"] = round((gain - k) / np.hypot(worst, ke), 1)
    return out


def order(events):
    """The seed decides, nothing else."""
    return sorted(events, key=lambda e: hashlib.sha256(f"{SEED} {e}".encode()).hexdigest())


def until(clock):
    t = pd.Timestamp.now(tz="UTC").normalize() + pd.Timedelta(clock + ":00")
    return t.timestamp()


def main(folder, stop_new, stop_seen):
    folder, line = Path(folder), Line()
    folder.mkdir(exist_ok=True, parents=True)
    f = folder / "questions.parquet"
    if not f.exists():
        ends = pd.date_range("2024-07-01", "2026-11-24", freq="4D", tz="UTC")
        parts = folder / "list"
        parts.mkdir(exist_ok=True)
        with ThreadPoolExecutor(6) as pool:
            got = [r for part in pool.map(lambda a: piece(line, a, a + 4 * DAY, parts), ends) for r in part]
        pd.DataFrame(got).drop_duplicates("ticker").to_parquet(f)
    q = pd.read_parquet(f)
    d = looks(q)
    print(len(q), "questions,", int(q.new.sum()), "new; looks", {f"{a} {'new' if n else 'seen'}": int(k) for (a, n), k in d.groupby(["arm", "new"]).size().items()}, "| address no longer like the title:", f"{1 - q.same_words.mean():.1%}", flush=True)
    out = []
    for new, stop in ((True, until(stop_new)), (False, until(stop_seen))):
        part = dict(list(d[d.new == new].groupby("event")))
        names, done, failed, kept = order(part), 0, 0, folder / f"looks-{'new' if new else 'seen'}"         # what was fetched, without answers: a broken run goes on where it stopped
        kept.mkdir(exist_ok=True)

        def one(e):
            if (kept / f"{e}.parquet").exists():
                return True
            if time.time() > stop:
                return None
            try:
                pd.concat([priced(line, x) for _, x in part[e].groupby("ticker")]).drop(columns="won").to_parquet(kept / f"{e}.parquet")
                return True
            except Refused:
                raise
            except Exception as x:                                                                       # one event's trouble must not stop the others
                print("event:", type(x).__name__, flush=True)
                return False
        with ThreadPoolExecutor(6) as pool:
            for r in pool.map(one, names):
                if r is None:
                    continue
                if r is False:
                    failed += 1
                    continue
                done += 1
                if done % 200 == 0:
                    print(done, "of", len(names), "events", line.asked, "requests", f"{pd.Timestamp.now(tz='UTC'):%H:%M}", flush=True)
        got = pd.concat([pd.read_parquet(x) for x in sorted(kept.glob("*.parquet"))], ignore_index=True).merge(q[["ticker", "won"]], on="ticker")
        print("new" if new else "seen", done, "of", len(names), "events taken,", failed, "failed,", got.ticker.nunique(), "questions,", int(got[got.given_up].ticker.nunique()), "given up", flush=True)
        out.append(got)
    show(pd.concat(out, ignore_index=True))


def show(d):
    res = {}
    for new in (True, False):
        for a in ARMS:
            res[f"{a}, {'new' if new else 'already seen'}"] = told(votes(d[(d.new == new) & (d.arm == a)]), a, verdict=new)
    print(json.dumps(res, indent=1))
    return res


if __name__ == "__main__":
    main(*sys.argv[1:4])
