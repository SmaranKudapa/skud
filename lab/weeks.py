"""Prediction markets: numbers of the week that are half known before betting ends, four kinds in one test.

Written down on 31 December 2026, before any price was compared with any result. Nothing below may be changed after seeing one.

Question            "Will power in north Texas cost more than $30 on average this week?" (three hubs of ERCOT and MISO's Indiana hub), "Will the Treasury hold more than $900 billion on Friday?", "Will the strongest wind of
                    the week in Boston reach 39 miles an hour?" (eight cities), "Will more than 280 ships pass the Suez Canal this week?" (seven passages).
Research            Totals of the month all settle on one night, so totals.py will need years. These settle on Fridays, Mondays, Sundays and Tuesdays. Sums that are partly known did best among all our ideas (airports.py).
Why it might work   It takes two or three sources and a sum. Tomorrow's power is already sold today, and for the hours it covers that price is the best guess there is.
Why it might not    Whoever bets on power prices may well do so for a living. Little is on offer in wind and power, so few bets may be filled. ships.py, the same rule on older weeks, came out only 3 cents ahead on 59 bets.
Left out            Hormuz: PortWatch counts its old days again, and today's numbers agree with only 94% of the answers. PJM's hubs: no free source of their real-time prices. Airports day by day lost (screened.py), pump prices
                    lost (pump.py). Oil stocks and jobless claims: nothing free says more than last week's number does.
Data                Power: ERCOT's public price pages and MISO's daily files. Cash: the Daily Treasury Statement. Wind: the stations' daily climate reports and the National Blend's evening forecast, from Iowa State University.
                    Ships: IMF PortWatch. Checked on 31 December 2026: power equal to the cent in 36 of 40 weeks, the other four in the week the clocks changed. Yes or no right for 154 of 154 answers on cash, 140 of 140 on wind
                    and 759 of 759 on ships. If a kind ever falls under 97%, the whole test stops without a result.
Forecast            Power: hours that are over at their real price, hours already sold at the day-ahead price, and the rest like the last day that is sold. Cash: the last statement, plus for each day to come the average of three
                    guesses: the same day one to three years ago, the same place in the month in the last two years, the same weekday in the last eight weeks. Wind: the strongest so far and, for the days left, a straight line
                    through forecast and truth. Ships: as in ships.py.
Chances             One rule for all: the same forecast made in the weeks before (52, for ships 26, for cash 104, at least 26) and how far off it was, put on this week's, smoothed by 0.3 of their usual spread.
Bet                 Power on Tuesday, Wednesday and Thursday, 20:00 UTC. Cash on Thursday and Friday, 17:00. Wind on Thursday and Friday, 22:00. Ships on Wednesday, 17:00. The first of these times that gives a bet is taken. One a
                    question, 8 cents too cheap after fees, limit leaving 5, filled within a day.
What hangs together One cold front moves the wind in three cities and the price of power in two states. So all bets of a week, Monday to Sunday, are one round.
Months              Research: everything since October 2026 up to 31 March 2027, ships only from 24 December 2026, because ships.py has seen the weeks before. Proof: from 1 April 2027, for a year, judged by fresh.py.
                    Until 1 April 2027 a run says only how many bets there are, never how they went.
Everything else     Fees as in bets.py. Private as in later.py.

python -m lab.weeks    safe to run as often as you like
"""
import json
import re
import time
import urllib.error

import numpy as np
import pandas as pd
from pandas.tseries.holiday import USFederalHolidayCalendar

from . import bets as B, fresh as F, heat, later, ships
from .insiders import CACHE

