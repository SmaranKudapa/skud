"""How far do film scores move in the last week? Measured on Wikipedia, because Rotten Tomatoes forbids robots, databases and learning from its pages.

Most articles about a film say "85% of 220 critics' reviews are positive", and Wikipedia keeps every version of an article with its time. So the last version before a moment is what anybody could have read there then. Its text is free to use (CC BY-SA) and
its interface is open to programs that ask one thing at a time.

Written on 31 December 2026 and not run yet: Wikipedia can't be reached from where it was written. It looks at no price and no answer on Kalshi, so it uses up nothing. Nothing is bet on it. It says whether scores fall, by how much, and for which number of
reviews. Only if that is clear on films up to 2024 AND again on films of 2025 and 2026 is a forecast for films_live.py worth writing, under a name of its own.

Films         Linked from "List of American films of <year>", with an American release on a Friday in their fact box.
Moments       The Monday before the release at 17:00 UTC, the Thursday at 17:00, and two days after the Monday on which the score counts, because Wikipedia runs behind.
Counted       Films that showed a score from 5 reviews or more at the early moment, and from 40 or more and no fewer than before at the end. The change is counted from the early score, one film one case.

    python -m lab.film_scores 2022 2026
"""
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

import pandas as pd

from . import heat

API = "https://en.wikipedia.org/w/api.php?format=json&formatversion=2&maxlag=5&"
N = r"(\d{1,3}(?:,\d{3})?)"
SAYS = [(re.compile(r"\{\{\s*(?:RT|Rotten Tomatoes) prose\s*\|\s*(\d{1,3})\s*\|[^|{}]*\|\s*" + N, re.I), 1, 2),
        (re.compile(r"(\d{1,3})\s*(?:%|percent)\s+of\s+(?:the\s+)?" + N + r"\s+(?:surveyed\s+|sampled\s+)?(?:critics?|reviews?)", re.I), 1, 2),
        (re.compile(r"(\d{1,3})\s*(?:%|percent)[^.%]{0,60}?based on\s+" + N + r"\s+(?:critics?|reviews?)", re.I), 1, 2)]
DATE = re.compile(r"\|\s*(\d{4})\s*\|\s*(\d{1,2})\s*\|\s*(\d{1,2})\s*(?:\|([^|}]*))?")


def score(text):
    """(score, number of reviews) as the article says it, or None. Only near the words Rotten Tomatoes, so that Metacritic's or an audience's number isn't taken for it."""
    text = re.sub(r"<ref[^>/]*/>|<ref.*?</ref>|<!--.*?-->|'''?|&nbsp;", " ", text, flags=re.S)
    for m in re.finditer(r"Rotten Tomatoes|\{\{\s*RT prose", text, re.I):
        near, found = text[max(0, m.start() - 160):m.end() + 300], []
        for how, a, b in SAYS:
            found += [(abs(x.start() - min(160, m.start())), int(x[a]), int(x[b].replace(",", ""))) for x in how.finditer(near)]
        found = [f for f in found if f[1] <= 100 and f[2] >= 1]
        if found:
            return min(found)[1:]


def friday(text):
    """The American release if it was a Friday."""
    m = re.search(r"\{\{\s*Film ?date(.*?)\}\}\s*(?:\n\s*\||$)", text, re.I | re.S)
    if not m:
        return None
    all_ = [(pd.Timestamp(int(y), int(a), int(b), tz="UTC"), (w or "").lower()) for y, a, b, w in DATE.findall(re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", m[1])) if 1 <= int(a) <= 12 and 1 <= int(b) <= 28 + 3 * (int(a) != 2)]
    here = [d for d, w in all_ if "united states" in w or "north america" in w] or ([all_[0][0]] if len(all_) == 1 else [])
    return here[-1] if here and here[-1].day_of_week == 4 else None


def ask(**q):
    """One thing a second. When Wikipedia says that is too much, it gets five minutes of peace, up to four times."""
    for rest in (300, 300, 300, 300, None):
        time.sleep(1)
        try:
            with urllib.request.urlopen(urllib.request.Request(API + urllib.parse.urlencode(q), headers=heat.WHO), timeout=60) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            if e.code != 429 or rest is None:
                raise
            time.sleep(rest)


def titles(year):
    out, more = [], {}
    while True:
        d = ask(action="query", prop="links", titles=f"List of American films of {year}", plnamespace=0, pllimit="max", redirects=1, **more)
        out += [x["title"] for p in d["query"]["pages"] for x in p.get("links", [])]
        if "continue" not in d:
            return sorted(set(out))
        more = d["continue"]


def version(title, at=None):
    """The article as it stood at a moment, or as it is now. An article that didn't exist yet is empty."""
    when = {} if at is None else {"rvstart": at.strftime("%Y-%m-%dT%H:%M:%SZ"), "rvdir": "older"}
    p = ask(action="query", prop="revisions", titles=title, rvprop="timestamp|content", rvslots="main", rvlimit=1, redirects=1, **when)["query"]["pages"][0]
    r = p.get("revisions")
    return r[0]["slots"]["main"].get("content", "") if r else ""


def moments(day):
    return {"monday": day - pd.Timedelta(days=4) + pd.Timedelta(hours=17), "thursday": day - pd.Timedelta(days=1) + pd.Timedelta(hours=17), "end": day + pd.Timedelta(days=5) + pd.Timedelta(hours=17)}


def collect(years):
    out, today = [], pd.Timestamp.now(tz="UTC")
    for y in years:
        for t in titles(y):
            text = version(t)
            day = friday(text) if re.search(r"infobox film", text, re.I) else None
            if day is None or day.year != y or moments(day)["end"] > today:
                continue
            out.append({"title": t, "day": day} | {k: score(version(t, at)) for k, at in moments(day).items()})
        print(y, sum(r["day"].year == y for r in out), "films", flush=True)
    return pd.DataFrame(out)


def moves(d, early):
    g = d[d[early].notna() & d["end"].notna()]
    g = pd.DataFrame({"day": g["day"].to_numpy(), "s0": [x[0] for x in g[early]], "n0": [x[1] for x in g[early]], "s1": [x[0] for x in g["end"]], "n1": [x[1] for x in g["end"]]})
    g = g[(g.n0 >= 5) & (g.n1 >= 40) & (g.n1 >= g.n0)]
    return g.assign(change=g.s1 - g.s0)


def main(first, last):
    d = collect(range(int(first), int(last) + 1))
    print("CHECK films", len(d), "with a score at the end", round(float(d["end"].notna().mean()), 3), "| on the Monday before", round(float(d["monday"].notna().mean()), 3), "| on Thursday", round(float(d["thursday"].notna().mean()), 3))
    for early in ("monday", "thursday"):
        g = moves(d, early)
        for name, part in (("up to 2024", g[g.day.dt.year <= 2024]), ("2025 and later", g[g.day.dt.year >= 2025])):
            t = part.groupby(pd.cut(part.n0, [4, 20, 40, 80, 9999]), observed=True).change.agg(["size", "mean", "std"]).round(2)
            print(f"::notice::MOVES from {early}, {name}: {len(part)} films, {part.change.mean():+.2f} points, standard error {part.change.std() / max(len(part), 1) ** .5:.2f} | by reviews then: {t.to_dict('index')}", flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:3])
