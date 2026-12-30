"""Prediction markets: are film scores on Rotten Tomatoes priced too high a week before they count?

Written down on 30 December 2026, before any price here was compared with a result. Nothing below may be changed after seeing one.

Question      "Will this film have a Tomatometer above 70?" Kalshi asks it in steps (above 60, 65, 70 and so on). The score counts on a Monday at 10:00 in New York, just after the first weekend. Asked for one or two films a week since spring 2024.
Research      Kalshi View (kalshiview.com/markets/accuracy, CC BY 4.0, 29 December 2026) took the settled questions of a year and their price 7 days before the end. Open Family Office (GitHub, issue 4996, 30 December 2026) split them: on Rotten Tomatoes, answers priced
              50 to 90 cents came true 41 points less often than they cost, on 71 answers about 35 films, give or take some 15. No other kind of question of 117 was as far off, so part of it is surely the luck of having been picked. No costs were counted, and old prices nobody could still get were.
Why it might  The first critics to see a film are often the ones who were invited or wanted to come, and a score made of few reviews can still move a lot. Fans buy "yes". So the middle steps cost too much while most reviews are missing. The same score is on everybody's screen, and that it isn't finished is
              not. We found no study that measures how far scores fall, only people saying so.
Why it might not  It is the largest of 117 kinds, picked after the results were known. A price from a quiet daily list may be days old. Where somebody really sells at that price, the mistake may be gone.
New to us     The study only knows questions that ended after 30 December 2025, and it priced 54 films or series of KXRT (STUDY below). None of those is used here. Its table was read for their names only, and nobody here looked at how any film ended.
Old months    The archive of bets.py up to June 2025: all films and series, from a different year than the study.
New months    29 January to 23 December 2026 (later.py): only films the study did not price. They are the less traded ones.
Hidden        July 2025 to January 2026 are not opened, whatever comes out. They hold about 30 bets, too few to pass a check of their own. After a pass the proof is to follow new films live.
Clock         Only questions that end on a Monday, as planned, so that a changed end can't give anything away. The decision is on the Monday before, at 17:00 UTC, three hours or less after the hour of the study.
Bet           Always "no", once a film: of the steps that were open and whose last price in the 48 hours before was 50 to 90 cents, the one closest to 70, the middle of that range (if two are equally close, the first by name). Limit: 5 cents worse than that last price.
              Filled at what somebody really paid for "no" within 24 hours, held to the end. This differs from the standard in two ways, for reasons written down first: little is traded a week ahead, so a day instead of six hours, and what is claimed is far larger than 5 cents.
Forecast      None of our own. The rule says only that these steps are too dear.
Chances       Counted before, without looking at how any ended: 73 bets in the old months and 36 in the new ones, at 29 cents on average. The claim is 41 points, at the careful end 25. Half of that, because it was picked as the largest, less the fee, is 11 cents a bet: it would pass 42% of the time
              (power.py). At 10 cents it is 33%, just under our limit of one in three, so this is a close call. Smaller mistakes than that can't be seen with so few films.
Verdict       Both together must pass every check in bets.py, at least 100 bets included. The old months ALONE must also be ahead with at most a 5% chance of luck, because they are from another year than the study, and the new ones alone must be ahead at all.
Private       As in later.py: prices since January 2026 are fetched for the test, kept nowhere, and only totals are shown.
"""
import pandas as pd

from skud import bills

from . import bets as B, later
from .insiders import publish

STUDY = {"KXRT-" + x for x in ("ANG AVE BAC CAT CLA COY DEV DIG DIS DRA DUNE EBE END EVI FOC FUR GOD HEX HOWT HUN INS IPL JUM LEE MAS MEL MIC MIN MOA MOR ODY ONE ONL ONS PRI PRO SENS SHEE SOC SPI STA STRA SUP SUPE TOY VIO WER WIC WIL WILD WILDW WUT YOUC ZER").split()}
LOW, HIGH, MIDDLE, WORSE, FILL, OLD = .50, .90, .70, .05, 24, 48


def questions(c):
    """Every step of every film that ends on a Monday: ticker, event, at. How it ended isn't read."""
    m = c.execute(f"""SELECT ticker, event_ticker AS event, open_time AS opened, close_time AS closing FROM '{B.MARKETS}' WHERE regexp_matches(series, '^(KX)?RT') AND contains(title, 'Rotten Tomatoes')""").df()
    m["closing"] = m.groupby("event").closing.transform("max")
    m["at"] = m.closing.dt.normalize() - pd.Timedelta(days=7) + pd.Timedelta(hours=17)
    return m[(m.closing.dt.day_of_week == 0) & (m.opened < m["at"])]


def wants(c, m):
    """One step a film, always no."""
    d = m[["ticker", "event", "at"]].merge(B.last_price(c, m, hours=OLD), on=["ticker", "at"])
    d = d[(d.seen >= LOW - 1e-9) & (d.seen <= HIGH + 1e-9)]
    d = d.assign(far=(d.seen - MIDDLE).abs().round(6), side="no", limit=1 - d.seen + WORSE)
    return d.sort_values(["far", "ticker"]).drop_duplicates("event")


def bets(c, begin, end, skip=()):
    m = questions(c)
    m = m[(m["at"] >= begin) & (m["at"] < end) & ~m.event.isin(skip)]
    return B.fill(c, wants(c, m)[["ticker", "event", "side", "at", "limit"]], FILL)


def main():
    old = bets(B.prepare(), pd.Timestamp("2021-01-01", tz="UTC"), B.SPLIT)
    a, b, ms = later.fetch(["KXRT"], lambda m: m["event_ticker"] not in STUDY, days=10, end=later.END)
    was = B.MARKETS, B.HOURS
    B.MARKETS, B.HOURS = a, b
    try:
        new = bets(B.db(), later.START, later.END, STUDY)
    finally:
        B.MARKETS, B.HOURS = was
    print("CHECK films bet on, old and new months", len(old), len(new), "| answers fetched", len(ms), flush=True)
    rates, need = bills.rates(), B.bar(B.tried("reviews"))

    def test(opened):
        first, second, res = B.judge(old, rates, 1, need=need), B.judge(new, rates, 2, need=need), B.judge(pd.concat([old, new]), rates, need=need)
        luck, alone = res["checks"][1], first["checks"][1]["got"]
        luck["ok"] = bool(luck["ok"] and alone <= .05 and first["ahead"] > 0 and second["ahead"] > 0)
        return res | {"kind": "bets", "unit": "bets", "from": str(old["at"].min())[:10], "levels": {"0": B.level(old), "1": B.level(new)}, "alone": {"bets": len(old), "luck": alone, "won": first["won"], "paid": first["paid"]}, "sealed": None, "line": []}
    publish("reviews", "Film scores a week early", ["Old months, 2024 to June 2025", "New months of 2026, films the study didn't price"], "Average gain on a question that pays $1, after fees", test)


if __name__ == "__main__":
    main()