DAY, HOUR, LEAST = pd.Timedelta(days=1), pd.Timedelta(hours=1), 26
FIRST, SPLIT, SHIPS = pd.Timestamp("2026-10-01", tz="UTC"), pd.Timestamp("2027-04-01", tz="UTC"), pd.Timestamp("2026-12-24", tz="UTC")
HUB = {"KXERCOTNORTHW": "HB_NORTH", "KXERCOTHOUW": "HB_HOUSTON", "KXERCOTWESTW": "HB_WEST", "KXMISOINDW": "INDIANA.HUB"}
WIND = {"KXWINDSPEEDSFO": ("KSFO", "US/Pacific"), "KXWINDSPEEDSEA": ("KSEA", "US/Pacific"), "KXWINDSPEEDNYC": ("KNYC", "US/Eastern"), "KXWINDSPEEDMIN": ("KMSP", "US/Central"), "KXWINDSPEEDLV": ("KLAS", "US/Pacific"),
        "KXWINDSPEEDDAL": ("KDFW", "US/Central"), "KXWINDSPEEDCHI": ("KORD", "US/Central"), "KXWINDSPEEDBOS": ("KBOS", "US/Eastern")}
PASSAGE = {k: v for k, v in ships.PLACES.items() if v != "Strait of Hormuz"}
KINDS = {"power": "Power prices", "cash": "The Treasury's cash", "wind": "Strongest wind", "ships": "Ships"}
CASH = "https://api.fiscaldata.treasury.gov/services/api/fiscal_service/v1/accounting/dts/operating_cash_balance?filter=record_date:gte:2021-10-01&page%5Bsize%5D=10000"


def kind_of(series):
    return "power" if series in HUB else "wind" if series in WIND else "ships" if series in PASSAGE else "cash" if series == "KXTGAW" else None


def utc(day, hour, zone):
    return (day + pd.Timedelta(hours=hour)).tz_localize(zone).tz_convert("UTC")


# ---- power

def ercot_page(html, day):
    """One day of prices by hour. A quarter of an hour that is missing at the end is a day that isn't over."""
    rows = [re.findall(r"<t[dh][^>]*>\s*(.*?)\s*</t[dh]>", r, re.S) for r in re.findall(r"<tr.*?</tr>", html, re.S)]
    rows = [r for r in rows if len(r) > 5]
    if len(rows) < 2:
        return pd.DataFrame()
    at = [rows[0].index(h) for h in list(HUB.values())[:3]]
    d = pd.DataFrame([[float(r[i]) for i in at] for r in rows[1:]], columns=list(HUB.values())[:3])
    hours = (utc(day + DAY, 0, "US/Central") - utc(day, 0, "US/Central")) / HOUR
    step = pd.Timedelta(minutes=15) if len(d) > hours else HOUR
    d.index = utc(day, 0, "US/Central") + step * np.arange(len(d))
    return d.resample("h").mean() if len(d) * step >= hours * HOUR else pd.DataFrame()


def miso_file(text, day):
    row = next((x.split(",") for x in text.splitlines() if x.startswith("INDIANA.HUB") and ",LMP," in x), None)
    if not row or len(row) < 27:
        return pd.DataFrame()
    return pd.DataFrame({"INDIANA.HUB": [float(x) for x in row[3:27]]}, index=utc(day, 0, "Etc/GMT+5") + HOUR * np.arange(24))


def prices(first, last):
    """Real and day-ahead prices by hour for all hubs. What was read once is kept, so later runs only ask for new days."""
    f = CACHE / "weeks-power.parquet"
    old = pd.read_parquet(f) if f.exists() else pd.DataFrame(columns=["source", "kind", "day", "hub", "t", "x"])
    have, new = set(zip(old.source, old.kind, old.day)), []
    plan = {("ercot", "real"): (["https://www.ercot.com/content/cdr/html/{:%Y%m%d}_real_time_spp.html"], ercot_page), ("ercot", "ahead"): (["https://www.ercot.com/content/cdr/html/{:%Y%m%d}_dam_spp.html"], ercot_page),
            ("miso", "real"): (["https://docs.misoenergy.org/marketreports/{:%Y%m%d}_rt_lmp_final.csv", "https://docs.misoenergy.org/marketreports/{:%Y%m%d}_rt_lmp_prelim.csv"], miso_file),
            ("miso", "ahead"): (["https://docs.misoenergy.org/marketreports/{:%Y%m%d}_da_expost_lmp.csv"], miso_file)}
    for day in pd.date_range(first, last):
        for (source, kind), (urls, read) in plan.items():
            if (source, kind, day) in have:
                continue
            for k, u in enumerate(urls):
                try:
                    d = read(heat.get(u.format(day)), day)
                except urllib.error.HTTPError as e:
                    if e.code != 404:
                        raise
                    continue
                time.sleep(.3)
                if len(d):
                    d = d.rename_axis("t").reset_index().melt("t", var_name="hub", value_name="x").assign(source=source, kind=kind, day=day, sure=k == 0)
                    new.append(d)
                    break
    d = pd.concat([x for x in [old, *new] if len(x)])
    CACHE.mkdir(exist_ok=True)
    d[d.sure.astype(bool)].drop(columns="sure").assign(sure=True).to_parquet(f)                      # early versions are asked for again
    wide = lambda k: d[d.kind == k].drop_duplicates(["hub", "t"], keep="last").pivot(index="t", columns="hub", values="x").sort_index()
    return wide("real"), wide("ahead")


