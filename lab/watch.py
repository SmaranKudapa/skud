"""The watch list: ideas that came close, followed from today on with the rules they were tested with.

Started on 23 December 2026. Nothing is bought here. The practice accounts (skud/lives.py) do put a little into these picks. Each pick and its lookalikes are written down and saved on the data
branch BEFORE the day it would be bought, and are never changed after. What happens next can't have been fitted to anything.

december   december.py: down 30% or more on the fifth-last trading day of the year, followed for 20 trading days.
spinoffs   spinoffs.py: split-off companies that have traded for 60 days, followed for 126.
monthend   monthend.py: whichever of SPY and TLT did worse, from the fifth-last close of the month to the last.
switch     Always holds SPY, except that it moves to TLT for those four days in months when month-end picks TLT. Added 23 December 2026, starting
           at the close of 24 December. Costs 0.1% for every sale and purchase, so 0.4% a round trip, and is compared with just holding SPY.
           It was thought of after seeing month-end's results, so the past can't test it. From 2003 to 2022 it would have made about 0.8% a year
           more than SPY after costs. That needs years of watching to tell from luck.

dips       dips.py: sharp dips in ten big funds, bought the next morning, at most three at once. Added 23 December 2026 after it passed every check
           but luck (2 in 100, and it needs 1). Starts with buys from the morning of 28 December. After its 0.05% costs each way, with interest
           left out, and compared with holding SPY for a quarter of the money, since that is how much it uses on average.

longer     longer.py: long government bonds from the fourth-last close of every month to the last, against SPY over the same days. Added 25 December
           2026 after it passed every check in the research years and missed luck and SPY in the hidden ones. After 0.05% each way.

fresh      Five of 32 industry funds: strongest over the last year but not over the year before, a part of the money moved every day over 21 days. Added 30 December
           2026, starting at the close of 31 December. It is the part of the century mill's first pass that held up when attacked (stress.py): among 49
           industries 4.7% a year ahead since 2000. In funds that exist it was only 0.6% since 2008, so little is expected. After 0.05% each way, against
           holding all 32 in equal parts. Prices from Alpaca.

python -m lab.watch   safe to run as often as you like
"""
import json
import os
from datetime import datetime
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

from skud import big
from skud.alpaca import keys, sign_in
from skud.store import ROOT, now

from . import december, dips, hub, insiders as L, longer, monthend, pickmill, spinoffs, stress, timing as T

BEGAN, BOOK, SHOWN = pd.Timestamp("2026-12-23"), ROOT / "data" / "watch.json", ROOT / "site" / "watch.json"
HOLD = {"december": december.HOLD, "spinoffs": spinoffs.HOLD}
SWITCH = pd.Timestamp("2026-12-24")
DIPS, SHARE = pd.Timestamp("2026-12-28"), 0.25
NEWLY = pd.Timestamp("2026-12-31")
CATALOGUE, NEW = "datasets/open-edgar-sec/filing-catalog", "0002040000"                         # companies the SEC first numbered in 2024 or later


def closed(year):
    """Days the New York exchange is closed."""
    from pandas.tseries.holiday import AbstractHolidayCalendar, GoodFriday, Holiday, USLaborDay, USMartinLutherKingJr, USMemorialDay, USPresidentsDay, USThanksgivingDay, nearest_workday, sunday_to_monday

    class NYSE(AbstractHolidayCalendar):
        rules = [Holiday("New Year", month=1, day=1, observance=sunday_to_monday), USMartinLutherKingJr, USPresidentsDay, GoodFriday, USMemorialDay, Holiday("Juneteenth", month=6, day=19, observance=nearest_workday),
                 Holiday("July 4", month=7, day=4, observance=nearest_workday), USLaborDay, USThanksgivingDay, Holiday("Christmas", month=12, day=25, observance=nearest_workday)]
    return NYSE().holidays(f"{year}-01-01", f"{year}-12-31")


def month(day):
    """Every trading day of that day's month."""
    a = pd.Timestamp(day).replace(day=1)
    b = pd.bdate_range(a, a + pd.offsets.MonthEnd(0))
    return b.difference(closed(a.year))


