"""Did "nothing happens in time" pay on Kalshi's own past questions, at offers that were really there?

Written down on 31 December 2026, before any answer or price of these questions was seen. Nothing below may be changed after seeing one.

Why         bythen_live.py follows this idea from 2027 on. Its evidence is middle prices on Polymarket, not offers, and it needs until 2028 for a verdict. Kalshi's past offers by the hour can be read since tonight (offers.py), so the
            same rule can be asked of the past, on the other market, at real prices.
What it is  A look, not a proof. Many of these questions are about the same events as the ones on Polymarket that gave the idea, so a yes here says "it wasn't only the middle prices", not "it is proven". A no counts fully.
Questions   Opened from 1 January 2025 on, deadline named in title or rules and not later than 31 October 2026 (so every answer is in, also the late ones). The words of the title, the subjects and "can end early" as in bythen_live.py.
            Its rule of 1,000 contracts traded can't be asked: only the final number is known, and that one knows the future. The gap between the offers has to do.
Moments     The first 17:00 UTC at least 24 hours after opening ("day"), and at least 7 days after ("week"). At least 7 days left to the deadline.
Price       As live: middle of yes 20 to 80 cents, gap at most 6 cents. "No" is bought at the WORST offer of the hour that follows, at most 5 cents above the middle. Kalshi's fee.
One vote    As live: one bet a storyline and moment, ever: same series, same event, or titles that share 60% of their words without dates. Of several, the one priced nearest to 50 cents.
Shown       For each moment: bets, share won, cents a bet after fees, its standard error with every storyline one case, the same for questions opened before July 2025 and since, and how many are still unsettled.
What follows, fixed now
            A moment that is behind after fees by more than one standard error, or whose upper end (two standard errors) is under 3 cents, is called not worth following on Kalshi. Ahead by two standard errors or more: "holds up at real
            prices". Anything between: "can't tell". The live test goes on by its own rules whatever comes out, because those were fixed first.
Private     Kalshi's prices are for the test only. Only totals are printed.

python -m lab.bythen_past questions.jsonl     a list of Kalshi's questions without their answers, one a line
"""
import json
import re
import sys
import time

import numpy as np
import pandas as pd

from skud.store import ROOT, now

from . import ask as A, bets as B, bythen_live as L, club, heat, offers

DAY, OPENED, LAST = pd.Timedelta(days=1), pd.Timestamp("2025-01-01", tz="UTC"), pd.Timestamp("2026-10-31", tz="UTC")
ARMS, HOUR = {"day": DAY, "week": 7 * DAY}, 17
BEFORE = re.compile(rf"\b(before|by|on or before|prior to)\s+(?:\d\d?:\d\d ?[ap]m e[sd]?t on )?({L.MONTH})\.? (?:(\d\d?)(?:st|nd|rd|th)?,? )?(20\d\d)", re.I)
YEAR = re.compile(r"\b(before|by)\s+(20\d\d)\b", re.I)


def deadline(*texts):
    """The day named after "before" or "by", or None."""
    for t in texts:
        if m := BEFORE.search(t or ""):
            try:
                d = pd.Timestamp(f"{m[2][:3]} {m[3] or 1} {m[4]}", tz="UTC")
            except ValueError:
                continue
            return d if m[3] or m[1].lower() in ("before", "prior to") else d + pd.offsets.MonthEnd(0)
        if m := YEAR.search(t or ""):
            return pd.Timestamp(f"{m[2]}-01-01", tz="UTC")
    return None


def moment(opened, wait):
    """The first 17:00 UTC at least `wait` after opening."""
    t = (opened + wait).normalize() + pd.Timedelta(hours=HOUR)
    return t if t >= opened + wait else t + DAY