def week_hours(friday):
    return pd.date_range(utc(friday - 7 * DAY, 17, "US/Eastern"), utc(friday, 17, "US/Eastern"), freq="h", inclusive="left")


def power_guess(real, ahead, hub, friday, look):
    """The week's average as it looks at 20:00 UTC on `look`: known up to the evening before (MISO: a day less), day-ahead prices up to the end of tomorrow."""
    zone, late = ("Etc/GMT+5", 1) if hub == "INDIANA.HUB" else ("US/Central", 0)
    a, b, h = utc(look - late * DAY, 0, zone), utc(look + 2 * DAY, 0, zone), week_hours(friday)
    r, d = real[hub], ahead[hub]
    known, sold, rest = r.reindex(h[h < a]), d.reindex(h[(h >= a) & (h < b)]), h[h >= b]
    last = d[(d.index >= b - DAY) & (d.index < b)]
    if known.isna().mean() > .05 or sold.isna().mean() > .1 or len(last) < 23:                      # one page is missing on the day the clocks change
        return np.nan
    like = last.groupby(last.index.hour).mean().reindex(rest.hour).fillna(last.mean())
    return float((known.fillna(known.mean()).sum() + sold.fillna(sold.mean()).sum() + like.sum()) / len(h))


def power(real, ahead, hub, friday, look, weeks=52):
    """The averages this week can still reach."""
    now, back, miss = power_guess(real, ahead, hub, friday, look), friday - look, []
    for k in range(1, weeks + 1):
        f = friday - 7 * k * DAY
        g, x = power_guess(real, ahead, hub, f, f - back), real[hub].reindex(week_hours(f))
        if g > 1 and x.notna().mean() > .95 and week_hours(f)[-1] < utc(look, 0, "UTC") - DAY:
            miss.append(x.mean() / g)
    return now * np.array(miss) if len(miss) >= LEAST and np.isfinite(now) else None


# ---- the Treasury's cash

def balance():
    d = pd.DataFrame(json.loads(heat.get(CASH))["data"])
    a, b = d[d.account_type == "Treasury General Account (TGA) Closing Balance"], d[d.account_type == "Treasury General Account (TGA)"]
    x = pd.concat([pd.Series(pd.to_numeric(b.close_today_bal, errors="coerce").to_numpy(), pd.to_datetime(b.record_date)), pd.Series(pd.to_numeric(a.open_today_bal, errors="coerce").to_numpy(), pd.to_datetime(a.record_date))])
    return x.dropna().groupby(level=0).last().sort_index() / 1000


def open_days(a, b):
    off = USFederalHolidayCalendar().holidays(a, b)
    return pd.DatetimeIndex([d for d in pd.date_range(a, b, freq="B") if d not in off])


def cash_table(s):
    """For each business day up to two weeks after the last one: change, places in the month from both ends, weekday."""
    ahead = open_days(s.index[-1] + DAY, s.index[-1] + 14 * DAY)
    days = s.index.append(ahead)
    whole = open_days(days[0].replace(day=1), days[-1] + pd.offsets.MonthEnd(1)).union(s.index)
    m = pd.Series(0, whole).groupby([whole.year, whole.month])
    t = pd.DataFrame({"start": m.cumcount(), "end": m.cumcount(ascending=False)}, index=whole).reindex(days)
    return t.assign(change=s.diff().reindex(days), weekday=days.day_of_week)


