"""How often do things with a deadline really happen, how does the chance fall while nothing happens, and is the price too hopeful?

Written down on 31 December 2026, before a single answer from 2025 or 2026 was read. Nothing above "Result" may be changed after that.

Why         The Metaculus bot (metac/) gets many questions of the kind "will it happen by <date>?". It should know the plain rates, and whether a forecast on them wants a pull towards no.
What it is  A look for the bot and no betting idea: nothing is bought, no gain is counted. It must not be quoted as proof for bythen_live.py.
Known before  The public table of Polymarket questions behind bythen_live.py had yes too dear on the first day, in 2024 and in 2025-26. So a pull towards no was expected here. bythen_past.py asks for gains on many of these same Kalshi questions; its
            result was not read before this was written.
Questions   Kalshi, may end early if it happens, a date named in the title, the answer or the rules. "event": something that happens or doesn't. "number": a level touched once (Bitcoin, approval, oil). Left out: values on a day, counts, contests, awards,
            eliminations, streams, words said, weather, sport.
Learn       Opened and due before 1 January 2025: 674 with prices, 298 of them events in 124 storylines. Everything was tried here, about 15 forms.
Check       Opened from 1 January 2025 on and due by 31 October 2026, so every no is in too. At most three questions a storyline, drawn by the hash of their names. Titles were read to sort the kinds, answers were not.
Moments     "new": the first 17:00 UTC at least a day after opening. Then 180, 90, 30, 14 and 7 days before the deadline if the question is still open.
Price       The middle of the best offers at that hour, if they are at most 10 cents apart.
Votes       Every storyline (same series, same event, or titles that share 60% of their words without dates) weighs the same, and is one case in every standard error.
Scores      Loss by the logarithm and by the square (Brier), chances kept between 1% and 99%. Gains are in hundredths, plus is better.

Learned     Events came true 25% of the time a day after opening. How far off the deadline was made no difference: one number for all beats 1 - exp(-rate x days left), because people choose deadlines to fit. By subject and by verb the groups are too
            small to beat the one number.
            While nothing happens the chance falls with the share of the time that is left: 1 - (1 - .25) ^ (left / whole). The power 1 was best among nine.
            Prices were too hopeful by .7 of log-odds (33 cents on average, 23% came true). Half of that pull did as well across storylines with half the error, so half is the rule.
THE RULE    For an event question a day after opening: take .35 off the log-odds of the forecast (50% becomes 41%, 30% becomes 23%, 10% becomes 7%). The price stands in for the forecaster, because no old forecasts of our bot exist.

Read once, on "new", events only
  1  rule against price     helps clearly: the log gain is two standard errors or more and the Brier gain isn't negative. Leans: one to two. Otherwise no.
  2  rule against the rate  the 25% for all, by the same measure.
  3  25% for all against 1 - exp(-days / 691), the best plain rate of the old questions. Says whether the length matters.
  4  the falling chance     later moments: .25 falling with the time left, against .25 standing still, and its mean against what happened.
Shown, no verdict           the full pull of .7; slope and pull together; a pull learned anew each half year from what was due before it; later moments; numbers; series that didn't exist before 2025; by subject, verb and half year; how often each group came true.
What follows  Only if 1 and 2 both help clearly does the bot get the rule. The table goes to the bot if 3 or 4 helps clearly, and only what was confirmed. The bot is not a price: whether it is as hopeful is unknown until `python -m metac.talk learned` can say so.
Private     Kalshi's prices are kept outside the repo. Only totals are printed.

Result      31 December 2026, read once. 1,225 events in 726 storylines, 24.4% came true (error 1.5).
              1  +1.66 (.45) log, +.50 (.18) Brier, on 965 with a price: 32.5 cents on average, 25.1% came true. Helps clearly.      2  +17.6 (1.7). Helps clearly, but any sensible price beats a plain rate.
              3  +19.3 (2.6): the length of the deadline says next to nothing. 19% to 31% in every class of length.                 4  +11.8 (.9): said 21, 16, 12, 8, 4, 2, 1%, came true 23, 17, 11, 8, 5, 2, 0%.
            By subject 19 to 26% where there are more than 20 storylines, by verb 20 to 30%, errors 2 to 10: no real difference between them.
            FADING. Split by the year of opening afterwards, which wasn't planned: 2025 +2.82 (.53), priced 32, came true 21%. 2026 -.16 (.80), priced 34, came true 31%. So in the newest year the pull was worth nothing. The bot is told so.
            Numbers: 27 questions, too few to say anything.

python -m lab.deadlines prepare <work> <questions.jsonl> <series.json> <bets-markets.parquet>     both parts and their prices, no answers of the check part
python -m lab.deadlines check <work>                                                               fetches the answers and scores
"""
import hashlib
import json
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from skud.store import ROOT, now

