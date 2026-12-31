"""The end of the month where nobody here has looked: five new kinds of pairs in one test, with four kinds of pairs beside them where nothing should be found.

Written down on 31 December 2026, before the end of any month was looked at for any of these pairs. Nothing below may be changed after seeing a result.

Why         monthend.py: whichever of US stocks and long government bonds fell behind is pushed up in the last four days of a month, because pension funds and funds with a fixed mix buy it then. If that is the reason, it must also be seen between OTHER
            things that such funds hold in fixed parts, and not between things that nobody holds in fixed parts.
Seen before Harvey, Mazzoleni and Melone (2025, 1997 to 2023) found it in foreign shares against bills and weakly between large and small US companies, and nothing between value and growth. So "small" and "value" are not blind. We know of no such study for
            the other pairs. This project has used US large, small and foreign shares against US bonds, and none of the pairs below.
Holders     abroad   Europe (VEURX), the Pacific (VPACX) and poorer countries (VEIEX), each against US shares (VFINX). Held in fixed parts by pension funds and target-date funds.
            property Property companies (FRESX) against US shares. A fixed part in many pension funds and in some target-date funds.
            small    Small companies (NAESX) against large ones. Fixed parts in many 401(k) menus and pension funds, but index funds hold both by size and needn't trade.
            credit   Risky company bonds (VWEHX) and bonds that pay for inflation (VIPSX), each against middling government bonds (VFITX). Fixed parts in funds that live from interest and in target-date funds near their date.
            poorer   Shares (VEIEX) against bonds (FNMIX) of poorer countries. The weakest reason: few hold a fixed mix of these two alone.
Controls    value    Value against growth (VIVAX, VIGRX).           gold     Gold mines against US shares (FSAGX, VFINX).
            sectors  Power companies against technology (FSUTX, FSPTX), energy against health (VGENX, VGHCX).
            lands    Japan against Germany, Britain against Hong Kong, Canada against Australia (EWJ EWG, EWU EWH, EWC EWA). Funds hold countries by size, and size moves with the price, so nobody has to trade.
Other door  Shown, never judged: seven countries, poorer countries and property against US long government bonds (VUSTX). That is mostly the known trade again, since shares everywhere fall together.
Left out    Pairs of target-date or balanced funds. Two such funds differ only in how much of the same shares and bonds they hold, so the pair is the known trade made smaller.
Signal      As in monthend.py: at the sixth-last close of the month the two are 2% or more apart since the month began. Held from the fifth-last close to the last one. A month counts for a pair only if both have a price on each of its days.
A case      Loser less winner over the four days, less what this difference usually makes, divided by its usual four-day swing (the last 250 days before the decision, at least 120), cut at 5. Averaged over the pairs of a kind, then over the kinds: ONE number a
            month. The months are the cases, however many pairs there are.
To go on    All of these, on 1987 to 2022:
            costs    the plain gain of a swap (same averages, not divided) is above 0.2%, which is four trades of 0.05%. Not doubled as elsewhere, because each case already counts both sides
            luck     three things, all needed. The lead is the average of the month numbers less the average of the same rule moved 5 to 16 trading days later. (1) The lead: the worse of a plain test (its swing counted by months) and of the rule ending at a random other time of
                     the month (as in monthend.py), at most 5%. (2) The lead with the known trade taken out: from each case we take what US shares less long bonds did in those days, times how much the pair usually moves with
                     them (250 days before). At most 5%. (3) The holders' lead less the controls' in the same months. At most 10%
                     Why compared: in French's data small companies, property and the Pacific go on falling for some days after they fell, at any time of the month. Against zero, the test would lean 1 standard error the wrong way with nothing there. 5% and not the lab's shared bar, as in monthend_old.py: one fixed rule, asked once, of pairs that had no part in finding it, and
                     all three must hold together.
            eras     ahead in 3 of 4 stretches
Hidden      January 2023 on, opened once and only on a pass: luck (1) at most 10%, and costs.
Size        A question of its own, with its own answer and no say in the pass: does it pay to stake more when the two are further apart? All months, also those under 2%. Stake: the gap divided by the pair's usual move in 16 days, at most 3, less the average stake
            of earlier months. Stake times case, averaged as above. "Yes" at 5%. Quarter-ends against other months is only shown.
            On the US pair, 1987 to 2022, larger gaps did better (3.1 standard errors) and quarter-ends did not (0.49% against 0.66%), which is where this question comes from.
What follows, fixed now
            Luck passed, whatever the costs say: "the reason stands". Costs passed too: a follower of the five kinds from 2027 on is worth writing.
            Luck (1) above 30%: the push is about US shares and US bonds only, and nobody here looks for it elsewhere again. (Wrong 3 times in 100 if half the push is there, 13 in 100 at a third.) Controls as good as holders: it is "buy what fell", and the reason in
            monthend.py is doubted. In between: nothing changes.
Power       Asked beforehand on 200 made-up histories: French's daily returns of regions, industries and small companies in shuffled blocks of 63 days, so real ties between funds but no calendar, and a push given to all five kinds alike. The US pair had 0.22 of a swing.
                                          nothing there   a third of the US push   half of it   two thirds   all of it
            luck, all three conditions         1%                 40%                 76%           93%         100%
            all checks, before the hidden      0%                  5%                 32%           71%          99%
            and the hidden years               0%                  1%                 11%           33%          69%
            size question says yes             4%                 24%                 44%           72%          92%
            So this is a good test of the REASON and a poor one of the money: at half the push a swap gains 0.16% and costs 0.20%. If only some of the kinds are pushed, all chances are smaller.
Prices      Old bond funds earn interest daily and pay it at the end of a month: spread over the days (owner, below) for VUSTX, VFITX, VWEHX and FNMIX. The test stops if their value falls on the day they pay, because then they are of the other sort. All others:
            value plus payout. Funds of foreign shares held stale values before about 2003. That works against us, not for us: what fell goes on falling for a day, and we skip only one.

Prices: Tiingo, never saved. 25 requests.
"""
import os
import time
import urllib.error