def cash_guess(s, t, target, at):
    """The balance on `target` as it looks at `at`. A statement is out at 21:30 UTC on the next business day."""
    days = t.index
    out = pd.Series(days[1:], days[:-1]).reindex(s.index)
    known = s[(out + pd.Timedelta(hours=21.5) < at).to_numpy()]
    if len(known) < 300:
        return np.nan
    total, past = known.iloc[-1], t[t.index <= known.index[-1]]
    for d in days[(days > known.index[-1]) & (days <= target)]:
        years = [past.change.get(d - k * 364 * DAY, np.nan) for k in (1, 2, 3)]
        side = "start" if t.start[d] <= t.end[d] else "end"
        place, week = past.tail(520), past.tail(40)
        place, week = place.change[place[side] == t[side][d]], week.change[week.weekday == t.weekday[d]]
        total += np.nanmean([np.nanmean(years) if np.isfinite(years).any() else np.nan, place.median() if len(place) > 5 else np.nan, week.median()])
    return float(total)


def cash(s, target, at, weeks=104):
    t = cash_table(s[s.index < at.normalize()])
    now, miss = cash_guess(s, t, target, at), []
    for k in range(1, weeks + 1):
        d = target - 7 * k * DAY
        true = s[(s.index <= d) & (s.index > d - 5 * DAY)]
        g = cash_guess(s, t, d, at - 7 * k * DAY)
        if len(true) and d + 5 * DAY < at and np.isfinite(g):
            miss.append(true.iloc[-1] - g)
    return now + np.array(miss) if len(miss) >= LEAST and np.isfinite(now) else None


# ---- wind

def wind_data(station, zone, now):
    """The strongest wind of each day in miles an hour, and what the evening forecasts said, by days ahead."""
    r = [x for y in range(2025, now.year + 1) for x in json.loads(heat.get(f"{heat.IEM}/json/cli.py?station={station}&year={y}"))["results"]]
    w = pd.Series(pd.to_numeric(pd.Series([x["highest_wind_speed"] for x in r]), errors="coerce").to_numpy(float), pd.to_datetime([x["valid"] for x in r]))
    import io
    parts = []
    for a in pd.date_range("2025-07-01", now, freq="184D"):
        text = heat.get(f"{heat.IEM}/cgi-bin/request/mos.py?station={station}&model=NBS&sts={a:%Y-%m-%d}T00:00Z&ets={a + 184 * DAY:%Y-%m-%d}T00:00Z&format=csv")
        if "runtime" in text[:200]:
            d = pd.read_csv(io.StringIO(text), low_memory=False)
            parts.append(d[d.runtime.str[11:13].isin(["18", "19"])].reindex(columns=["runtime", "ftime", "wsp"]))
        time.sleep(1)
    return w[~w.index.duplicated(keep="last")].sort_index(), strongest(pd.concat(parts), zone)


def strongest(d, zone):
    d = d.assign(wsp=pd.to_numeric(d.wsp, errors="coerce")).dropna(subset=["wsp"])
    run, t = pd.to_datetime(d.runtime, utc=True).dt.tz_convert(None).dt.normalize(), pd.to_datetime(d.ftime, utc=True).dt.tz_convert(zone).dt.tz_localize(None).dt.normalize()
    return (d.wsp.groupby([(t - run).dt.days.rename("lead"), t.rename("day")]).max() * 1.15078).unstack("lead").reindex(columns=[1, 2, 3])


