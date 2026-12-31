"""How a NEW betting idea is judged, for tests written from 31 December 2026 on. Older tests keep bets.run and every verdict they were given.

Written down on 31 December 2026, before any idea was judged with it. Nothing below may be changed after seeing a result.

What was wrong   The bar for luck was asked twice: 0.3% in the research months and 0.3% again in the hidden ones. A useless idea got through both about once in 100,000 tries, and so did hardly anything else. And 100 bets were needed in each part, which
                 threw away the ideas with outside facts, where the winners seem to be. On made-up ideas shaped like ours, the old rules find about 1 of 25 working ideas and these about 3, with no more useless ones than promised below.
Step 1, sort     Research months, as before up to June 2025. Money left at double fees plus a cent, ahead in 3 of 4 stretches, more than government bills, and at most a 5% chance of luck. Passing it proves nothing.
Step 2, proof    Only bets from months this idea has never been tried on: the hidden months, the months since, and then every month that comes, for a year. They aren't even fetched before step 1 is passed.
                 A doubter believes no bet is worth more than it costs. We bet against him with pretend money, in five ways, from 2 cents to 40 cents of every dollar on a question, and take the average. If he is right, the chance that this EVER reaches
                 50 times the start is at most 1 in 50 (Ville, 1939; Shafer, 2021; Ramdas and others, 2023). So it may be looked at as often as we like. Passed: 50 times, at least 100 bets, and still money left at double fees plus a cent.
How often wrong  A useless idea passes step 1 at most 1 time in 20 and step 2 at most 1 time in 50: 1 in 1,000 together, or one chance in ten for every 100 ideas. So the bar doesn't rise with every idea, and an idea that fails no longer costs the next ones.
                 This holds for an idea thought of WITHOUT knowing the fresh months. A changed version of an idea that has been through step 2, or was thought of after somebody else's study of 2026, may only use bets from after that day: give `since`.
Rounds           Bets that hang together must not count as many. All bets made in the same stretch of days are one round, played with the money there was before it, and never more than nine tenths of it. The stretch is as long as nine in ten answers
                 took in the research months, at least a day. If answers hang together for longer (a drought, one speaker's month, one release for many cities), the test must say so itself with a column `round`, a number that grows with time. It can only make
                 rounds longer. On made-up fair bets where up to 30 share one answer, 50 was reached 0 to 2 times in 100. With rounds of a day it would have been up to 24. So questions that take weeks to settle can hardly be proven in a year.
Late answers     Our data only holds settled questions, and some settle early because they came true. So bets younger than the longest wait seen in the research months are left out until they are old enough.
After a pass     It goes on being followed, every four weeks. What has once worked often stops. The verdict stands, but once 100 bets made after it have lost money together, the page says that it has stopped and it no longer counts as an idea that works.

python -m lab.fresh 90 30 12 .35 .08      90 bets in the research months, 30 fresh ones already there, 12 more a month, at 35 cents, if the idea really is worth 8 cents a bet. Says how often it would pass. Under one in three: don't write the test.
"""
import json
import math
import sys

import numpy as np
import pandas as pd

from skud import bills
from skud.store import ROOT, now

from . import bets as B

SORT, PROOF, LEAST, MONTHS = .05, 50, 100, 12
STAKES, OPEN, EPOCH = (.02, .05, .1, .2, .4), .9, pd.Timestamp("2020-01-06")                   # dollars on a question for every dollar we have, and the most that one round may cost


def evidence(d, days=1):
    """d: bets with paid, won, bought and maybe round. One row a round, in order: bets so far, gain a bet so far at double fees plus a cent, and `money`, how much the bets against the doubter have made by then."""
    if d.empty:
        return pd.DataFrame({"n": [], "ahead": [], "money": []})
    fee = B.fee(d.paid)
    r = d["round"] if "round" in d else (d["bought"].dt.tz_convert("UTC").dt.tz_localize(None) - EPOCH) // pd.Timedelta(days=days)
    t = pd.DataFrame({"n": 1, "cost": d.paid + fee, "gain": d.won - d.paid - fee, "left": d.won - d.paid - 2 * fee - .01}).groupby(r.to_numpy()).sum()
    stake = np.minimum(np.array(STAKES)[:, None], OPEN / t.cost.to_numpy())                         # known before anything in the round is settled
    money = np.cumprod(1 + stake * t.gain.to_numpy(), axis=1).mean(0)
    return pd.DataFrame({"n": t.n.cumsum(), "ahead": t.left.cumsum() / t.n.cumsum(), "money": money})


def waits(early):
    """How long until nine in ten answers were in, in the research months, in whole days, and the longest wait."""
    w = early.closed - early["bought"]
    return max(1, math.ceil(w.quantile(.9) / pd.Timedelta(days=1))), w.max()


def ripe(d, end, early):
    """Only bets old enough that every one of them has been settled, and only whole rounds. See "Late answers"."""
    days, longest = waits(early)
    cut = end - longest
    if "round" in d and d["round"].nunique() > (d["bought"].dt.tz_convert("UTC").dt.tz_localize(None) - EPOCH).floordiv(pd.Timedelta(days=days)).nunique():
        raise ValueError("a round may only be longer than the usual one")
    if "round" not in d:
        cut = pd.Timestamp(EPOCH, tz="UTC") + (cut.tz_localize(None) - EPOCH) // pd.Timedelta(days=days) * pd.Timedelta(days=days)
        return d[d["bought"] < cut]
    last = d.groupby("round")["bought"].transform("max")
    return d[last < cut]