import numpy as np
import pandas as pd

from skud import checks

from . import clock as C, monthend as M, monthend_old as O, payback as P
from .insiders import publish

HOLDERS = {"abroad": [("veurx", "vfinx"), ("vpacx", "vfinx"), ("veiex", "vfinx")], "property": [("fresx", "vfinx")], "small": [("naesx", "vfinx")], "credit": [("vwehx", "vfitx"), ("vipsx", "vfitx")], "poorer": [("veiex", "fnmix")]}
CONTROLS = {"value": [("vivax", "vigrx")], "gold": [("fsagx", "vfinx")], "sectors": [("fsutx", "fsptx"), ("vgenx", "vghcx")], "lands": [("ewj", "ewg"), ("ewu", "ewh"), ("ewc", "ewa")]}
DOOR = {"door": [(k, "vustx") for k in ("ewj", "ewg", "ewu", "ewc", "ewa", "ewq", "ewh", "veiex", "fresx")]}
KNOWN, DAILY = ("vfinx", "vustx"), {"vustx", "vfitx", "vwehx", "fnmix"}
FUNDS = sorted({x for g in (HOLDERS, CONTROLS, DOOR, {"known": [KNOWN]}) for ps in g.values() for p in ps for x in p})
START, COST, LIMIT, OWN, APART, LATE, SURE = pd.Timestamp("1987-01-02"), .0005, .05, .05, .10, .10, .05
MOVED = [0, *range(5, 17)]