def write_down(book, idea, close, dollars, events, shun=None):
    """Adds picks with their lookalikes, once, and only while the day they would be bought is still ahead."""
    m, days = L.measures(close, dollars), close.index
    have, cols, avoid = {(p["symbol"], p["decided"]) for p in book if p["idea"] == idea}, {s: j for j, s in enumerate(close.columns)}, None if shun is None else np.asarray(close.columns.isin(shun))
    for s, day in zip(events.symbol, events.filed):
        t, j = days.get_loc(day), cols[s]
        if day < BEGAN or t != len(days) - 1 or (s, str(day.date())) in have or t < 60 or not m[4][t, j] >= L.LIQUID:
            continue
        near = L.lookalikes(m, t, j, L.LIQUID, avoid)
        if len(near) >= 10:
            book.append({"idea": idea, "symbol": s, "decided": str(day.date()), "written": now(), "like": [close.columns[k] for k in near]})


def follow(book, close):
    """Fills in how every pick has done since it would have been bought."""
    R = close.pct_change(fill_method=None).clip(-.5, .5)
    for p in book:
        if p["idea"] not in HOLD or p.get("done") or p["symbol"] not in close:
            continue
        t = close.index.get_indexer([pd.Timestamp(p["decided"])])[0]
        if t < 0 or t + 2 >= len(close):
            continue
        r = R.iloc[t + 2:t + 2 + HOLD[p["idea"]]]
        mine = r[p["symbol"]]
        end = len(mine) if mine.notna().all() else int(np.argmax(mine.isna().to_numpy()))          # gone from the market: out at the last price
        like = r[[s for s in p["like"] if s in r]].iloc[:end].mean(axis=1)
        p |= {"days": end, "gain": round(float(np.prod(1 + mine.iloc[:end]) - 1), 4), "ahead": round(float(np.prod(1 + mine.iloc[:end]) - np.prod(1 + like)), 4),
              "done": bool(len(mine) == HOLD[p["idea"]] or end < len(mine))}


def month_end(book, close, today):
    """close: SPY and TLT up to the latest close. Writes down the choice on the sixth-last trading day and follows it to the last."""
    last = close.index[-1]
    m = month(last)
    if len(m) >= 15 and last == m[-monthend.LAST] and last >= BEGAN and not any(p["idea"] == "monthend" and p["decided"] == str(last.date()) for p in book):
        worse, gap = monthend.choice(close[close.index < m[0]].iloc[-1], close.iloc[-1])
        book.append({"idea": "monthend", "symbol": worse.upper() if gap >= monthend.GAP else None, "decided": str(last.date()), "written": now(), "gap": round(gap, 4)})
    for p in book:
        if p["idea"] != "monthend" or p.get("done") or not p["symbol"]:
            continue
        held = month(p["decided"])[-monthend.LAST + 1:]                                         # bought at the first of these closes
        got = close[close.index.isin(held)]
        if len(got) > 1:
            g = got.iloc[-1] / got.iloc[0] - 1
            mine, other = g[p["symbol"].lower()], g["tlt" if p["symbol"] == "SPY" else "spy"]
            p |= {"days": len(got) - 1, "gain": round(float(mine), 4), "ahead": round(float(mine - other), 4), "done": bool(len(got) == len(held))}


def switching(book, close):
    """The switch idea since it began: its gain and SPY's. Worked out again each time from month-end picks that were written down in advance."""
    c = close[close.index >= SWITCH]
    if len(c) < 2:
        return None
    r, mine, used = c.pct_change().fillna(0), None, 0
    on = pd.Series(0, c.index)
    for p in book:
        if p["idea"] == "monthend" and p["symbol"] == "TLT":
            held = month(p["decided"])[-monthend.LAST + 1:]
            on[(c.index > held[0]) & (c.index <= held[-1])] = 1                                 # earns bonds' return after the first of these closes
            used += int((c.index >= held[0]).any())
    fee = 2 * monthend.C.COST * on.diff().abs().fillna(0)
    mine = float((1 + r["spy"].where(on == 0, r["tlt"]) - fee).prod() - 1)
    spy = float((1 + r["spy"]).prod() - 1)
    return {"days": len(c) - 1, "gain": round(mine, 4), "ahead": round(mine - spy, 4), "used": used}


