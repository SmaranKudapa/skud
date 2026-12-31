"""The question mill: short rules about WHICH prices on Kalshi are wrong, dozens at a time.

Written down on 29 December 2026, before the first rule was run. The steps are in sieve.py and are never changed after seeing a result.

Why        Most ideas about the habits of the crowd need thousands of bets to be told from luck, and each one tested by hand makes the bar higher for the next. Here they are tried together, on months that are kept apart.
           New reasons to look: Adrian and the Camerers (November 2026) find that prices on Kalshi move 23% more than the uncertainty they settle, and more so in old questions, so moves without news may come back. Domenig (December 2026) finds long shots a week to
           a month ahead too dear and most losses going into fees. Whoever takes an offer prefers "yes" on long shots (Becker, 2026).
Why not    "How Efficient Are Prediction Markets?" (arXiv 2612.15568) found nothing in 766 million trades that paid after costs. habits.py, house.py, sure.py, jumps.py and favourites.py looked at five habits here and none held up.
Rules      lab/askmill.txt, one a line: name | direction | side (yes or no) | rule | why somebody should keep losing the money. Looked at once a day, at 17:00 UTC, for every answer that was traded in the three hours before:
           p (price of yes, 0 to 1), day1 and day7 (how much p changed since a day and a week ago), age (days since it could first be bet on), due (days to the date in the question's code, if it has one), size (dollars traded in 24 hours), size1 (the day before),
           eager (share of that traded by people buying yes), many (answers of this question traded today), rank (1 is the likeliest), total (the prices of all of them added up), weekday (0 is Monday), and 1 or 0 for the subject: sport crypto market economy weather
           politics culture words other.
           Since 30 December 2026: whales (dollars in the last 24 hours from single trades in which somebody who took an offer risked $300 or more) and whale (share of those dollars that went on yes, one half if there were none). Ng and others (2026) find that the
           direction of large trades says where a price goes next and that of small ones doesn't. Older rules don't use these words, so nothing about them changes.
           When a question really closed is NOT offered as a word, because many close the moment they are answered.
Bet        The first day a rule fits, once per question, on the answer traded most. Filled only if somebody really paid no more than 2 cents above the last price for that side within six hours (as in bets.py), held to the end. Kalshi's fee.
Step 1     To the end of 2024.   Step 2   January to June 2025, luck: the stricter of the daily results and of prices that are exactly fair.   Step 3   July 2025 to January 2026: 1% luck, and money left at double fees and a cent.
At least   100 bets on 30 days in each step, or it isn't judged.

Prices: TrevorJS/kalshi-trades on Hugging Face, CC-BY 4.0. Nothing from the data set is saved in the repo.
"""
import sys

import numpy as np
import pandas as pd

from skud import checks
from skud.store import ROOT

from . import bets as B, sieve as S