from . import bythen_live as L, club, heat, offers

UTC, DAY, SPLIT, LAST = "UTC", pd.Timedelta(days=1), pd.Timestamp("2025-01-01", tz="UTC"), pd.Timestamp("2026-10-31", tz="UTC")
LEFTS, HOUR, GAP, EACH = (180, 90, 30, 14, 7), 17, .10, 3
SHIFT, FULL, BASE, SLOW = .35, .7, .25, 691
WHEN = re.compile(rf"\b(before|by|prior to|in|until)\s+(?:the )?(end of |start of )?(?:\d\d?(?::\d\d)? ?[ap]m e[sd]?t on )?(?:({L.MONTH})\b\.?(?: (\d\d?)(?:st|nd|rd|th)?\b(?!,? ?\d\d:))?(?:,? (20\d\d))?|(20\d\d)\b|(year[- ]end|the year|this year))|\b(this year)\b", re.I)
REACH = re.compile(r"\bhit\b(?! by a)|\breach|\bever (?:get|be|go|fall|rise)|all[- ]time high|\bhow (?:high|low)\b|\b(?:get|go|fall|rise|drop) (?:to|above|below|over|under)\b|surpass|\bexceed", re.I)
LEAVE = re.compile(r"\b(?:january|february|march|april|may|june|july|august|september|october|november|december) 20\d\d inflation|\bcpi\b|\bgdp\b|\bsay\b|mention|\bnext\b|\bvs\.?\b|\bwin\b|winner|#1|\btop\b|billboard|score\b|hurricane|temperature|\brain|\bsnow"
                   r"|eliminat|\bstream(?:s|ed)\b|subscribers|users in|of the year|employment change|\bpmi\b|births|fertility|vehicle value|layoffs|look like|vote together|\bflip\b|\bcalled by|richest|better than|\btrips?\b|\btimes\b|\bagain than|\brank|perform better|\bsize\b", re.I)
COUNT = re.compile(r"^(?:above|below|more than|less than|at least|at most|between|over|under)?\s*[$≥≤]?\.?\d[\d,.]*\+?(?: ?(?:%|million|billion|or (?:more|above|below|fewer|less)|barrels).*)?$", re.I)
VERBS = (("leaves office or job", r"\bresign|\bleave|\bout\b|\bfired\b|\bstep(?:s|ping)? down|\bremoved\b|\bimpeach|\bdepart|\bousted"), ("law passed or signed", r"\bpass(?:es|ed)?\b|becomes? (?:a )?law|\bsign(?:s|ed)?\b|\brepeal|\benact|\blegali[sz]|\bban(?:s|ned)?\b"),
         ("named or confirmed", r"\bconfirm|\bnominat|\bappoint|\bnamed?\b"), ("announced", r"\bannounce|\bdeclare|\bpropos|\bfile"), ("released or launched", r"\breleas|\blaunch|\bpublish|\bopen(?:s|ed)?\b|\bipo\b|\bpublic\b|\bdebut"),
         ("deal, visit or meeting", r"\bdeal\b|\bagree|\bceasefire|\btreaty|\bmeet|\bvisit|\btravel|\bacqui|\bmerge|\bbuy"), ("charged, tried or freed", r"\bcharge|\bindict|\barrest|\bconvict|\bpardon|\bsentenc|\bextradit|\bprison"))
