"""Seventy-six years that no rule here has seen: the fund mill's rules about days, asked of the whole US market from July 1926 to 2002.

Written down on 31 December 2026 and committed before any return of these years was read for it. Nothing in this part may be changed after seeing a result.

Why         About 200 rules on WHEN to hold a fund were tried on 2003 to 2022, and their scores spread like luck. Twenty years are too few to tell a small real effect from none. Many of the rules need only the market's own daily return and the calendar,
            and for those there are 76 more years. This doesn't look for a new rule. It asks whether the mill's scores mean anything.
Rules       Every line of fundmill.txt, passed or failed, that a machine can work out from the market alone: only the words c, r, spy and the calendar's. c, r and spy all become the market.
            Left out: lines that set a fund against SPY (on the market itself that compares a thing with itself), and lines whose funds are all bonds, metals, gold miners, fuel, crops or the dollar (their dates are about those markets).
            Rules that become the same words are one rule. That leaves 65 rules from 78 lines of 215, see python -m lab.oldyears count. Rules made for countries or sectors stay in, although their reason is not the market's: they are part of the question whether scores repeat.
Data        Kenneth French's library, daily: all US shares by size, payouts included, and the bill rate. No key. The years 2003 to 2022 come from the same file, so that both sides of the comparison are the same thing. Nothing after 2022 is read.
Calendar    fundmill.calendar on the days traded. Until 1952 there was trading on most Saturdays. A Saturday's gain is added to the last trading day before it in the same week, so a week has five days and "ten days", "the last day of the month" and "after a
            weekend" mean what they mean in the rules. Shown apart: the same with Saturdays as days of their own.
            A holiday is a weekday without trading. Closings that nobody knew two days before don't count (SURPRISE, from memory): the banks' closing of 1933, funerals, storms, September 2001. Nor do the Wednesdays of 1968, closed for paperwork.
            Options on shares ran out on third Fridays only from 1973 on. Before that those rules are dates like any other. Holidays were more in old times (elections, Columbus Day, Lincoln's birthday), and they count.
Trade       As in fundmill.py: decided at a close, bought at the next. Idle money earns the bill rate.
Judged      BEFORE costs. The lead: what the held days made above bills, less what any day made. Its score and chance of luck are those of fundmill.luck, one-sided. Shown apart: after 0.05% each way, which nobody could have had then (one per cent was usual until
            1975), and a score from one number a year, which is right even if the days of a long spell hang together.
            At least 9 spells in every stretch, or the rule isn't judged.
Stretches   Old: July 1926 to 2002, in two halves, to 1962 and from 1963. New: 2003 to 2022.
Main        1 Does a rule's score in 2003 to 2022 foretell its score in 1926 to 2002? Rank correlation over all judged rules. Rules hold the same days as each other, so its luck is found by moving all old returns round in a circle by a random number of days (at least
            260) against the days held, 4,000 times. All rules move together, so their overlap stays. Yes, if 5% or less.
            2 Do the best tenth of 2003 to 2022 hold up? Their average score in the old years against the same moved returns. Yes, if 5% or less.
Also        3 How many old scores are above 2, against luck (2.3% of the rules, and the moved returns)? Which rules survive Benjamini and Hochberg at 10% over all judged rules?
            4 Which rules have 1.65 or more in BOTH old halves and in 2003 to 2022? By luck about one in 8,000 would, if the rules were blind.
Not blind   Some rules come from studies that read these very years: winter, longer and shorter days, holidays, the first of the month, January, the year before an election, dividends, weak last days of a month (KNOWN). For them the old years are where the
            idea was found, and only 2003 on is a test. Everything is shown without them too.
No verdict on money. A pass means that a pattern is real, not that it can be bought.

Result, added afterwards (31 December 2026). 63 of 65 rules had enough cases.
            1 Yes: rank correlation 0.34, luck 1.2% (without the known ones 0.34, 3.6%; with Saturdays as days 0.33, 2.4%).   2 Yes: the best seven averaged 2.02 in the new years and 1.78 in the old ones, luck 0.1% (without the known ones: 1.1%).
            3 12 old scores above 2, where moved returns give 2.2 (luck 0.02%), and 9 below -2. Nine rules survive Benjamini and Hochberg.   4 None. "Before a holiday" came nearest: 5.4, 4.6 and 1.5.
            Looked at later, so weaker (python -m lab.oldyears later): the nine good ones of the old years averaged 3.2 there and 0.99 in the new years (luck 0.2%), and the nine worst weren't clearly bad any more. As one trade the nine were 0.65% a year ahead from 2003 to 2022
            and 0.29% after costs, at 1.4 standard errors. The link is firm for 2013 to 2022 (0.43) and not for 2003 to 2012 (0.10). Without the weekday rules it is 0.24, luck 11%.
            So: some patterns about days are real and last, but they have shrunk to a size that costs eat. A year of following can't show anything: at that size it takes about 25 years.

python -m lab.oldyears [file]     file: the library's zip, if it is here already.   count: the rules, reads no price.   power: how often question 1 would say yes if the effects were real, on moved returns only.   later: the attack
"""
import json
import re
import sys