LIST, KEPT, SHOWN = ROOT / "lab" / "askmill.txt", ROOT / "data" / "askmill.json", ROOT / "site" / "askmill.json"
TABLE, BIG, FIELDS, SLACK, FEW, DAYS = B.CACHE / "bets-asks-1.parquet", B.CACHE / "bets-big-1.parquet", ("name", "way", "side", "rule", "why"), .02, 100, 30
EXAM, HIDDEN = pd.Timestamp("2025-01-01", tz="UTC"), B.SPLIT
KINDS = {"words": r"MENTION|SAY", "sport": r"NFL|NBA|MLB|NHL|NCAA|WNBA|UFC|ATP|WTA|TENNIS|EPL|UCL|MLS|LALIGA|SERIEA|BUNDES|LIGUE|SOCCER|PGA|GOLF|F1|NASCAR|SUPERBOWL|SB(?:LX|$)|CFB|CBB|MARMAD|OLYMP|CHESS|BOXING|FIFA|CRICKET|IPL|HEISMAN|GAME$|MATCH$|LOL|CSGO|DOTA",
         "crypto": r"BTC|ETH|SOL|DOGE|XRP|SHIBA|CRYPTO|BITCOIN|COIN", "weather": r"HIGH|LOWT|LOW(?:NY|CHI|MIA|AUS|DEN|PHIL|LAX)|RAIN|SNOW|TEMP|HURR|TORNADO|QUAKE|HEAT|STORM|CLIMATE",
         "economy": r"CPI|FED|PAYROLL|GDP|JOBLESS|UNRATE|U3|PCE|MORTGAGE|AAAGAS|TSA|RECSS|RATECUT|PPI|ISM|HOUSING|EGGS|RETAIL|DEBT|TARIFF", "market": r"INX|NASDAQ|SPX|NDX|DJI|USDJPY|EURUSD|GBPUSD|TNOTE|WTI|GOLD|SILVER|NATGAS|TREASURY|IPO|EARN",
         "politics": r"PRES|SENATE|HOUSE|GOV|TRUMP|BIDEN|HARRIS|APPR|NOM|EO|BILL|CABINET|SCOTUS|VOTE|ELECT|MAYOR|POLL|CONGRESS|PARDON|IMPEACH|SPEAKER|STATE|PARTY|PM$|538|MUSK|DOGECUT|LEAVE|OUT$|RESIGN|VISIT|UKRAIN|ISRAEL|CHINA",
         "culture": r"RT|SPOTIFY|BILLBOARD|OSCAR|GRAM|EMMY|NETFLIX|TOPSONG|TOPALBUM|ALBUM|SONG|MOVIE|BOX|YOUTUBE|TWEET|STREAM|TONY|GLOBES|EUROVISION|APPRANK|LLM|OPENAI|GPT|GTA|STEAM"}
SUBJECTS = [*KINDS, "other"]
WORDS = {"p", "day1", "day7", "age", "due", "size", "size1", "eager", "many", "rank", "total", "weekday", "whale", "whales", *SUBJECTS}


def subject(series):
    """The first kind that fits, in the order above."""
    out = pd.Series("other", series.index)
    name = series.str.replace("^KX", "", regex=True)
    for k, words in reversed(KINDS.items()):
        out[name.str.contains(words)] = k
    return out


def test(x):
    if x["side"] not in ("yes", "no"):
        raise ValueError(f"{x['name']}: side must be yes or no")
    S.check(x["rule"], WORDS, {})


def lines(text):
    return S.lines(text, FIELDS, test)


def build(c):
    """One row per answer and day, with what was known at 17:00 UTC, what each side then cost, and how it ended."""
    H, M = B.HOURS, B.MARKETS
    c.execute(f"""CREATE OR REPLACE TEMP TABLE q AS SELECT ticker, hour, arg_max(last, n) / 100.0 AS p, sum(n) AS n, sum(CASE WHEN side = 'yes' THEN n ELSE 0 END) AS y FROM '{H}' GROUP BY ALL""")
    c.execute("""CREATE OR REPLACE TEMP TABLE d AS SELECT ticker, date_trunc('day', hour + INTERVAL 7 HOUR) + INTERVAL 17 HOUR AS "at", arg_max(p, hour) AS p, max(hour) AS lasthour, sum(n) AS n, sum(y) AS y, sum(n * p) AS money FROM q GROUP BY ALL""")
    c.execute(f"""CREATE OR REPLACE TEMP TABLE s AS SELECT d.ticker, m.event_ticker AS event, m.series, d."at", d.p, d.p - b.p AS day1, d.p - w.p AS day7, date_diff('hour', m.open_time, d."at") / 24.0 AS age, d.money AS size, coalesce(b.money, 0) AS size1, d.y / d.n AS eager,
                  m.result, m.close_time AS closed FROM d JOIN '{M}' m USING (ticker) LEFT JOIN d b ON b.ticker = d.ticker AND b."at" = d."at" - INTERVAL 1 DAY LEFT JOIN d w ON w.ticker = d.ticker AND w."at" = d."at" - INTERVAL 7 DAY
                  WHERE d."at" < m.close_time AND d.lasthour >= d."at" - INTERVAL 3 HOUR AND d.p BETWEEN .03 AND .97""")
    for side, price in (("yes", "h.first"), ("no", "100 - h.first")):
        mine = "s.p" if side == "yes" else "1 - s.p"
        c.execute(f"""CREATE OR REPLACE TEMP TABLE f{side} AS SELECT s.ticker, s."at", arg_min(({price}) / 100.0, h.hour) AS {side}_paid, min(h.hour) AS {side}_bought FROM s JOIN '{H}' h ON h.ticker = s.ticker AND h.side = '{side}' AND h.n >= 10
                      AND h.hour >= s."at" AND h.hour < s."at" + INTERVAL {B.WINDOW} HOUR WHERE ({price}) / 100.0 <= {mine} + {SLACK} + 1e-9 AND h.hour < s.closed GROUP BY ALL""")
    return c.execute("""SELECT s.*, count(*) OVER e AS many, rank() OVER (PARTITION BY event, s."at" ORDER BY p DESC) AS rank, sum(p) OVER e AS total, yes_paid, yes_bought, no_paid, no_bought FROM s LEFT JOIN fyes USING (ticker, "at") LEFT JOIN fno USING (ticker, "at")
                        WINDOW e AS (PARTITION BY event, s."at")""").df()


