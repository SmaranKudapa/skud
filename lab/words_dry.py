"""Is everything ready for the calls of January? A dry run of words_2027.py and words_old.py on what Kalshi lists now, day by day from 4 January. Nothing is written, nothing decided, only totals are printed.

Today's prices stand in for those of each day, so it says how many questions would be looked at and bet on, never how good that would be. The answers of these questions aren't known yet.

    python -m lab.words_dry
"""
import collections
import json
import re
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd

from . import heat, saidbefore as S, words_2027 as F, words_live as W

series, num = lambda m: m["ticker"].split("-")[0], lambda m, k: float(m.get(k) or 0)


def shares(word):
    """'Tariffs / Duties (3+ times)' and 'Tariff' are asked in other words, but mean nearly the same."""
    return {re.sub(r"s$", "", x.strip()) for x in re.sub(r"\d+\+ times", "", word).split("/")} - {""}


def lists(today, old, start):
    """What is listed, how early, how dear."""
    c = pd.DataFrame([{"s": series(m), "e": m["event_ticker"], "w": S.word(m.get("yes_sub_title")), "ahead": (heat.when(m["ticker"]) - start).days, "day": heat.when(m["ticker"]), "open": pd.Timestamp(m["open_time"]).tz_convert(None), "traded": num(m, "volume_24h_fp") > 0, "ever": num(m, "volume_fp") > 0,
                       "bid": num(m, "yes_bid_dollars"), "ask": num(m, "yes_ask_dollars")} for m in today if "EARN" in series(m)])
    o = pd.DataFrame([{"s": series(m), "e": m["event_ticker"], "w": S.word(m.get("yes_sub_title")), "day": heat.when(m["ticker"]), "open": pd.Timestamp(m["open_time"]).tz_convert(None), "closed": pd.Timestamp(m["close_time"]).tz_convert(None)} for m in old if "EARN" in series(m)])
    out = {"open questions": len(c), "calls": c.e.nunique(), "companies": c.s.nunique(), "no date in the name": int(c.day.isna().sum()), "traded today": round(float(c.traded.mean()), 2), "ever traded": round(float(c.ever.mean()), 2)}
    two = c[(c.bid > 0) & (c.ask > 0) & (c.ask < 1)]
    gap = ((two.ask - two.bid) * 100).groupby(pd.cut(two.ahead, [-99, 7, 14, 30, 999], labels=["a week", "two weeks", "a month", "later"]), observed=True)
    out["offers on both sides"], out["gap in cents, middle"] = len(two), {k: [round(float(v), 1), int(n)] for k, v, n in zip(gap.median().index, gap.median(), gap.size())}
    out["calls by week"] = {k: int(v) for k, v in c.groupby(c.day.dt.to_period("W").astype(str)).e.nunique().items()}
    asked, near = collections.Counter(zip(o.s, o.w)), collections.defaultdict(set)
    for s, w in asked:
        near[s] |= shares(w)
    n = pd.Series([asked[k] for k in zip(c.s, c.w)], index=c.index)
    out["asked before there, times"] = {str(k): int(v) for k, v in n.clip(upper=4).value_counts().sort_index().items()}
    out["never asked in these words, but nearly"] = int(sum(bool(shares(w) & near[s]) for s, w, k in zip(c.s, c.w, n) if not k))
    out["companies without any past"] = int((n.groupby(c.s).max() == 0).sum())
    p = o.drop_duplicates("e")
    out["old calls: days from listing to date"] = {str(q): round(float((p.day - p.open).dt.total_seconds().quantile(q) / 86400), 1) for q in (.05, .25, .5, .75)}
    late = (o.closed - o.day).dt.total_seconds() / 86400
    out["old calls: closed before their date, 2 to 7 days after its start, later"] = [round(float(x), 4) for x in ((late < 0).mean(), ((late > 2) & (late <= 7)).mean(), (late > 7).mean())]
    return out


def rounds(today, old, curve, start, days=45):
    """The daily round with the date moved on. The past is worked out once for all days, as nothing in it changes until then (open questions stay open here). The busiest day is then done again by the real round (words_2027.today_rows), and the two must agree."""
    active = {m["ticker"]: num(m, "last_price_dollars") for m in today if F.counts(m) and num(m, "volume_24h_fp") > 0 and num(m, "last_price_dollars") > 0}
    every = F.looks([{**m, "result": "no", "close_time": "2028-01-01T00:00:00Z"} for m in today if m["ticker"] in active] + [m for m in old if F.counts(m)])
    if len(every):
        every = every[every.ticker.isin(active)]
        every = every.assign(seen=every.ticker.map(active), day=every["at"].dt.tz_convert(None).dt.normalize())
        busy = every[(every.day >= pd.Timestamp(start.date())) & (every.asked > 0)].day.value_counts()
        if len(busy):
            t = datetime(*busy.index[0].timetuple()[:3], 17, 5, tzinfo=timezone.utc)
            real, mine = F.today_rows(today, old, t), F.first(every[every.day == busy.index[0]])
            if list(real.ticker) != list(mine.ticker) or not np.allclose(real[S.COLS[1:]], mine[S.COLS[1:]]):
                raise SystemExit("the dry run and the real round don't agree")
    had, n, left, calls = set(), collections.Counter(), collections.Counter(), set()
    by = {m["ticker"]: m for m in today}
    for k in range(days):
        t = start + timedelta(days=k)
        d = F.first(every[every.day == pd.Timestamp(t.date())]) if len(every) else every
        d = d[~d.ticker.isin(had)].reset_index(drop=True).assign(price=lambda x: S.logit(x.seen.to_numpy(float))) if len(d) else d
        if not len(d):
            continue
        ch = F.chances(d, curve)
        had, calls = had | set(d.ticker), calls | set(d.event)
        for i, x in enumerate(d.itertuples()):
            m = by[x.ticker]
            bid, ask = num(m, "yes_bid_dollars"), num(m, "yes_ask_dollars")
            offers = lambda: {"yes": [(ask, 50.0)] if 0 < ask < 1 else [], "no": [(round(1 - bid, 4), 50.0)] if bid > 0 else []}
            n["questions"] += 1
            n["about companies"] += "EARN" in x.ticker
            left[int(x.left)] += 1
            for a in F.ARMS:
                got = F.offer(ch[a][i], x.seen, offers)
                n[f"bets, {a}"] += bool(got)
                n[f"of them on no, {a}"] += bool(got) and got["side"] == "no"
    return dict(n) | {"calls": len(calls), "days left at the look": {str(k): v for k, v in sorted(left.items())}}


def main(got=None, know=None):
    know = know or json.loads(F.CURVE.read_text(encoding="utf-8"))
    today, old = got or W.questions(W.series())
    gone, start = set(know["gone"]), datetime(2027, 1, 4, 17, 5, tzinfo=timezone.utc)
    back = [m for m in today if series(m) in gone]
    today, old = [m for m in today if series(m) not in gone], [m for m in old if series(m) not in gone]
    print("::notice::DRY listed", json.dumps(lists(today, old, pd.Timestamp(datetime.now(timezone.utc).date()))))
    print("::notice::DRY left out by the rule for kinds gone since 1 December, though open again:", len(back), "questions of", len({series(m) for m in back}), "kinds")
    print("::notice::DRY rounds, only what traded in the last 24 hours", json.dumps(rounds(today, old, know["curve"], start)))
    print("::notice::DRY rounds, if whatever has ever traded trades again in time", json.dumps(rounds([{**m, "volume_24h_fp": "1"} if num(m, "volume_fp") else m for m in today], old, know["curve"], start)))


if __name__ == "__main__":
    main()