FIELD = {"Politics": "politics", "Elections": "politics", "World": "world", "Economics": "economy", "Financials": "economy", "Commodities": "economy", "Crypto": "crypto", "Companies": "business and science", "Business": "business and science",
         "Science and Technology": "business and science", "AI": "business and science", "Transportation": "business and science", "Health": "business and science", "Entertainment": "culture", "Social": "culture", "Culture": "culture"}


def deadline(opened, *texts):
    """The day by which it must happen: the first date in the texts that comes after the opening. Without a year it is the next such day."""
    for t in texts:
        for m in WHEN.finditer((t or "").replace("*", "")):
            word, end, month, day, year, only, year_end, this = m.groups()
            y = int(year or only or opened.year)
            before = (word or "").lower() in ("before", "prior to") and not (end or "").lower().startswith("end")
            try:
                if not month:
                    d = pd.Timestamp(y if before and only else y + 1, 1, 1, tz=UTC)
                else:
                    def day_in(y):
                        a = pd.Timestamp(f"{month[:3]} {day or 1} {y}", tz=UTC)
                        return a if before else a + DAY if day else a + pd.offsets.MonthBegin(1)
                    d = day_in(y)
                    if d <= opened and not year:
                        d = day_in(y + 1)
            except ValueError:
                continue
            if d > opened:
                return d
    return pd.NaT


def kind(title, sub):
    """"event", "number" for a level that must be touched once, or None: values on a day, counts, contests and words said are something else."""
    t = f"{title} {sub}".replace("*", "")
    if LEAVE.search(t) or not WHEN.search(t):
        return None
    if REACH.search(title) and re.search(r"\d", re.sub(rf"(?:{L.MONTH})\.?(?: \d\d?)?,?(?: 20\d\d)?|20\d\d", "", t, flags=re.I)):
        return "number"
    return None if L.OTHER.search(title.replace("*", "")) or COUNT.search(sub.replace("*", "").strip()) else "event"


def verb(title):
    return next((n for n, r in VERBS if re.search(r, title, re.I)), "something else")


def storylines(d):
    """The same series, the same event, or titles that share 60% of their words without dates."""
    up = list(range(len(d)))

    def top(i):
        while up[i] != i:
            up[i] = up[up[i]]
            i = up[i]
        return i
    for c in ("series", "event"):
        first = {}
        for i, v in enumerate(d[c]):
            up[top(i)] = top(first.setdefault(v, i))
    lead = {}
    for i, t in enumerate(d.title):
        lead.setdefault((top(i), tuple(L.words(t))), i)
    items = [(set(w), i) for (_, w), i in lead.items() if w]
    for k, (a, i) in enumerate(items):
        for b, j in items[:k]:
            if len(a & b) / len(a | b) >= L.ALIKE:
                up[top(i)] = top(j)
    return [top(i) for i in range(len(d))]


def moments(opened, ends):
    """The first 17:00 at least a day after opening, then so many days before the deadline. None of them looks at how it ended."""
    t = (opened + DAY).normalize() + pd.Timedelta(hours=HOUR)
    t = t if t >= opened + DAY else t + DAY
    return ([("new", t)] if ends - t >= 2 * DAY else []) + [(str(k), x) for k in LEFTS if (x := ends - k * DAY + pd.Timedelta(hours=HOUR) - DAY) >= t + 2 * DAY]


def odds(p):
    p = np.clip(np.asarray(p, float), .01, .99)
    return np.log(p / (1 - p))


def share(z):
    return 1 / (1 + np.exp(-np.asarray(z, float)))


def votes(d):
    """Every storyline weighs the same at every moment."""
    return 1 / d.groupby(["arm", "line"]).ticker.transform("size").to_numpy(float)