def last_days(close):
    """Long government bonds in the last three days of every month since December 2026 (longer.py)."""
    got = []
    for m in sorted({str(d.date())[:7] for d in close.index if d >= pd.Timestamp("2026-12-25")}):
        c = close[close.index.isin(month(m + "-01")[-longer.HOLD - 1:])]
        if len(c) > 1:
            g = c.iloc[-1] / c.iloc[0] - 1
            got.append((g["tlt"] - 2 * longer.COST, g["tlt"] - 2 * longer.COST - g["spy"]))
    return {"used": len(got), "gain": round(float(np.mean([g for g, _ in got])), 4), "ahead": round(float(np.mean([a for _, a in got])), 4)} if got else None


def newly_strong(c):
    """The fresh rule since it began. c: closes of its funds with dividends counted, two and a half years of them."""
    p = pickmill.held({**stress.rule(stress.FRESH, best=5), "funds": list(c)}, {f: pd.DataFrame({k: c[f] for k in "ohlc"}) for f in c})
    now_ = [f.upper() for f in p.iloc[-1].sort_values(ascending=False).index[:5] if p.iloc[-1][f] > 0]
    k = c.index > NEWLY
    if not k.any():
        return {"used": 0, "ahead": None, "gain": None, "now": now_}
    r = c.pct_change(fill_method=None).fillna(0)
    p = p.mul((p.index > NEWLY).astype(float), axis=0)
    own = (p * r).sum(axis=1) - p.diff().abs().sum(axis=1).fillna(0) * pickmill.F.COST
    g, usual = float((1 + own[k]).prod() - 1), float((1 + r[k].mean(axis=1)).prod() - 1)
    return {"used": int(k.sum()), "gain": round(g, 4), "ahead": round(g - usual, 4), "now": now_}


def fresh_funds(host, headers, today):
    """Prices for newly_strong. If they can't be had, the rest of the list goes on without it."""
    try:
        end = str((today - pd.Timedelta(days=1)).date())
        c = big.table(big.pull(host, headers, [f.upper() for f in stress.FUNDS], str((today - pd.Timedelta(days=950)).date()), end, end), "c").astype(float)
        c = c[c.notna().sum(axis=1) > 25].ffill(limit=3)
        c.columns = [f.lower() for f in c]
        return newly_strong(c.dropna(axis=1, thresh=520))
    except Exception as e:
        print("::warning::newly strong industries:", repr(e)[:200])


def dipping(o, c):
    """The dips rule since it began. o, c: opens and closes of its funds, with a year before the start for the averages."""
    W, r = dips.book(c), o.pct_change(fill_method=None).fillna(0)
    now_ = [s.upper() for s in W.columns[W.iloc[-1] > 0]] if W.index[-1] >= DIPS else []
    W = W.where(W.index.to_series() >= DIPS, 0)
    E_ = W.shift(1).fillna(0)                                                                  # what is earned from one opening to the next
    after = o.index > DIPS
    if not after.any():
        return {"used": 0, "ahead": None, "gain": None, "now": now_}
    own = (E_ * r).sum(axis=1) - W.diff().abs().sum(axis=1).shift(1).fillna(0) * dips.COST
    g, spy = float((1 + own[after]).prod() - 1), float((1 + SHARE * r["spy"][after]).prod() - 1)
    return {"used": int(((W > 0) & (W.shift(1).fillna(0) == 0)).sum().sum()), "gain": round(g, 4), "ahead": round(g - spy, 4), "now": now_}


def forms():
    """{ticker: day of its Form 10-12B} for companies the SEC first numbered since 2024."""
    import pyarrow.parquet as pq
    name, got = CATALOGUE.removeprefix("datasets/"), []
    for f in reversed([f for f in hub.files(name) if f.startswith("filing_targets/")]):
        d = pq.read_table(hub.grab(CATALOGUE, f, L.CACHE / "forms.parquet"), columns=["source_cik", "form", "filing_date"]).to_pandas()
        got.append(d[d.form == "10-12B"])
        if d.source_cik.min() < NEW:
            break
    d = pd.concat(got).groupby("source_cik").filing_date.min()
    who = pq.read_table(hub.grab(CATALOGUE, "company_profiles.parquet", L.CACHE / "who.parquet"), columns=["cik", "listings"]).to_pandas().set_index("cik").listings
    return pd.Series({t: pd.Timestamp(day) for c, day in d.items() if c in who.index for x in who[c][:1] if x["exchange"] in ("NYSE", "Nasdaq", "CBOE") and (t := hub.ticker(x["ticker"]))}, dtype="datetime64[ns]")