import numpy as np
import pandas as pd

from skud.store import ROOT, now

from . import centurymill as L, fundmill as F

FILE, OUT = "F-F_Research_Data_Factors_daily_CSV.zip", ROOT / "data" / "oldyears.json"
MARKET, OTHER = {"c", "r", "spy"}, set("tlt ief lqd hyg gld slv gdx uso ung dba uup".split())
OLD, MIDDLE, NEW, END = (pd.Timestamp(x) for x in ("1926-07-01", "1963-01-01", "2003-01-01", "2023-01-01"))
PARTS = {"old": (OLD, NEW), "early": (OLD, MIDDLE), "late": (MIDDLE, NEW), "new": (NEW, END)}
FEW, HOLD, TIMES = 9, 1.65, 4000
KNOWN = ("Winter in stocks", "Days getting longer", "Before a holiday", "After a holiday", "First day of the month", "Small companies in January", "Biotech in January", "The year before an election", "Paydays", "The same dates early in the quarter",
         "Large shares after", "Small shares after", "Foreign shares after weak last days", "Property in the last three days of a month")
SURPRISE = """1945-04-14 1945-08-15 1945-08-16 1963-11-25 1968-04-09 1969-02-10 1969-03-31 1969-07-21 1972-12-28 1973-01-25 1977-07-14 1985-09-27
              2001-09-11 2001-09-12 2001-09-13 2001-09-14 2012-10-29 2012-10-30""".split()


def rules(text=None):
    """[{name, all the names it had, way, rule}], one for each different wording once every price is the market's."""
    out = {}
    for x in F.lines(text or F.LIST.read_text(encoding="utf-8")):
        words = set(re.findall(r"[a-z]+", x["rule"]))
        own = words & {"c", "r"}
        if words - MARKET - set(F.CALENDAR) - set(F.BLOCKS) or own and "spy" in words or set(x["funds"].split("+")) <= OTHER:
            continue
        rule = re.sub(r"\bspy\b", "c", x["rule"])
        out.setdefault(re.sub(r"[\s()]", "", rule), {"name": x["name"], "names": [], "way": x["way"], "rule": rule, "funds": "spy"})["names"].append(x["name"])
    return list(out.values())


def known(x):
    return any(n.startswith(KNOWN) for n in x["names"])


def five(d):
    """Saturdays added to the last trading day before them in the same week."""
    day = pd.Series(d.index, d.index)
    week = d.index.to_period("W-SUN")
    before = day.shift().where(pd.Series(week, d.index) == pd.Series(week, d.index).shift())
    to = day.where((d.index.day_of_week != 5) | before.isna().to_numpy(), before)
    return (1 + d).groupby(pd.DatetimeIndex(to)).prod() - 1


def calendar(days):
    """fundmill's, with holidays counted as weekdays without trading between two trading days, those known beforehand only."""
    cal = F.calendar(days)
    a, b = days[:-1].values.astype("M8[D]"), days[1:].values.astype("M8[D]")
    shut = np.busday_count(a + np.timedelta64(1, "D"), b)
    odd = pd.DatetimeIndex(SURPRISE).union(pd.bdate_range("1933-03-04", "1933-03-14")).union(pd.date_range("1968-06-12", "1968-12-31", freq="W-WED"))
    odd = odd[odd.day_of_week < 5].values.astype("M8[D]")
    shut = shut - (np.searchsorted(odd, b) - np.searchsorted(odd, a, side="right")) > 0
    cal["eve"], cal["after"] = np.append(shut, False).astype(float), np.append(False, shut).astype(float)
    return cal