def prove(d, days=1, need=PROOF):
    """Has it ever been enough? The first round counts, as if somebody had looked after every one."""
    e = evidence(d, days)
    hit = np.flatnonzero((e.money >= need) & (e.n >= LEAST) & (e.ahead > 0))
    if not len(e):
        return {"ok": False, "bets": 0, "money": 1.0, "costs": 0.0}
    x = e.iloc[hit[0] if len(hit) else -1]
    return {"ok": bool(len(hit)), "bets": int(x.n), "money": round(float(x.money), 2), "costs": float(x.ahead)}


def sort(early, rates):
    res = B.judge(early, rates, need=SORT)
    luck = res["checks"][1]
    luck["ok"] = bool(luck["got"] <= SORT)                                                   # the 100 bets are asked for in step 2
    return res


def verdict(early, later, rates, before=None, today=None, need=PROOF):
    """early: bets of the research months. later(): bets of all months never tried, and the moment up to which they were looked for. before: what was published last time."""
    today = today or pd.Timestamp.now(tz="UTC")
    before, won = before or {}, (before or {}).get("sealed") or {}
    res = {**sort(early, rates), "kind": "bets", "unit": "bets", "rules": "fresh", "from": str(early["at"].min())[:10], "sealed": before.get("sealed"), "line": []}
    if before.get("sealed") or not (before.get("follow") or all(c["ok"] for c in res["checks"])):
        return res | ({"follow": before["follow"]} if before.get("follow") else {}) | (since(won["at"], early, *later()) if won.get("ok") and won.get("at") else {})
    began = pd.Timestamp(before["follow"]["began"]) if before.get("follow") else today
    d, end = later()
    p = prove(ripe(d, end, early), waits(early)[0], need)
    until = began + pd.DateOffset(months=MONTHS)
    res["follow"] = {"began": began.isoformat(), "until": str(until.date()), "bets": p["bets"], "money": p["money"], "need": need}
    if p["ok"] or today >= until:
        res["sealed"] = {"checks": [{"check": "costs", "ok": p["costs"] > 0, "got": p["costs"], "buys": p["bets"]}, {"check": "luck", "ok": p["money"] >= need and p["bets"] >= LEAST, "got": min(1.0, 1 / max(p["money"], 1e-9)), "need": 1 / need}],
                         "bets": p["bets"], "ok": p["ok"], "at": today.isoformat()}
    return res


def since(passed, early, d, end):
    """How the bets made after the pass have done, after fees."""
    d = ripe(d, end, early)
    after = B.level(d[d["bought"] > pd.Timestamp(passed)])
    return {"after": after, "stopped": bool(after["n"] >= LEAST and after["ahead"] < 0)}


def run(id, name, early, later, labels, groups, note="Average gain on a question that pays $1, after fees", since=None, split=B.SPLIT, related=0):
    """Like bets.run. early: filled bets, of which only those before `split` are used. later: a function that gives (filled bets, the moment up to which they were looked for), and it is called only after step 1 is passed.
    split: July 2025 for everything that is in the archive. For questions too young for that, a day written into the test beforehand, chosen by counting questions and never by how they ended.
    groups: row filters to show, one for each label, research months only. since: for a changed idea, the first day it may use.
    related: how many related ideas had opened the same months when the test was written (lab/ledger.py). The money must then reach 50 x (1 + related / 2)."""
    file = ROOT / "data" / f"lab-{id}.json"
    before = json.loads(file.read_text(encoding="utf-8")) if file.exists() else {}
    early, start = early[early["at"] < split], max(split, pd.Timestamp(since, tz="UTC")) if since else split

    def new():
        d, end = later()
        return d[d["at"] >= start], end
    res = {"id": id, "name": name, "labels": labels, "note": note, "at": now(), **verdict(early, new, bills.rates(), before, need=PROOF * (1 + related / 2)), "levels": {str(k): B.level(early[g(early)]) for k, g in enumerate(groups)}}
    file.write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in res.items() if k != "line"}, indent=1))



def chance(old, fresh, monthly, price, edge, tries=400, seed=0):
    """How often an idea worth `edge` a bet would pass both steps. Bets are spread over the year evenly and settled within a day. Bets that hang together need more."""
    g, cost = np.random.default_rng(seed), price + B.fee(price)
    p, n, passed = min(cost + edge, .99), int(fresh + MONTHS * monthly), 0
    dear = 2 * B.fee(price) + .01 + price
    for _ in range(tries):
        won = g.random(int(old)) < p
        gain = won - cost
        if len(gain) < 40 or gain.std() == 0 or gain.mean() / gain.std() * np.sqrt(old) < 1.645 or won.mean() <= dear or sum(q.mean() > 0 for q in np.array_split(gain, 4)) < 3:
            continue
        t = np.arange(n) * 86400 * 540 / max(n, 540)
        passed += prove(pd.DataFrame({"paid": price, "won": (g.random(n) < p).astype(float), "bought": pd.to_datetime(t, unit="s", utc=True)}))["ok"]
    return passed / tries


def main(old, fresh, monthly, price, edge):
    p = chance(*(float(x) for x in (old, fresh, monthly, price, edge)))
    print(f"If the idea is right, it would be proven within a year {p:.0%} of the time. {'Worth testing.' if p >= 1 / 3 else 'Not worth a test: find more cases or a bigger effect.'}")


if __name__ == "__main__":
    main(*sys.argv[1:6])