def waiting(close, form):
    """Split-off companies still in their first 60 trading days: [ticker, trading days to go]."""
    out = []
    for s in form.index.intersection(close.columns):
        there = close[s].notna().to_numpy()
        k = int(np.argmax(there))
        if there[k] and k >= 5 and pd.Timedelta(0) <= close.index[k] - form[s] <= pd.Timedelta(days=spinoffs.SOON) and k + spinoffs.WAIT > len(close) - 1:
            out.append([s, int(k + spinoffs.WAIT - len(close) + 1)])
    return sorted(out, key=lambda x: x[1])


def summary(book, wait, today, switch=None, dip=None, bonds=None, fresh=None):
    """What the dashboard shows."""
    out = []
    for idea, name, vs in (("december", "Stocks dumped in December", "similar stocks"), ("spinoffs", "Companies split off", "similar stocks"), ("monthend", "Month-end pension buying", "the other one")):
        mine = [p for p in book if p["idea"] == idea and p["symbol"]]
        moved = [p for p in mine if p.get("days")]
        out.append({"id": idea, "name": name, "vs": vs, "picks": len(mine), "following": sum(not p.get("done") for p in mine), "done": sum(bool(p.get("done")) for p in mine),
                    "ahead": float(np.mean([p["ahead"] for p in moved])) if moved else None, "gain": float(np.mean([p["gain"] for p in moved])) if moved else None,
                    "names": [[p["symbol"], p["decided"], p.get("ahead")] for p in mine[-12:]], "next": plan(idea, book, wait, today)})
    w = switch or {"used": 0, "ahead": None, "gain": None}
    out.append({"id": "switch", "name": "SPY, switching at month-end", "vs": "SPY", "unit": "switch" if w["used"] == 1 else "switches", "picks": w["used"], "following": 1, "done": 0, "ahead": w["ahead"], "gain": w["gain"], "names": [],
                "next": f"Starts at the close on {SWITCH:%B} {SWITCH.day}" if today < SWITCH else "Switches if bonds fall 2% behind by late in the month"})
    v = dip or {"used": 0, "ahead": None, "gain": None, "now": []}
    out.append({"id": "dips", "name": "Sharp dips in big funds", "vs": "a quarter in SPY", "unit": "buy" if v["used"] == 1 else "buys", "picks": v["used"], "following": 1, "done": 0, "ahead": v["ahead"], "gain": v["gain"], "names": [],
                "next": "Holding " + ", ".join(v["now"]) if v["now"] else f"Starts on {DIPS:%B} {DIPS.day}" if today < DIPS else "Waiting for a dip"})
    b, m = bonds or {"used": 0, "ahead": None, "gain": None}, month(today)
    m = m if today < m[-1] else month(m[0] + pd.offsets.MonthBegin(1))
    out.append({"id": "longer", "name": "Long bonds, last days of a month", "vs": "SPY", "unit": "month" if b["used"] == 1 else "months", "picks": b["used"], "following": 1, "done": 0, "ahead": b["ahead"], "gain": b["gain"], "names": [],
                "next": f"From {m[-longer.HOLD - 1]:%B} {m[-longer.HOLD - 1].day} to {m[-1]:%B} {m[-1].day}"})
    n = fresh or {"used": 0, "ahead": None, "gain": None, "now": []}
    out.append({"id": "fresh", "name": "Newly strong industries", "vs": "all 32 industry funds", "unit": "day" if n["used"] == 1 else "days", "picks": n["used"], "following": 1, "done": 0, "ahead": n["ahead"], "gain": n["gain"], "names": [],
                "next": "Holding mostly " + ", ".join(n["now"]) if n["now"] else "No prices today"})
    return {"at": now(), "since": str(BEGAN.date()), "ideas": out}