def fit(X, y, w, pull=0.):
    """Logistic regression with weights. pull: how hard every number but the first is held at nothing."""
    X, b, hold = np.asarray(X, float), np.zeros(np.shape(X)[1]), np.full(np.shape(X)[1], float(pull))
    hold[0] = 1e-6
    for _ in range(60):
        p = share(X @ b)
        step = np.linalg.solve((X * (w * p * (1 - p))[:, None]).T @ X + np.diag(hold + 1e-9), X.T @ (w * (y - p)) - hold * b)
        b = b + np.clip(step, -2, 2)
        if np.abs(step).max() < 1e-8:
            break
    return b


def rate(d, by, few=8):
    """Share that came true, one vote a storyline, drawn to the mean of all as if `few` more storylines had shown just that."""
    w, y = votes(d), d.yes.to_numpy(float)
    mean = float((w * y).sum() / w.sum())
    g = pd.DataFrame({"by": d[by].to_numpy(), "w": w, "wy": w * y}).groupby("by").sum()
    return mean, ((g.wy + few * mean) / (g.w + few)).to_dict()


def waited(p, left, whole, k=1.):
    """The chance that is left when nothing has happened yet: as if it could happen on any day alike (k = 1), or sooner rather than later (k above 1)."""
    return 1 - (1 - np.asarray(p, float)) ** (np.clip(np.asarray(left, float) / np.asarray(whole, float), 0, 1) ** k)


def losses(p, y):
    p = np.clip(np.asarray(p, float), .01, .99)
    return {"log": -np.where(y == 1, np.log(p), np.log(1 - p)), "brier": (p - y) ** 2}


def better(d, new, old):
    """How much smaller the loss is than the old one's, in hundredths, and its standard error with every storyline one case."""
    out, w, y = {}, votes(d), d.yes.to_numpy(float)
    a, b = losses(new, y), losses(old, y)
    for k in a:
        g = pd.DataFrame({"line": d.line.to_numpy(), "w": w, "x": w * (b[k] - a[k])}).groupby("line").sum()
        m = g.x.sum() / g.w.sum()
        out[k] = [round(100 * m, 2), round(100 * float(np.sqrt(((g.x - m * g.w) ** 2).sum() * len(g) / max(len(g) - 1, 1)) / g.w.sum()), 2)]
    return out


# ---- the questions

def kalshi(tickers):
    """What Kalshi says about each question, forty at a time, the old place first."""
    out = {}
    for place in ("historical/markets", "markets"):
        t = [x for x in tickers if x not in out]
        for i in range(0, len(t), 40):
            time.sleep(offers.PAUSE)
            out |= {m["ticker"]: m for m in json.loads(heat.get(f"{club.API}/{place}?tickers={','.join(t[i:i + 40])}&limit=100"))["markets"]}
    return out


def sort_out(q, subject, last):
    q["kind"] = [kind(a, b) for a, b in zip(q.title, q["sub"])]
    q["field"] = [FIELD.get(subject.get(s)) for s in q.series]
    q = q[q.kind.notna() & q.field.notna() & ~q.series.str.contains("MENTION")].copy()
    if "rules" not in q:
        m = kalshi(list(q.ticker))
        q = q[q.ticker.isin(m)]
        q = q.assign(rules=[m[t]["rules_primary"] for t in q.ticker], early=[bool(m[t]["can_close_early"]) for t in q.ticker])
    q = q[q.early].copy()
    q["ends"] = pd.to_datetime([deadline(o, b, a, r) for o, a, b, r in zip(q.opened, q.title, q["sub"], q.rules)], utc=True)
    q = q[q.ends.notna() & (q.ends <= last)].drop_duplicates("ticker").reset_index(drop=True)
    return q.assign(line=storylines(q), verb=q.title.map(verb))


def prices(q):
    w = pd.DataFrame([{"ticker": t, "arm": a, "at": x} for t, o, e in zip(q.ticker, q.opened, q.ends) for a, x in moments(o, e)])

    def one(x):
        for _ in range(3):
            try:
                return offers.at(x)
            except Exception as e:                                                             # one question's trouble must not stop the others
                print("offers:", type(e).__name__)
                time.sleep(3)
    with ThreadPoolExecutor(4) as pool:
        return pd.concat([r for r in pool.map(one, [x for _, x in w.groupby("ticker", sort=False)]) if r is not None])