def days_held(got, r):
    """1 on the days whose gain a rule earns, one column a rule. r: the market's daily gain."""
    c = (1 + r).cumprod()
    own, cal = {"spy": pd.DataFrame({k: c for k in "ohlc"})}, calendar(r.index)
    return pd.DataFrame({x["name"]: F.held(x, own, {}, cal)["spy"] for x in got})


def scores(p, x):
    """Scores as in fundmill.luck, for many rules at once. p: days by rules, x: days by any number of versions of the returns. Rules by versions."""
    p, x, n = p - p.mean(0), x - x.mean(0), len(p)
    m, s = p.T @ x / n, (p ** 2).T @ x ** 2 / n
    v = s - m ** 2
    return np.divide(m * n ** .5, np.sqrt(np.where(v > 1e-18, v, 1)), out=np.zeros_like(m), where=v > 1e-18)


def ranks(a):
    return pd.DataFrame(a).rank().to_numpy()


def alike(a, b):
    """Rank correlation of a with every column of b."""
    a, b = ranks(np.asarray(a)[:, None]), ranks(b)
    a, b = a - a.mean(0), b - b.mean(0)
    return (a * b).sum(0) / np.sqrt((a ** 2).sum(0) * (b ** 2).sum(0))


def moved(p, x, seed, times=TIMES, but=260):
    """Scores with the returns moved round in a circle against the days held. Rules by times."""
    rng, out = np.random.default_rng(seed), []
    for k in range(0, times, 100):
        by = rng.integers(but, len(x) - but, min(100, times - k))
        out.append(scores(p, np.stack([np.roll(x, b) for b in by], 1)))
    return np.hstack(out)


def often(got, luck):
    return float((1 + (luck >= got - 1e-12).sum()) / (1 + len(luck)))


def discoveries(p, rate=.10):
    """Benjamini and Hochberg: which of these chances survive."""
    p = np.asarray(p)
    o = np.argsort(p)
    good = np.flatnonzero(p[o] <= rate * np.arange(1, len(p) + 1) / len(p))
    out = np.zeros(len(p), bool)
    out[o[:good[-1] + 1] if len(good) else []] = True
    return out


def questions(new, z, null):
    """new: scores of 2003 to 2022. z: {old, early, late}. null: moved scores of the old years."""
    best = np.argsort(-new)[:max(1, int(np.ceil(len(new) / 10)))]
    got, top = float(alike(new, z["old"][:, None])[0]), float(z["old"][best].mean())
    return {"rules": len(new), "alike": round(got, 3), "alike_luck": round(often(got, alike(new, null)), 4), "swing": round(float(alike(new, null).std()), 3), "alike_early": round(float(alike(new, z["early"][:, None])[0]), 3), "alike_late": round(float(alike(new, z["late"][:, None])[0]), 3),
            "alike_halves": round(float(alike(z["early"], z["late"][:, None])[0]), 3),
            "best": len(best), "best_new": round(float(new[best].mean()), 2), "best_old": round(top, 2), "best_luck": round(often(top, null[best].mean(0)), 4), "best_both": int(((z["early"][best] > 0) & (z["late"][best] > 0)).sum()),
            "above2": int((z["old"] > 2).sum()), "below2": int((z["old"] < -2).sum()), "above2_usual": round(float((null > 2).sum(0).mean()), 1), "above2_luck": round(often((z["old"] > 2).sum(), (null > 2).sum(0)), 4),
            "spread": round(float(z["old"].std()), 2), "spread_usual": round(float(null.std(0).mean()), 2), "spread_luck": round(often(z["old"].std(), null.std(0)), 4), "spread_new": round(float(new.std()), 2)}