def plan(idea, book, wait, today):
    """One plain line about what comes next."""
    say = lambda d: f"{d:%B} {d.day}"
    if idea == "spinoffs":
        return "Next: " + ", ".join(f"{s} in {n} trading day{'s' if n > 1 else ''}" for s, n in wait[:3]) if wait else "None waiting"
    if idea == "december":
        y = today.year if today <= month(f"{today.year}-12-01")[-december.DAY] else today.year + 1
        d = month(f"{y}-12-01")
        return f"Picks after the close on {say(d[-december.DAY])}" + ("" if y == today.year else f", {y}")
    m = month(today)
    now_ = [p for p in book if p["idea"] == "monthend" and p["decided"] == str(m[-monthend.LAST].date())]
    if today > m[-monthend.LAST] or now_:
        if now_ and today <= m[-1]:
            p = now_[0]
            return f"This month: {p['symbol']}, from {say(m[-monthend.LAST + 1])} to {say(m[-1])}" if p["symbol"] else "No pick this month: stocks and bonds are too close"
        m = month(m[0] + pd.offsets.MonthBegin(1))
    return f"Decides after the close on {say(m[-monthend.LAST])}"


def main():
    here = datetime.now(ZoneInfo("America/New_York"))
    today = pd.Timestamp(here.date())
    L.CACHE.mkdir(exist_ok=True)
    state = json.loads(BOOK.read_text()) if BOOK.exists() else {"picks": [], "waiting": []}
    book = state["picks"]
    close = pd.concat({k: T.tiingo(k, os.environ["TIINGO_KEY"].strip(), str(min(today - pd.Timedelta(days=100), BEGAN - pd.Timedelta(days=60)).date())) for k in ("spy", "tlt")}, axis=1).dropna()
    month_end(book, close, today)
    print("latest close from Tiingo:", close.index[-1].date(), "| month end:", [p for p in book if p["idea"] == "monthend"])

    host, headers = sign_in(*keys())
    names, form = hub.calendar("announcements"), forms()
    when = pd.to_datetime(names.announced_date_et).dt.year
    last = today                                                                                # prices up to yesterday: the same day's are refused
    for y in sorted({today.year, *(int(p["decided"][:4]) for p in book if p["idea"] in HOLD and not p.get("done"))}):
        f = L.CACHE / f"prices-{y}.pkl"
        f.unlink(missing_ok=True)
        mine = set(names.symbol[when == y])
        c, d = L.prices(y, sorted(mine | set(names.symbol[when == y - 1]) | set(form.index) | {s for p in book if p["idea"] in HOLD for s in [p["symbol"], *p["like"]]}), host, headers, last, (7, 31))
        full = c.notna().sum(axis=1) > .5 * c.notna().sum(axis=1).max()
        c, d = c[full], d[full]
        print(y, c.shape, "latest close", c.index[-1].date(), flush=True)
        if y == today.year or c.index[-1].year == y:
            b = month(f"{y}-12-01")[-december.DAY]
            if c.index[-1] == b:
                ev, losers = december.signals(c[[s for s in c if s in mine]], y, b)
                write_down(book, "december", c, d, ev[december.LEVELS[2]], losers)
            write_down(book, "spinoffs", c, d, spinoffs.signals(c, y, form)["Split off"])
            state["waiting"] = waiting(c, form)
        follow([p for p in book if int(p["decided"][:4]) == y], c)
    key, start = os.environ["TIINGO_KEY"].strip(), str((min(today, DIPS) - pd.Timedelta(days=420)).date())
    got = {f: dips.both(f, key, start) for f in dips.FUNDS}
    o, c = (pd.DataFrame({f: got[f][k] for f in dips.FUNDS}).dropna() for k in (0, 1))
    BOOK.write_text(json.dumps(state, separators=(",", ":")))
    SHOWN.write_text(json.dumps(summary(book, state["waiting"], today, switching(book, close), dipping(o, c), last_days(close), fresh_funds(host, headers, today)), separators=(",", ":")))
    print(SHOWN.read_text()[:3000])


def only_busy(e, now=None):
    """True if the price source just wants us to come back later and the last look is less than 36 hours old. There are four looks a day, so missing one changes nothing. Anything else, or a longer silence, is a real failure."""
    if getattr(e, "code", None) != 429 or not SHOWN.exists():
        return False
    at = datetime.fromisoformat(json.loads(SHOWN.read_text())["at"].replace("Z", "+00:00"))
    return (now or datetime.now(at.tzinfo)) - at < pd.Timedelta(hours=36)


if __name__ == "__main__":
    try:
        main()
    except OSError as e:
        if not only_busy(e):
            raise
        print("::notice::The price source is busy. The next look will catch up.")
