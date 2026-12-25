"""Prediction markets: how much each AI company is used today.

Written down on 25 December 2026, before any price was looked at. Nothing below may be changed after seeing a result.

Question            "Will Google's share of AI Gateway requests be above 9.7% on 18 December?" Asked every second day or so since 22 September 2026 about six companies: their share of the requests, of the money spent, or both.
                    Ten series. Vercel, whose service passes requests on to many companies' models, puts out the shares of a day the next morning.
Research            Our own count on days before the first question (April to 21 September 2026). The best simple guess is the day before, but some companies are used more at weekends and others on working days, and part
                    of a sudden step is given back. A small formula that knows both is closer than "the same as yesterday" for a few series (squared error a third less for Google's requests, a fifth for Anthropic's, an eighth for
                    Moonshot's spending) and hardly closer for the other seven. Against somebody who only knew yesterday's number and how much it usually moves, a first draft of it won 12 cents a bet. That is the most there can be, not what to expect.
                    The crowd is less exact on technology than on sports and politics (University of Tokyo, 2026).
Why it might work   The page draws the days as a chart. What a weekday does to one company's share has to be worked out, and the data only became free to download in the autumn.
Why it might not    It is all on one page, as with gas (pump.py), where the crowd had seen it. Then the price already knows what a weekday does.
Known beforehand    How the answers move from one question to the next was looked at while choosing (steps are partly taken back), but no price. The formula was fitted and compared only on days before the first question.
Data                AI Gateway Leaderboard Data, (c) 2026 Vercel, CC BY 4.0: daily shares since 1 October 2025. They are corrected a little afterwards, mostly by less than a tenth of a point, and only today's version can be had. That is
                    small next to what a share moves in a day, but it can flatter the result a little.
Forecast            On the log of share / (100 - share). Weekday habit = how far the same weekday was from the seven days around it, average of the last four weeks. Change from yesterday to today = a mix of four things, all known by yesterday:
                    three-day average less yesterday, seven-day average less yesterday, today's weekday habit less yesterday's, and the change on the same day last week. Fitted for each series on the 90 days before
                    (at least 60), held back by a penalty of 10 on each weight (after dividing each by its scatter).
Chances             The errors of that forecast on the 60 days before (at least 40), with a little smoothing. Shares are rounded to one decimal, so "above 9.7" begins at 9.75.
Bet                 At 16:00 UTC on the day itself, after the shares of the day before are out. One per question, 8 cents too cheap after fees, limit leaving 5. Filled within eight hours, because the day ends at midnight UTC.
Months              All of them are used, since there are too few to hide any. Passing would only earn it a place among the live paper bets.
Everything else     Fees and checks as in bets.py. The ten series move together, which the luck check allows for by counting days, not bets. Private as in later.py.
"""
import json
import re

import numpy as np
import pandas as pd

from . import bets as B, heat, later

URL = "https://vercel.com/api/ai/leaderboard-export?dataset=labs&modality=all&from={}&to={}"
LABS = {"ANTH": "anthropic", "DEEP": "deepseek", "GOOG": "google", "MOON": "moonshotai", "OPEN": "openai", "ZAI": "zai"}
SERIES = {f"KX{a}V{b}": (c, LABS[a]) for a, b, c in [(a, "SPEND", "spend") for a in ("ANTH", "GOOG", "MOON", "OPEN", "ZAI")] + [(a, "REQ", "requests") for a in ("ANTH", "DEEP", "GOOG", "OPEN", "ZAI")]}
DAY, START = pd.Timedelta(days=1), pd.Timestamp("2026-09-20", tz="UTC")


def odds(p):
    p = np.clip(p, .05, 99.9)
    return np.log(p / (100 - p))


def shares(last):
    rows = []
    for a in pd.date_range("2025-10-01", last, freq="QS"):
        b = min(a + pd.offsets.QuarterEnd(0), last)
        rows += json.loads(heat.get(URL.format(f"{a:%Y-%m-%d}", f"{b:%Y-%m-%d}")))["rows"]
    d = pd.DataFrame(rows)
    d["date"] = pd.to_datetime(d.date)
    t = d[d.modality == "all"].pivot_table(index="date", columns=["metric", "name"], values="share_percent", aggfunc="first")
    return pd.DataFrame({s: t[k] for s, k in SERIES.items()}).sort_index().asfreq("D")


def guesses(p, fit=90, least=60, hold=10):
    """For one series, the log odds of each day's share, from days before it only."""
    y = odds(p)
    prev, off = y.shift(1), y - y.rolling(7, center=True).mean()
    habit = (off.shift(7) + off.shift(14) + off.shift(21) + off.shift(28)) / 4                    # the newest day in it is four days back
    x = pd.DataFrame({"three": prev.rolling(3).mean() - prev, "seven": prev.rolling(7).mean() - prev, "habit": habit - habit.shift(1), "week": y.shift(7) - y.shift(8)}).to_numpy()
    step, out = (y - prev).to_numpy(), np.full(len(y), np.nan)
    good = np.isfinite(x).all(1)
    for i in range(fit, len(y)):
        k = np.flatnonzero(good[i - fit:i] & np.isfinite(step[i - fit:i])) + i - fit
        if len(k) < least or not good[i]:
            continue
        s = x[k].std(0) + 1e-9
        a = x[k] / s
        out[i] = prev.iloc[i] + (x[i] / s) @ np.linalg.solve(a.T @ a + hold * np.eye(4), a.T @ step[k])
    return pd.Series(out, y.index)


def possible(y, g, day, days=60, least=40):
    """The log odds that are possible on `day`."""
    e = (y - g)[(y.index < day) & (y.index >= day - days * DAY)].dropna().to_numpy()
    return g[day] + e if day in g.index and np.isfinite(g[day]) and len(e) >= least else None


def day_of(m):
    """The day a question is about, from its rules."""
    d = re.search(r" for ([A-Z][a-z]{2,8} \d{1,2}, \d{4}) is above", m.get("rules_primary") or "")
    return pd.to_datetime(d[1]) if d else pd.NaT


def main():
    p = shares(pd.Timestamp.now().normalize() - DAY)
    p = pd.concat([p, pd.DataFrame(np.nan, [p.index[-1] + DAY], p.columns)])
    y, g = odds(p), p.apply(guesses)

    def table(ms):
        rows, agree = [], []
        for m in ms:
            s, day, line = m["ticker"].split("-")[0], day_of(m), m.get("floor_strike")
            if pd.isna(day) or line is None or m.get("strike_type") != "greater":
                continue
            line = float(line) + .05
            if day in p.index and np.isfinite(p.at[day, s]):
                agree.append((p.at[day, s] >= line) == (m["result"] == "yes"))
            x = possible(y[s], g[s], day)
            if x is not None:
                rows.append({"ticker": m["ticker"], "event": m["event_ticker"], "at": (day + pd.Timedelta(hours=16)).tz_localize("UTC"), "chance": float(B.bell((x - odds(line)) / (.3 * x.std())).mean())})
        print("CHECK the shares agree with how questions were settled:", round(float(np.mean(agree)), 4), len(agree), "answers,", len({r["event"] for r in rows}), "questions", len(ms) - len(agree), "answers left out")
        return pd.DataFrame(rows)
    later.young("aishares", "Which AI is used most today", list(SERIES), table, {"Share of requests": lambda x: x.ticker.str.contains("VREQ-"), "Share of money spent": lambda x: x.ticker.str.contains("VSPEND-")}, start=START, hours_open=8)


if __name__ == "__main__":
    main()