def prepare(work, listed, series, markets):
    subject = {s["ticker"]: s["category"] for s in json.load(open(series, encoding="utf-8"))}
    m = pd.read_parquet(markets, filters=[("open_time", "<", SPLIT)])
    old = sort_out(pd.DataFrame({"ticker": m.ticker, "event": m.event_ticker, "series": m.series, "title": m.title.fillna(""), "sub": m.yes_sub_title.fillna(""), "result": m.result, "opened": m.open_time, "closed": m.close_time}), subject, SPLIT)
    rows = [x for x in map(json.loads, open(listed, encoding="utf-8")) if x["open_time"] >= "2025"]
    new = sort_out(pd.DataFrame([{"ticker": x["ticker"], "event": x["event_ticker"], "series": x["ticker"].split("-")[0], "title": x["title"] or "", "sub": x["yes_sub_title"] or "", "opened": pd.Timestamp(x["open_time"]), "rules": x["rules_primary"],
                                  "early": bool(x["can_close_early"])} for x in rows]), subject, LAST)
    new["r"] = [hashlib.md5(t.encode()).hexdigest() for t in new.ticker]
    new = new.sort_values("r").groupby(["line", "kind"]).head(EACH).reset_index(drop=True)
    for name, q in (("old", old), ("new", new)):
        q.to_parquet(Path(work) / f"{name}.parquet")
        prices(q).to_parquet(Path(work) / f"{name}-price.parquet")


# ---- the check

def looks(q, p):
    """One row a question and moment at which it was still open. closed is used for nothing else."""
    d = p.merge(q[q.result.isin(["yes", "no"])], on="ticker")
    d = d[d["at"] < d.closed].reset_index(drop=True)
    days = lambda a, b: (a - b).dt.total_seconds() / 86400
    return d.assign(yes=(d.result == "yes") * 1., left=days(d.ends, d["at"]), whole=days(d.ends, d.opened), price=((d.yes_bid + d.yes_ask) / 2).where(d.gap <= GAP + 1e-9))


def pulled(p, by=SHIFT):
    return share(odds(p) - by)


def best(d):
    """The pull that would have scored best."""
    g, w = np.arange(-.5, 2.01, .02), votes(d)
    return float(g[np.argmin([(w * losses(pulled(d.price, s), d.yes)["log"]).sum() for s in g])])


def many(d):
    w = votes(d)
    out = {"questions": int(d.ticker.nunique()), "storylines": int(d.line.nunique()), "came true": round(float((w * d.yes).sum() / w.sum()), 3)}
    g = pd.DataFrame({"line": d.line.to_numpy(), "w": w, "x": w * (d.yes - out["came true"])}).groupby("line").sum()
    return out | {"error": round(float(np.sqrt((g.x ** 2).sum()) / g.w.sum()), 3)}


def priced(d):
    d = d[d.price.notna()].reset_index(drop=True)
    if d.line.nunique() < 10:
        return {"questions": len(d)}
    w = votes(d)
    return many(d) | {"mean price": round(float((w * d.price).sum() / w.sum()), 3), "rule": better(d, pulled(d.price), d.price), "best pull": round(best(d), 2)}


def says(g):
    (m, e), (b, _) = g["log"], g["brier"]
    return "helps clearly" if m >= 2 * e and b >= 0 else "leans" if m >= e and b >= 0 else "no"


