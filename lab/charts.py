"""Prediction markets: yesterday's number one is usually today's.

Written down on 24 December 2026, before any of this was run. Nothing below may be changed after seeing a result.

Question            "Top song on Spotify today?", in the US and worldwide, "Top artist?" and "Top free iPhone app?"
Research            Song charts have a long memory: Pessa and others (2026) measured it on Billboard, and Harris and others (2019) found that being high on Spotify's
                    list helps a song to stay there. Entertainment is where Kalshi's prices were found least accurate (103,003 questions, 2026).
Data                None from outside. The answer to an earlier question is itself the data.
Why it might work   New releases are news and "nothing changed" isn't, so people may pay too much for the newcomer.
Why it might not    People who bet on songs every day know this better than anybody.
Champion            The answer to the newest earlier question of the same kind, if it ended more than 24 hours before the decision and was about one of the last 4 days.
                    The 24 hours are there so that no chart is used before it was out.
Chances             How often, over the last 365 days, the champion as known then also won. Counted apart for champions who won the last three known questions and
                    for the others. At least 40 earlier cases are needed.
Bet                 On or against the champion, never on another answer. Songs and artists at 22:00 UTC on the day itself, about 6 hours before betting ends. Apps at
                    22:00 UTC the day before, about 16 hours before. 8 cents too cheap after fees, limit leaving 5, as in heat.py.
Everything else     Prices, fees, checks and hidden months as in bets.py.
"""
import pandas as pd

from . import bets as B
from .heat import when

BEFORE = {"SPOTIFYD": 0, "SPOTIFYGLOBALD": 0, "SPOTIFYARTISTD": 0, "APPRANKFREE": 1}


def cases(m, before):
    """One row per question of one kind: decision time, champion as known then, whether on a run of three, and whether it won again.
    m: event, day, answer, result, closed."""
    w = m[m.result == "yes"].drop_duplicates("event").sort_values("day")
    out = []
    for ev, day in m.drop_duplicates("event").sort_values("day")[["event", "day"]].itertuples(index=False):
        at = (day - pd.Timedelta(days=before) + pd.Timedelta(hours=22)).tz_localize("UTC")
        k = w[(w.closed < at - pd.Timedelta(hours=24)) & (w.day < day)].tail(3)
        if len(k) and k.day.iloc[-1] >= day - pd.Timedelta(days=4):
            now = w[w.event == ev]
            out.append({"event": ev, "at": at, "champion": k.answer.iloc[-1], "run": len(k) == 3 and k.answer.nunique() == 1, "known": now.closed.iloc[0] + pd.Timedelta(hours=24) if len(now) else pd.NaT,
                        "again": float(now.answer.iloc[0] == k.answer.iloc[-1]) if len(now) else float("nan")})
    return pd.DataFrame(out)


def chances(d, days=365, least=40):
    out = []
    for q in d.itertuples():
        past = d[(d.known < q.at) & (d.known >= q.at - pd.Timedelta(days=days)) & (d.run == q.run)].again
        out.append((past.sum() + 1) / (len(past) + 2) if len(past) >= least else float("nan"))
    return d.assign(chance=out).dropna(subset=["chance"])


def main():
    c = B.prepare()
    m = c.execute(f"SELECT ticker, event_ticker AS event, series, yes_sub_title AS answer, result, close_time AS closed FROM '{B.MARKETS}'").df()
    m["kind"], m["day"] = m.series.str.replace("^KX", "", regex=True), pd.NaT
    m = m[m.kind.isin(BEFORE)].copy()
    m["day"], m["answer"] = m.ticker.map(when), m.answer.str.strip().str.lower()
    m = m.dropna(subset=["day"])
    all_ = []
    for kind, g in m.groupby("kind"):
        d = cases(g, BEFORE[kind])
        old = d[d["at"] < B.SPLIT]
        print("CHECK", kind, len(old), "questions before July 2025. Champion won again:", {bool(r): (len(x), round(float(x.again.mean()), 3)) for r, x in old.groupby("run")})
        d = chances(d)
        all_.append(d.merge(g[["ticker", "event", "answer"]], left_on=["event", "champion"], right_on=["event", "answer"]))
    d = pd.concat(all_)
    B.run("charts", "Yesterday’s number one", B.fill(c, B.choose(c, d[["ticker", "event", "at", "chance"]])), {"Bet it stays on top": lambda x: x.side == "yes", "Bet it falls": lambda x: x.side == "no"})


if __name__ == "__main__":
    main()