def owner(raw, daily):
    """An owner's gain each day. raw: close, divCash, splitFactor.
    daily: interest is earned day by day. A payout up to 1.5 times the usual one (the middle of the last 12) is such interest and spread over the days since the one before. What is more is a gain paid out, by which the value falls that day.
    stale.split draws that line at 1% of the value, but bonds of poorer countries paid that much in an ordinary month of the 1990s."""
    c, f = raw.close.astype(float), raw.splitFactor.astype(float).fillna(1)
    paid = raw.divCash.astype(float).fillna(0) / c.shift()
    if not daily:
        return (c * f / c.shift() + paid - 1).fillna(0)
    each = paid[paid > 0]
    usual = each.rolling(12, min_periods=1).median().shift().fillna(.01)
    interest = each.where(each <= 1.5 * usual, usual).reindex(c.index).fillna(0)
    spread, last = np.zeros(len(c)), 0
    for t in np.flatnonzero(interest.to_numpy() > 0):
        first = max(last + 1, t - 30)
        spread[first:t + 1] += interest.iloc[t] / (t + 1 - first)
        last = t
    return (c * f / c.shift() + paid - interest - 1).fillna(0) + spread


def falls(raw):
    """How much the value falls on the day of a payout, as a part of the payout. About 0 if interest is earned day by day, about 1 if not."""
    c, d = raw.close.astype(float), raw.divCash.astype(float).fillna(0)
    part, move = d / c.shift(), c.pct_change()
    k = (part > 0) & (part < .015)
    return float(-(move[k] - move[~k].mean()).sum() / part[k].sum()) if k.sum() > 20 else float("nan")


def cases(gain, pair, start, end):
    """For one pair: {name: months x MOVED}, column 0 is the real end of the month. gain: daily gains, a column a fund, empty where there is no price. Months whose last days lie outside start..end are empty."""
    days, x = gain.index, gain[[pair[0], pair[1]]].to_numpy(float)
    there, x = np.isfinite(x).all(1), np.nan_to_num(x)
    inside = (days >= start) & (days < end)
    d = x[:, 0] - x[:, 1]
    k = np.nan_to_num((gain[KNOWN[0]] - gain[KNOWN[1]]).to_numpy(float))
    sd, sk = pd.Series(np.where(there, d, np.nan), days), pd.Series(np.where(gain[list(KNOWN)].notna().all(axis=1), k, np.nan), days)
    usual = sd.rolling(250, min_periods=120).std().to_numpy()
    with_us = (sd.rolling(250, min_periods=120).cov(sk) / sk.where(sd.notna()).rolling(250, min_periods=120).var()).to_numpy()
    use = inside & there
    D, K = np.r_[0, np.cumsum(d - (d[use].mean() if use.any() else 0))], np.r_[0, np.cumsum(k - (k[inside].mean() if inside.any() else 0))]
    value, holes = np.cumprod(1 + x, 0), np.r_[0, np.cumsum(~there)]
    month = days.to_period("M")
    last = np.flatnonzero(month[1:] != month[:-1])
    u, v = last[:-1], last[1:]
    fits = (v - u >= 15) & (v + MOVED[-1] < len(days))
    fits[fits] = inside[u[fits] + 1] & inside[v[fits] + MOVED[-1]]
    out = {n: np.full((len(v), len(MOVED)), np.nan) for n in ("case", "plain", "own", "stake", "any")}
    for j, later in enumerate(MOVED):
        i = np.flatnonzero(fits)
        z, s = v[i] + later, u[i] + later
        at = z - 5                                                                                 # the close of the decision. Held from the close of z - 4 to that of z
        ok = (holes[z + 1] == holes[s + 1]) & (usual[at] > 0)
        i, z, s, at = i[ok], z[ok], s[ok], at[ok]
        g, w = value[at] / value[s] - 1, usual[at]
        gap = g[:, 0] - g[:, 1]
        made, same = -np.sign(gap) * (D[z + 1] - D[z - 3]), -np.sign(gap) * (K[z + 1] - K[z - 3]) * with_us[at]
        out["any"][i, j], out["stake"][i, j] = np.clip(made / (2 * w), -5, 5), np.minimum(np.abs(gap) / (4 * w), 3)
        far = np.abs(gap) >= M.GAP
        out["case"][i, j], out["plain"][i, j] = np.where(far, out["any"][i, j], np.nan), np.where(far, made, np.nan)
        out["own"][i, j] = np.where(far, np.clip((made - same) / (2 * w), -5, 5), np.nan)
    return out, days[v]