def told(old, new):
    ev = lambda d, arm=True: d[(d.kind == "event") & ((d.arm == "new") if arm else (d.arm != "new"))].reset_index(drop=True)
    a, n, l = ev(old), ev(new), ev(new, False)
    p, a = n[n.price.notna()].reset_index(drop=True), a[a.price.notna()].reset_index(drop=True)
    flat = lambda d: np.full(len(d), BASE)
    main = {"1 rule against price": better(p, pulled(p.price), p.price), "2 rule against 25%": better(p, pulled(p.price), flat(p)), "3 25% against a plain rate": better(n, flat(n), 1 - np.exp(-n.left / SLOW)),
            "4 falling against standing": better(l, waited(flat(l), l.left, l.whole), flat(l))}
    w = votes(l)
    l = l.assign(w=w, wy=w * l.yes, wm=w * waited(flat(l), l.left, l.whole), part=pd.cut(l.left / l.whole, [0, .05, .1, .2, .35, .5, .7, 1]).astype(str))
    fall = l.groupby("part")[["w", "wy", "wm"]].sum()
    b = fit(np.c_[np.ones(len(a)), odds(a.price)], a.yes.to_numpy(), votes(a))
    out = {"main": {k: g | {"says": says(g)} for k, g in main.items()}, "events": many(n), "events priced": priced(n), "later": priced(l), "falling": {k: {"votes": round(r.w, 1), "came true": round(r.wy / r.w, 3), "said": round(r.wm / r.w, 3)} for k, r in fall.iterrows()},
           "full pull": better(p, pulled(p.price, FULL), p.price), "slope and pull": [b.round(2).tolist(), better(p, share(b[0] + b[1] * odds(p.price)), p.price)]}
    p["half"] = p.opened.dt.year.astype(str) + np.where(p.opened.dt.month < 7, " first half", " second half")
    anew, pulls = p.price.to_numpy().copy(), {}
    for h, g in p.groupby("half"):
        start = pd.Timestamp(f"{h[:4]}-{'01' if 'first' in h else '07'}-01", tz=UTC)
        known = pd.concat([a, p[p.ends < start]], ignore_index=True)
        pulls[h] = round(best(known), 2)
        anew[g.index] = pulled(g.price, pulls[h])
    out["learned anew"] = [pulls, better(p, anew, p.price)]
    out["by half year"] = {h: priced(g) for h, g in p.groupby("half")}
    n["days"] = pd.cut(n.left, [0, 15, 31, 62, 125, 250, 9999]).astype(str)
    for c in ("field", "verb", "days"):
        out[f"by {c}"] = {k: many(g.reset_index(drop=True)) for k, g in n.groupby(c)}
    x = new[(new.kind == "number") & (new.arm == "new")].reset_index(drop=True)
    out["series that are new too"] = priced(p[~p.series.str.removeprefix("KX").isin(set(old.series.str.removeprefix("KX")))].reset_index(drop=True))
    out["numbers"] = {**many(x), "priced": priced(x)}
    w = votes(p)
    t = pd.DataFrame({"b": pd.cut(p.price, [0, .1, .2, .35, .5, .65, .8, 1]).astype(str), "w": w, "p": w * p.price, "y": w * p.yes}).groupby("b").sum()
    out["price against truth"] = {k: {"votes": round(r.w, 1), "price": round(r.p / r.w, 2), "came true": round(r.y / r.w, 2)} for k, r in t.iterrows()}
    return out


def check(work):
    work = Path(work)
    old, new = (pd.read_parquet(work / f"{n}.parquet") for n in ("old", "new"))
    new["line"] += 10 ** 6                                                                       # the two parts number their storylines on their own
    m = kalshi(list(new.ticker))
    new["result"] = [(m.get(t) or {}).get("result") or "" for t in new.ticker]
    new["closed"] = pd.to_datetime([(m.get(t) or {}).get("close_time") for t in new.ticker], utc=True, format="ISO8601")
    old, new = looks(old, pd.read_parquet(work / "old-price.parquet")), looks(new, pd.read_parquet(work / "new-price.parquet"))
    out = {"at": now(), "without yes or no": int(sum(((m.get(t) or {}).get("result") or "") not in ("yes", "no") for t in m)), **told(old, new)}
    (ROOT / "data" / "lab-deadlines.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    {"prepare": prepare, "check": check}[sys.argv[1]](*sys.argv[2:])