def big(c, file, least=300):
    """Per answer and day (17:00 to 17:00 UTC): dollars risked on each side in single trades of at least `least` dollars."""
    risk = "count * (CASE WHEN taker_side = 'yes' THEN yes_price ELSE 100 - yes_price END) / 100.0"
    return c.execute(f"""SELECT ticker, date_trunc('day', created_time + INTERVAL 7 HOUR) + INTERVAL 17 HOUR AS "at", sum(CASE WHEN taker_side = 'yes' THEN {risk} ELSE 0 END) AS y, sum(CASE WHEN taker_side = 'no' THEN {risk} ELSE 0 END) AS n
                         FROM read_parquet('{file}') WHERE {risk} >= {least} GROUP BY ALL""").df()


def whales():
    """From every trade in the archive, which has to be read again: the table of bets.py doesn't keep how big each trade was."""
    if not BIG.exists():
        c, parts = B.db(), []
        for n in [n for n in B.files(B.DATA.split("/", 1)[1]) if n.startswith("trades")]:
            f = B.grab(B.DATA, n, B.CACHE / n)
            parts.append(big(c, f))
            f.unlink()
            print(n, len(parts[-1]), flush=True)
        pd.concat(parts).groupby(["ticker", "at"], as_index=False)[["y", "n"]].sum().to_parquet(BIG)          # a day can be split between two files
    return pd.read_parquet(BIG)


def join(d, w):
    k = d[["ticker", "at"]].merge(w, on=["ticker", "at"], how="left").fillna({"y": 0.0, "n": 0.0})
    d["whales"] = (k.y + k.n).to_numpy()
    d["whale"] = np.where(d.whales > 0, k.y.to_numpy() / d.whales.where(d.whales > 0, 1), .5)
    return d


def ready(d):
    """Adds what is read from the names."""
    t = d.drop_duplicates("ticker")
    day = pd.to_datetime(t.ticker.str.extract(r"^[A-Z0-9]+-(\d{2}[A-Z]{3}\d{2})")[0], format="%y%b%d", errors="coerce")      # some codes only look like a date
    d["due"] = (d.ticker.map(dict(zip(t.ticker, day))) - d["at"].dt.tz_convert(None).dt.normalize()).dt.days
    one = d.series.drop_duplicates()
    d["kind"] = d.series.map(dict(zip(one, subject(one))))
    d["weekday"] = d["at"].dt.day_of_week
    d["whale"], d["whales"] = .5, 0.0                                                          # until join() says more
    return d


def picks(x, d, words=None, names=WORDS):
    """The bets of one rule. d holds only the months it may see. words, names: gamemill.py has its own."""
    words = words or {k: d[k] for k in WORDS - set(SUBJECTS)} | {k: (d.kind == k).astype(int) for k in SUBJECTS}
    got = eval(S.check(x["rule"], names, {}), {"__builtins__": {}}, words)
    b = d[np.asarray(got, float) > 0]
    b = b[b["at"] == b.groupby("event")["at"].transform("min")].sort_values("size").drop_duplicates("event", keep="last")      # chosen before looking whether it could be filled
    b = b[b[f"{x['side']}_paid"].notna()]
    paid = b[f"{x['side']}_paid"].astype(float)
    return pd.DataFrame({"at": b["at"], "closed": b.closed, "bought": b[f"{x['side']}_bought"], "kind": b.kind, "won": (b.result == x["side"]).astype(float), "paid": paid, "gain": (b.result == x["side"]).astype(float) - paid - B.fee(paid)}).sort_values("at")