def study(got, over, idle, times=TIMES):
    """over: the market's daily gain above bills, idle: the bills'. Rows for every rule, and the answers."""
    over, idle = over[over.index < END], idle[idle.index < END]
    pos, rows, z = days_held(got, over + idle), [], {}
    cut = {k: ((pos.index >= a) & (pos.index < b)) for k, (a, b) in PARTS.items()}
    P = {k: pos[c].fillna(0).to_numpy() for k, c in cut.items()}
    X = {k: over[c].to_numpy() for k, c in cut.items()}
    for k in PARTS:
        z[k] = scores(P[k], X[k][:, None])[:, 0]
    for i, x in enumerate(got):
        row = {"name": x["name"], "names": len(x["names"]), "known": known(x), "rule": x["rule"], "days": round(float(P["old"][:, i].mean()), 3)}
        for k, c in cut.items():
            p, turn = P[k][:, i], np.abs(np.diff(P[k][:, i], prepend=0))
            lead = p * (X[k] - X[k].mean())
            year = pd.Series((p - p.mean()) * (X[k] - X[k].mean()), pos.index[c]).groupby(pos.index[c].year).sum()
            row[k] = {"z": round(float(z[k][i]), 2), "ahead": round(float(lead.mean() * 252), 4), "paid": round(float((lead - turn * F.COST).mean() * 252), 4), "spells": int((np.diff(p, prepend=0) > 0).sum()), "years": round(float(year.mean() / year.std() * len(year) ** .5), 2) if year.std() > 0 else 0.0}
        rows.append(row)
    ok = np.array([min(r[k]["spells"] for k in PARTS) >= FEW for r in rows])
    null = moved(P["old"][:, ok], X["old"], 1, times)
    zz, judged = {k: v[ok] for k, v in z.items()}, [r for r, o in zip(rows, ok) if o]
    chance = [F.checks.tail(v) for v in zz["old"]]
    for r, p, keep in zip(judged, chance, discoveries(chance)):
        r |= {"p": round(p, 6), "survives": bool(keep), "holds": bool(min(r[k]["z"] for k in ("early", "late", "new")) >= HOLD)}
    fresh = np.array([not r["known"] for r in judged])
    part = lambda k: questions(zz["new"][k], {n: v[k] for n, v in zz.items()}, null[k])
    return {"at": now(), "days": {k: int(c.sum()) for k, c in cut.items()}, "tried": len(got), "few": [r["name"] for r, o in zip(rows, ok) if not o], "all": part(np.ones(len(fresh), bool)), "unknown": part(fresh) if fresh.sum() > 5 else None, "rules": sorted(judged, key=lambda r: -r["old"]["z"])}


def power(got, over, idle, times=400):
    """If each rule had a lead of its own that never changes, how often would question 1 say yes? size: how large a usual lead is, in standard errors after ONE year. Uses returns moved against the rules only."""
    over = over[over.index < END]
    pos = days_held(got, over + idle.reindex(over.index))
    a, b = ((pos.index >= OLD) & (pos.index < NEW)), pos.index >= NEW
    old, new = moved(pos[a].fillna(0).to_numpy(), over[a].to_numpy(), 2, times + 400), moved(pos[b].fillna(0).to_numpy(), over[b].to_numpy(), 3, times)
    null, rng, out = old[:, times:], np.random.default_rng(4), {}
    for size in (0, .05, .1, .15, .2, .3):
        lead = rng.normal(0, size, new.shape)
        out[size] = float(np.mean([often(alike(n, o[:, None])[0], alike(n, null)) <= .05 for n, o in zip((new + lead * 20 ** .5).T, (old[:, :times] + lead * 76.5 ** .5).T)]))
    return out