def mean(a):
    """Average over the first axis, of what is there."""
    a = np.stack(a)
    n = np.isfinite(a).sum(0)
    return np.where(n > 0, np.nansum(a, 0) / np.maximum(n, 1), np.nan)


def pool(got, kinds, what):
    """Pairs into kinds, kinds into one number a month."""
    return mean([mean([got[p][what] for p in ps]) for ps in kinds.values()])


def lead(g):
    """g: months x MOVED. (the average at the end of the month less the average at all other times, what each month adds to it). The months are the cases: all numbers of one month count together, so overlapping days at the other times don't look like more."""
    real, rest = g[:, 0], g[:, 1:]
    k, n = np.isfinite(real), np.isfinite(rest).sum(1)
    if k.sum() < 12 or not n.sum():
        return 0.0, np.zeros(len(g))
    a, b = real[k].mean(), np.nansum(rest) / n.sum()
    return float(a - b), np.where(k, np.nan_to_num(real) - a, 0) / k.sum() - (np.nansum(rest, 1) - b * n) / n.sum()


def z_of(*g):
    """The lead in standard errors. With two tables: the first one's lead less the second's."""
    a, b = lead(g[0]), lead(g[1]) if len(g) > 1 else (0.0, 0.0)
    swing = float((((a[1] - b[1]) ** 2).sum()) ** .5)
    return (a[0] - b[0]) / swing if swing > 0 else 0.0


def luck(g):
    """The worse of a test of the lead and of the same rule at a random other time of the month."""
    return max(float(checks.tail(z_of(g))), P.luck(np.nan_to_num(g[np.isfinite(g).any(1)])))


def staked(got, kinds):
    """Stake less the average stake of all earlier months, times the case."""
    def one(p):
        s, first = got[p]["stake"], got[p]["stake"][:, 0]
        n, total = np.cumsum(np.isfinite(first)), np.cumsum(np.nan_to_num(first))
        before = np.r_[np.nan, np.where(n[:-1] >= 12, total[:-1] / np.maximum(n[:-1], 1), np.nan)]
        return (s - before[:, None]) * got[p]["any"]
    return mean([mean([one(p) for p in ps]) for ps in kinds.values()])


def judge(gain, start, end):
    every = {p for g in (HOLDERS, CONTROLS, DOOR) for ps in g.values() for p in ps} | {KNOWN}
    got = {p: cases(gain, p, start, end) for p in every}
    when = next(iter(got.values()))[1]
    got = {p: v[0] for p, v in got.items()}
    main, plain, own, other = (pool(got, k, w) for k, w in ((HOLDERS, "case"), (HOLDERS, "plain"), (HOLDERS, "own"), (CONTROLS, "case")))
    ahead = main[:, 0] - (np.nanmean(main[:, 0]) - lead(main)[0])                                 # above what the rule makes at other times
    x = ahead[np.isfinite(ahead)]
    level = lambda a: {"n": int(np.isfinite(a).sum()), "ahead": float(np.nanmean(a)) if np.isfinite(a).any() else 0.0}
    kind = lambda k, ps: mean([got[p]["plain"] for p in ps])[:, 0]
    bet, q = staked(got, HOLDERS), np.isin(when.month, (3, 6, 9, 12))
    a, b = ahead[q], ahead[~q]
    a, b = a[np.isfinite(a)], b[np.isfinite(b)]
    return {"months": len(x), "plain": float(np.nanmean(plain[:, 0])), "luck": luck(main), "z": z_of(main), "own": float(checks.tail(z_of(own))), "apart": float(checks.tail(z_of(main, other))),
            "eras": int(sum(k.mean() > 0 for k in np.array_split(x, 4))), "size": float(checks.tail(z_of(bet))),
            "kinds": {k: round(z_of(mean([got[p]["case"] for p in ps])), 2) for g in (HOLDERS, CONTROLS, DOOR, {"known": [KNOWN]}) for k, ps in g.items()},
            "without": {k: round(z_of(pool(got, {n: v for n, v in HOLDERS.items() if n != k}, "case")), 2) for k in HOLDERS},
            "quarters": {"quarter-ends": round(float(a.mean()), 3), "others": round(float(b.mean()), 3), "apart": round(float((a.mean() - b.mean()) / (a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b)) ** .5), 2)} if min(len(a), len(b)) > 2 else None,
            "levels": {"holders": level(plain[:, 0]), "controls": level(pool(got, CONTROLS, "plain")[:, 0]), **{k: level(kind(k, ps)) for k, ps in HOLDERS.items()}, "door": level(kind("door", DOOR["door"]))}}