def wind(w, f, sunday, look, weeks=52):
    """The strongest winds this week can still reach. The day of the look counts as not yet known and has the forecast of the evening before."""
    days = pd.date_range(look, sunday)
    said = lambda back: np.array([f[max(k, 1)].get(d - back, np.nan) for k, d in enumerate(days)])
    x, y = [], []
    for k in range(1, weeks + 1):
        a, b = said(7 * k * DAY), w.reindex(days - 7 * k * DAY).to_numpy()
        if np.isfinite(a).all() and np.isfinite(b).all():
            x.append(a), y.append(b)
    known, now = w.reindex(pd.date_range(sunday - 6 * DAY, look - DAY)), said(0 * DAY)
    if len(x) < LEAST or known.isna().any() or not np.isfinite(now).all():
        return None
    x, y = np.array(x), np.array(y)
    slope, base = np.polyfit(x.ravel(), y.ravel(), 1)
    return np.maximum(known.max(), (base + slope * now + y - base - slope * x).max(1))


# ---- all together

def chance(possible, line):
    spread = np.subtract(*np.percentile(possible, [75, 25])) / 1.35
    return float(B.bell((possible - line) / max(.3 * spread, 1e-3 * abs(possible.mean()), 1e-6)).mean())


def target_of(m):
    """The day a question is about, taken from its rules, or from its code."""
    kind, rules = kind_of(m["ticker"].split("-")[0]), m.get("rules_primary", "")
    if kind == "power":
        g = re.search(r"week ending (\w+ \d+, \d+)", rules)
    elif kind == "cash":
        g = re.search(r"(?:balance for|as of) (\w+ \d+, \d+)", rules)
    else:
        return heat.when(m["ticker"])
    return pd.to_datetime(g[1], errors="coerce") if g else pd.NaT


def line_of(m):
    """Yes if the number is above this. Wind and ships come in whole numbers."""
    how, x = m.get("strike_type"), m.get("floor_strike")
    if x is None or how not in ("greater", "greater_or_equal"):
        return None
    whole = kind_of(m["ticker"].split("-")[0]) in ("wind", "ships")
    return float(x) + (0 if not whole else -.5 if how == "greater_or_equal" else .5)


def looks(kind, day):
    """The moments of decision for a question about `day`."""
    back, hour = {"power": ((3, 2, 1), 20), "cash": ((1, 0), 17), "wind": ((3, 2), 22), "ships": ((4,), 17)}[kind]
    if kind == "cash":
        day = day + (4 - day.weekday()) * DAY                                                     # always the Thursday and Friday of that week
    return [utc(day - k * DAY, hour, "UTC") for k in back]


def table(ms, now):
    """Chances for every question at each of its moments, and how our numbers agree with the answers."""
    ms = [m | {"day": target_of(m), "line": line_of(m), "kind": kind_of(m["ticker"].split("-")[0])} for m in ms]
    ms = [m for m in ms if m["kind"] and pd.notna(m["day"]) and m["line"] is not None and not (m["kind"] == "power" and m["day"].weekday() != 4) and not (m["kind"] in ("wind", "ships") and m["day"].weekday() != 6)]
    kinds, rows, agree, kept = {m["kind"] for m in ms}, [], {}, {}
    if "power" in kinds:
        first = min(m["day"] for m in ms if m["kind"] == "power")
        real, ahead = prices(first - 53 * 7 * DAY - 7 * DAY, now.normalize().tz_localize(None))
    s = balance() if "cash" in kinds else None
    for m in ms:
        name, kind, day = m["ticker"].split("-")[0], m["kind"], m["day"]
        if kind == "wind" and name not in kept:
            kept[name] = wind_data(*WIND[name], now.tz_localize(None))
        if kind == "ships" and name not in kept:
            kept[name] = ships.weekly(ships.counts(PASSAGE[name]))
        if kind == "power":
            x = real[HUB[name]].reindex(week_hours(day))
            true = round(x.mean(), 2) if x.notna().mean() >= .95 else np.nan
        elif kind == "cash":
            x = s[(s.index <= day) & (s.index > day - 5 * DAY)]
            true = x.iloc[-1] if len(x) and s.index[-1] >= day else np.nan
        elif kind == "wind":
            true = kept[name][0].reindex(pd.date_range(day - 6 * DAY, day)).max(skipna=False)
        else:
            true = kept[name].get(day, np.nan)
        if np.isfinite(true):
            agree.setdefault(kind, []).append((true > m["line"]) == (m["result"] == "yes"))
        for at in looks(kind, day):
            key = (name, day, at)
            if key not in kept:
                look = at.tz_localize(None).normalize()
                if kind == "ships":
                    f = ships.forecast(kept[name], day)
                    kept[key] = f[0] * (1 + f[1]) if f and len(f[1]) >= LEAST else None
                else:
                    kept[key] = power(real, ahead, HUB[name], day, look) if kind == "power" else cash(s, day, at.tz_localize(None)) if kind == "cash" else wind(*kept[name], day, look)
            if kept[key] is not None:
                rows.append({"ticker": m["ticker"], "event": m["event_ticker"], "at": at, "chance": chance(kept[key], m["line"])})
    return pd.DataFrame(rows, columns=["ticker", "event", "at", "chance"]), agree