def wanted(rows, subject):
    """rows: questions as Kalshi lists them. subject: series -> category. One row a question and moment."""
    out = []
    for m in rows:
        series = m["ticker"].split("-")[0]
        title = next((x for x in (m.get("title") or "", f"{m.get('title') or ''} {m.get('yes_sub_title') or ''}") if L.fits(x)), None)
        if not title or not m.get("can_close_early") or subject.get(series) not in A.SUBJECTS or "MENTION" in series or not m.get("open_time"):
            continue
        opened, ends = pd.Timestamp(m["open_time"]), deadline(title, m.get("yes_sub_title"), m.get("rules_primary"))
        if ends is None or opened < OPENED or ends > LAST:
            continue
        out += [{"arm": a, "ticker": m["ticker"], "event": m["event_ticker"], "series": series, "title": title, "opened": opened, "ends": ends, "at": t}
                for a, w in ARMS.items() if ends - (t := moment(opened, w)) >= 7 * DAY]
    return pd.DataFrame(out).drop_duplicates(["arm", "ticker"]) if out else pd.DataFrame(columns=["arm", "ticker", "event", "series", "title", "opened", "ends", "at"])


def fair(d):
    """Those whose offers fit the rules, with the price of `no`."""
    mid = (d.yes_bid + d.yes_ask) / 2
    ok = (d.gap <= L.GAP + 1e-9) & (mid >= L.LOW) & (mid <= L.HIGH) & d.no_pay.notna() & (d.no_pay <= 1 - mid + L.WORSE + 1e-9)
    return d.assign(mid=mid, paid=d.no_pay)[ok]


def votes(d):
    """One bet a storyline and moment, in the order of time."""
    keep = []
    for _, g in d.groupby("arm"):
        seen = []
        for _, day in g.sort_values("at", kind="stable").groupby("at", sort=True):
            for i, x in day.assign(far=(day.mid - .5).abs()).sort_values(["far", "ticker"]).iterrows():
                w = L.words(x.title)
                if not any(x.series == s or x.event == e or L.alike(w, v) for s, e, v in seen):
                    seen.append((x.series, x.event, w))
                    keep.append(i)
    return d.loc[keep]


def told(d):
    """d: paid, won (1, 0, .5, or NaN if still unsettled), opened."""
    def one(x):
        g = x.won - x.paid - B.fee(x.paid)
        return {"bets": len(x), "won": round(float((x.won == 1).mean()), 3), "gain": round(100 * float(g.mean()), 1), "error": round(100 * float(g.std() / np.sqrt(len(x))), 1)} if len(x) > 4 else {"bets": len(x)}
    s, half = d[d.won.notna()], pd.Timestamp("2025-07-01", tz="UTC")
    out = {**one(s), "unsettled": int(d.won.isna().sum()), "opened before July 2025": one(s[s.opened < half]), "since": one(s[s.opened >= half])}
    if len(s) > 4:
        g, e = out["gain"], out["error"]
        out["says"] = "holds up at real prices" if g >= 2 * e else "not worth following on Kalshi" if g < -e or g + 2 * e < 3 else "can't tell"
    return out


def answer(ticker):
    """1 if `no` won, 0 if yes did, .5 if annulled, NaN if open."""
    for path in (f"historical/markets/{ticker}", f"markets/{ticker}"):
        time.sleep(offers.PAUSE)
        try:
            r = json.loads(heat.get(f"{club.API}/{path}"))["market"].get("result")
        except heat.urllib.error.HTTPError as e:
            if e.code != 404:
                raise
            continue
        return {"no": 1.0, "yes": 0.0, "": np.nan, None: np.nan}.get(r, .5)
    return np.nan


def main(path):
    subject = {s["ticker"]: s.get("category") for s in json.loads(heat.get(f"{club.API}/series"))["series"]}
    w = wanted([json.loads(x) for x in open(path, encoding="utf-8")], subject)
    print(len(w), "looks at", w.ticker.nunique(), "questions", flush=True)
    d = fair(offers.at(w))
    b = votes(d)
    print(len(d), "with offers that fit,", b.arm.value_counts().to_dict(), "storylines", flush=True)
    b = b.assign(won=[answer(t) for t in b.ticker])
    out = {"at": now(), **{a: told(b[b.arm == a]) for a in ARMS}}
    (ROOT / "data" / "bythen-past.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main(sys.argv[1])