def experiment(gain, opened=None):
    """gain: an owner's daily gains, a column a fund, on the days VFINX has a price."""
    t = judge(gain[gain.index < C.SEALED], START, C.SEALED)                                        # nothing hidden goes in
    print("::notice::SIZE stake more when further apart:", "yes" if t["size"] <= SURE else "no", f"({t['size']:.3f})", "| quarter-ends", t["quarters"])
    print("::notice::KINDS standard errors", t["kinds"], "| holders without one kind", t["without"])
    costs = lambda x: {"check": "costs", "ok": bool(x["plain"] > 4 * COST), "got": x["plain"] - 4 * COST}
    res = {"checks": [costs(t), {"check": "luck", "ok": bool(t["luck"] <= LIMIT and t["own"] <= OWN and t["apart"] <= APART), "got": t["luck"], "need": LIMIT, "own part": t["own"], "over controls": t["apart"]},
                      {"check": "eras", "ok": t["eras"] >= 3, "got": t["eras"]}], "levels": t["levels"], "z": t["z"], "size": t["size"], "quarters": t["quarters"], "kinds": t["kinds"], "without": t["without"], "months": t["months"],
           "unit": "months", "from": str(START.date()), "sealed": opened}
    if all(c["ok"] for c in res["checks"]) and opened is None:
        s = judge(gain, C.SEALED, gain.index[-1] + pd.Timedelta(days=1))
        k = [costs(s), {"check": "luck", "ok": bool(s["luck"] <= LATE), "got": s["luck"], "need": LATE}]
        res["sealed"] = {"checks": k, "levels": s["levels"], "z": s["z"], "months": s["months"], "ok": all(c["ok"] for c in k)}
    return res


def fetch(symbol, key):
    """A free account gets 50 requests an hour and other tests ask too, so a refusal is waited out."""
    for _ in range(12):
        try:
            return O.fetch(symbol, key)
        except urllib.error.HTTPError as e:
            if e.code != 429:
                raise
        time.sleep(900)
    raise SystemExit("Tiingo stayed busy for three hours. Trying again with the next run.")


def table(raw):
    """Gains of all funds on the days VFINX has a price. A fund with a hole gets no gain on the first day after it, so that month is left out."""
    days, out = raw["vfinx"].index, {}
    for s, x in raw.items():
        g, i = owner(x, s in DAILY), pd.Series(days.searchsorted(x.index), x.index)
        g[(i.diff() != 1).to_numpy()] = np.nan
        out[s] = g.reindex(days)
    return pd.DataFrame(out)


def main():
    key = os.environ["TIINGO_KEY"].strip()
    raw = {s: fetch(s, key) for s in FUNDS}
    for s, x in raw.items():
        early = x[x.index < C.SEALED]                                                              # the look at the data sees no hidden year
        drop = falls(early)
        print("CHECK", s, "from", early.index[0].date(), "| value falls by", round(drop, 2), "of a payout | days that moved over 15%", int((owner(early, s in DAILY).abs() > .15).sum()), flush=True)
        if s in DAILY and drop > .5:
            raise SystemExit(f"{s} loses value when it pays, so its interest must not be spread. Nothing was judged.")
    gain = table(raw)
    names = ["All five kinds", "Controls", "Abroad", "Property", "Small companies", "Bonds of different kinds", "Poorer countries", "Against US bonds, the known trade again"]
    publish("abroad", "The end of the month in other places", names, "What the one that fell behind made more than the other in four days, compared with usual", lambda opened: experiment(gain, opened))


if __name__ == "__main__":
    main()