def together(b):
    """Standard errors above nothing if all bets bought in one stretch count as one, the stretch as long as nine in ten answers take, as in fresh.py. For bets settled within a day it asks nothing. Bets that wait for weeks can share one cause
    (a hot month, one speaker), although they are settled on different days: blind ones passed at 1% in 21% of cases without this, 1% with it (evening of 31 December 2026, for rules run from then on). Few stretches make the bell curve too kind, so
    the figure is shrunk to what the t-distribution allows."""
    days = int(np.ceil((b.closed - b.bought).quantile(.9) / pd.Timedelta(days=1)))
    if days <= 1:
        return np.inf
    x = b.groupby(((b.bought - pd.Timestamp("2020-01-06", tz="UTC")) // pd.Timedelta(days=days)).to_numpy()).gain.sum().to_numpy()
    if len(x) < 5 or not x.std() > 0:
        return 0.0
    t, n = float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))), len(x) - 1
    return t * (1 - 1 / (4 * n)) / np.sqrt(1 + t * t / (2 * n))


def seen(b):
    """In cents a bet on a question that pays 100."""
    day = b.groupby(b.closed.dt.date).gain.sum()
    if len(b) < FEW or len(day) < DAYS:
        return f"only {len(b)} bets"
    z = min(float(day.mean() / day.std() * np.sqrt(len(day))), float(b.gain.sum() / np.sqrt((b.paid * (1 - b.paid)).sum())), together(b))
    return {"ahead": round(float(b.gain.mean() * 100), 2), "z": round(z, 2), "bets": len(b), "p": round(float(checks.tail(z)), 5), "paid": round(float((b.gain - B.fee(b.paid) - .01).mean() * 100), 2)}


def steps(d, begin=EXAM, sealed=HIDDEN, pick=picks):
    part = lambda a, b: d[(d["at"] >= a) & (d["at"] < b)]
    old, mid = part(pd.Timestamp("2000-01-01", tz="UTC"), begin), part(begin, sealed)

    def first(x):
        b = pick(x, old)
        s = seen(b)
        return s if isinstance(s, str) else (s, b.groupby(b.closed.dt.date).gain.sum())

    def later(x, now_, before):
        """A question a rule already bet on in an earlier step isn't bet on again."""
        return seen(pick(x, now_[~now_.event.isin(before.event)]))

    def hidden(x):
        s = later(x, part(sealed, pd.Timestamp("2100-01-01", tz="UTC")), d[d["at"] < sealed])
        return {"why": s, "ok": False} if isinstance(s, str) else {**s, "ok": bool(s["p"] <= .01 and s["paid"] > 0)}
    return first, lambda x: later(x, mid, old), hidden


def table():
    c = B.prepare()
    if not TABLE.exists():
        ready(build(c)).to_parquet(TABLE)
    d = pd.read_parquet(TABLE)
    return d if d.empty else join(d, whales())


def load():
    d = table()
    print(len(d), "prices of", d.event.nunique(), "questions. Subjects:", d[d["at"] < HIDDEN].drop_duplicates("event").kind.value_counts().to_dict(), flush=True)
    old = d[d["at"] < EXAM]
    print("CHECK big money, step 1 only: answers and days with any", int((old.whales > 0).sum()), "| all on no", int(((old.whales > 0) & (old.whale < .25)).sum()), "| all on yes", int((old.whale > .75).sum()), flush=True)
    return steps(d)


def main():
    S.run("a bet", lines(LIST.read_text(encoding="utf-8")), KEPT, SHOWN, load)


if __name__ == "__main__":
    main() if len(sys.argv) < 2 else print(len(lines(LIST.read_text(encoding="utf-8"))), "rules, all readable")