def later(got, over, idle, times=TIMES):
    """Added AFTER the result was seen, to attack it. Proves nothing by itself."""
    over = over[over.index < END]
    pos = days_held(got, over + idle.reindex(over.index))
    cut = {k: ((pos.index >= a) & (pos.index < b)) for k, (a, b) in (PARTS | {"2003-2012": (NEW, F.EXAM), "2013-2022": (F.EXAM, END)}).items()}
    P, X = {k: pos[c].fillna(0).to_numpy() for k, c in cut.items()}, {k: over[c].to_numpy() for k, c in cut.items()}
    ok = np.array([min((np.diff(P[k][:, i], prepend=0) > 0).sum() for k in PARTS) >= FEW for i in range(len(got))])
    P, names = {k: v[:, ok] for k, v in P.items()}, [x["name"] for x, o in zip(got, ok) if o]
    z = {k: scores(P[k], X[k][:, None])[:, 0] for k in P}
    null, out = {k: moved(P[k], X[k], 7, times) for k in ("new", "2003-2012", "2013-2022")}, {}
    # the other way round: moving the new returns instead of the old ones, and each new decade alone
    for k in null:
        out[f"alike, {k} moved"] = [round(float(alike(z["old"], z[k][:, None])[0]), 2), round(often(alike(z["old"], z[k][:, None])[0], alike(z["old"], null[k])), 4)]
    # chosen by the old years alone, how did they do in the new ones?
    up = discoveries([F.checks.tail(v) for v in z["old"]])
    down = discoveries([F.checks.tail(-v) for v in z["old"]])
    for name, k, sign in (("good ones of old", up, 1), ("bad ones of old", down, -1)):
        for part in null:
            got_, luck = sign * z[part][k].mean(), sign * null[part][k].mean(0)
            out[f"{name}, {part}"] = [int(k.sum()), round(float(sign * got_), 2), round(often(got_, luck), 4)]
    # is it only a few groups? Without each kind of day in turn
    text = [x["rule"] for x, o in zip(got, ok) if o]
    for word in ("weekday", "month", "day", "left", "date", "expiry", "eve|after", "gain|wild|high|mean"):
        k = np.array([not re.search(rf"\b({word})\b", t) for t in text])
        out[f"alike without {word}"] = [int(k.sum()), round(float(alike(z["old"][k], z["new"][k][:, None])[0]), 2), round(often(alike(z["old"][k], z["new"][k][:, None])[0], alike(z["old"][k], null["new"][k])), 4)]
    # rules that hold much the same days counted once: the first of each group stays
    c, keep = np.abs(np.corrcoef(P["old"].T)), []
    for i in range(len(names)):
        if all(c[i, j] < .3 for j in keep):
            keep.append(i)
    out["alike, near copies out"] = [len(keep), round(float(alike(z["old"][keep], z["new"][keep][:, None])[0]), 2), round(often(alike(z["old"][keep], z["new"][keep][:, None])[0], alike(z["old"][keep], null["new"][keep])), 4)]
    # the good ones of old together as one trade, equal parts, in the new years
    for part in null:
        p = P[part][:, up].mean(1)
        lead, fee = p * (X[part] - X[part].mean()), np.abs(np.diff(p, prepend=0)) * F.COST
        out[f"one trade of the good ones, {part}"] = {"held": round(float(p.mean()), 2), "z": round(float(scores(p[:, None], X[part][:, None])[0, 0]), 2), "ahead": round(float(lead.mean() * 252), 4), "paid": round(float((lead - fee).mean() * 252), 4)}
    out["each"] = {n: {k: round(float(z[k][i]), 2) for k in z} for i, n in enumerate(names) if up[i] or down[i]}
    return out


def load(file=None, saturdays=False):
    d = L.read(open(file, "rb").read() if file else L.fetch(FILE))
    d = d[d.index < END].dropna()
    whole = pd.DataFrame({"all": d["mkt-rf"] + d["rf"], "rf": d["rf"]})
    whole = whole if saturdays else five(whole)
    return whole["all"] - whole["rf"], whole["rf"]


def main(args):
    got = rules()
    if args[:1] == ["count"]:
        return print("\n".join(f"{'known ' if known(x) else '      '}{x['name']}{f' (and {len(x['names']) - 1} more)' if len(x['names']) > 1 else ''} | {x['rule'][:110]}" for x in got), f"\n{len(got)} rules from {sum(len(x['names']) for x in got)} lines")
    if args[:1] == ["power"]:
        return print(power(got, *load(*args[1:2])))
    if args[:1] == ["later"]:
        return print("\n".join(f"{k}: {v}" for k, v in later(got, *load(*args[1:2])).items()))
    said = study(got, *load(*args[:1]))
    six = study(got, *load(*args[:1], saturdays=True))
    said["saturdays"] = {k: six[k] for k in ("days", "all", "unknown")} | {"holds": [r["name"] for r in six["rules"] if r["holds"]]}
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(said, indent=1), encoding="utf-8")
    for k in ("days", "tried", "few", "all", "unknown", "saturdays"):
        print(f"::notice::OLDYEARS {k}", said[k])
    for r in said["rules"]:
        print(f"{r['old']['z']:6.2f} {r['early']['z']:6.2f} {r['late']['z']:6.2f} {r['new']['z']:6.2f} | years {r['old']['years']:5.2f} | {100 * r['old']['ahead']:6.2f}% {100 * r['old']['paid']:6.2f}% | p {r['p']:.4f} {'BH' if r['survives'] else '  '} {'HOLDS' if r['holds'] else '     '} {'known' if r['known'] else '     '} {r['name']}")


if __name__ == "__main__":
    main(sys.argv[1:])