def first_bets(c, t):
    """Each moment on its own, and of every question only the first bet that was filled. All bets of a week are one round."""
    got = [B.fill(c, B.choose(c, x), 24) for _, x in t.groupby("at")]
    got = [x for x in got if len(x)]
    if not got:
        return pd.DataFrame({"ticker": [], "event": [], "at": pd.Series(dtype="datetime64[ns, UTC]"), "closed": pd.Series(dtype="datetime64[ns, UTC]")})
    d = pd.concat(got).sort_values("at").drop_duplicates("event")
    return d.assign(round=(d["bought"].dt.tz_convert("UTC").dt.tz_localize(None) - F.EPOCH) // pd.Timedelta(days=7))


def due(m):
    """Every question whose day is past, so that lines passed early and late are both in."""
    kind = kind_of(m["ticker"].split("-")[0])
    return bool(kind) and pd.notna(target_of(m)) and pd.Timestamp(m["close_time"]) >= (SHIPS if kind == "ships" else FIRST) and (kind != "ships" or looks(kind, target_of(m))[0] >= SHIPS)


def window(m):
    at = looks(kind_of(m["ticker"].split("-")[0]), target_of(m))
    return at[0] - 2 * DAY, at[-1] + DAY + HOUR


def fetch(start, now):
    past = lambda m: due(m) and utc(target_of(m), 0, "UTC") + 5 * DAY < now and looks(kind_of(m["ticker"].split("-")[0]), target_of(m))[0] >= start
    a, b, ms = later.fetch([*HUB, "KXTGAW", *WIND, *PASSAGE], past, window=window, start=start)
    t, agree = table(ms, now)
    for kind, x in agree.items():
        print("CHECK", KINDS[kind], "agree with how questions were settled:", round(float(np.mean(x)), 4), len(x), flush=True)
        if len(x) >= 30 and np.mean(x) < .97:
            raise ValueError(f"our numbers for {kind} are not the ones Kalshi uses")
    was = B.MARKETS, B.HOURS
    B.MARKETS, B.HOURS = a, b
    try:
        return first_bets(B.db(), t)
    finally:
        B.MARKETS, B.HOURS = was


def main(now=None):
    now = now or pd.Timestamp.now(tz="UTC")
    of = lambda d: d.ticker.str.split("-").str[0].map(kind_of)
    if now < SPLIT + 8 * DAY:                                                                    # the last questions of March have to be over
        d = fetch(FIRST, now)
        print("WAITING until", SPLIT.date(), "-", len(d), "bets so far:", {KINDS[k]: int(n) for k, n in of(d).value_counts().items()} if len(d) else {}, "in", d["round"].nunique() if len(d) else 0, "weeks. Not opened.", flush=True)
        return
    old = fetch(FIRST, SPLIT + 8 * DAY)

    def fresh():
        return fetch(SPLIT, now), now - 5 * DAY
    F.run("weeks", "Numbers of the week that are half known", old, fresh, list(KINDS.values()), [lambda d, k=k: of(d) == k for k in KINDS], split=SPLIT)


if __name__ == "__main__":
    main()
