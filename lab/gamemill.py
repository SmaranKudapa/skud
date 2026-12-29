"""The game mill: short rules about WHICH prices on sports are wrong, dozens at a time.

Written down on 29 December 2026, before the first rule was run and before any result of a game was looked at. The steps are in sieve.py and are never changed after seeing a result.

Why        The question mill can't judge sports: Kalshi only began to ask about every single game in 2025, and that mill's first step ends in 2024. Yet games are where the cases are: thousands a month, each independent of the others, so that a small mistake in prices can be told from luck.
           New here is what a team did in its OWN last games, taken from Kalshi's earlier questions about it. Bettors are said to make too much of a streak and of last night. Whether that costs them money on Kalshi, we found no test of.
Why not    Sports has the biggest crowds and professionals on the other side. Domenig (December 2026, 23,142 games) finds that takers about break even before fees and lose 4.2% after them. A paper on NBA prices (arXiv 2606.07811, 2026) finds them close to right before the game. Expect most rules to lose the fee.
Rules      lab/gamemill.txt, one a line: name | direction | side (yes or no) | rule | why somebody should keep losing the money. Looked at once a day, at 17:00 UTC (noon or 1 pm in New York), as in askmill.py, with its words
           p day1 day7 age due (0 on the day of the game) size size1 eager many rank total weekday, and
           game (1 for who wins, 0 for everything else about sports), draw (1 for the answer that nobody wins), second (1 if this side is named second, in American leagues the home team), the sport as 1 or 0: nfl nba mlb nhl college tennis soccer fight women esport,
           and about this side's own earlier games of the same series: won (1 if it won the last one), lastp (what it cost then), form (how much more it won than its prices said, a game, over the last five, at least three), streak (games won in a row, below 0 for lost in a row), rest (days since).
           and, added later the same day (books.py, NFL NBA MLB NHL only, only before the game begins): book (this side's chance by the first price of 15 to 23 bookmakers), gap (book minus p: above 0 Kalshi is cheaper), hours (to the start). Why: over 301,000 games bookmakers' last prices were right to within a cent (oddsmill.py),
           so where Kalshi disagrees with them, Kalshi is more likely to be wrong. But they are first prices, and what became known since is in Kalshi's price and not in theirs.
           A rule that uses one of those five only fits where there are earlier games.
Bet        As in askmill.py: once a question, on the first day a rule fits, on the answer traded most. Filled only if somebody really paid no more than 2 cents above the last price within six hours. Held to the end. Kalshi's fee.
Step 1     To the end of August 2025.   Step 2   September to 15 November 2025.   Step 3   To the end of the archive in January 2026: 1% luck, and money left at double fees and a cent.
           For everything else here July 2025 to January 2026 is closed. Sports are the exception from now on, for this mill alone, because there are no older games. A rule that passes all three steps must still win on games of 2026, in a test of its own, before it is believed.
At least   100 bets on 30 days in each step, or it isn't judged.

Prices: TrevorJS/kalshi-trades on Hugging Face, CC-BY 4.0. Nothing from the data set is saved in the repo.
"""
import sys

import numpy as np
import pandas as pd

from skud.store import ROOT

from . import askmill as K, books, sieve as S

LIST, KEPT, SHOWN = ROOT / "lab" / "gamemill.txt", ROOT / "data" / "gamemill.json", ROOT / "site" / "gamemill.json"
EXAM, HIDDEN = pd.Timestamp("2025-09-01", tz="UTC"), pd.Timestamp("2025-11-16", tz="UTC")
SPORTS = {"college": r"NCAA|CFB|CBB", "women": r"WNBA", "nfl": r"NFL|SUPERBOWL", "nba": r"NBA", "mlb": r"MLB", "nhl": r"NHL", "tennis": r"ATP|WTA|TENNIS", "fight": r"UFC|BOXING|MMA", "esport": r"LOL|CSGO|CS2|DOTA|VALORANT",
          "soccer": r"EPL|UCL|MLS|LALIGA|SERIEA|BUNDES|LIGUE|SOCCER|FIFA|UEL|EFL|LIGAMX|EREDIV|COPA|CLUBWC"}
OWN = ["won", "lastp", "form", "streak", "rest"]
PLAIN = ["p", "day1", "day7", "age", "due", "size", "size1", "eager", "many", "rank", "total", "weekday", "game", "draw", "second", "book", "gap", "hours", *OWN]
WORDS = {*PLAIN, *SPORTS}


def test(x):
    if x["side"] not in ("yes", "no"):
        raise ValueError(f"{x['name']}: side must be yes or no")
    S.check(x["rule"], WORDS, {})


def lines(text):
    return S.lines(text, K.FIELDS, test)


def sport(series):
    out = pd.Series("other", series.index)
    for k, words in reversed(SPORTS.items()):
        out[series.str.contains(words)] = k
    return out


def past(d):
    """For every side of a game: what was known about its earlier games once each had ended. One row per finished game."""
    g = d[(d.game == 1) & (d.draw == 0)].sort_values("at")
    g = pd.concat([g[g.due <= 0].drop_duplicates("ticker"), g[g.due > 0].drop_duplicates("ticker", keep="last")]).drop_duplicates("ticker")      # its price on the day of the game, or the last one before
    g = g.assign(won=(g.result == "yes").astype(float), lastp=g.p.astype(float)).sort_values(["closed", "ticker"])
    g["more"] = g.won - g.lastp
    by = g.groupby("team", sort=False)
    g["form"] = by.more.transform(lambda x: x.rolling(5, min_periods=3).mean())
    turn = (g.won != by.won.shift()).groupby(g.team).cumsum()
    g["streak"] = (g.groupby(["team", turn]).cumcount() + 1) * np.where(g.won > 0, 1, -1)
    return g[["team", "closed", "won", "lastp", "form", "streak"]].assign(known=lambda x: x.closed + pd.Timedelta(hours=1))


def ready(d, look=None):
    """Adds what is read from the names, each side's own past and the bookmakers' first price. d: the table of askmill.py."""
    d = d[d.kind == "sport"].reset_index(drop=True).copy()
    code, event = d.ticker.str.rsplit("-", n=1).str[-1], d.event.str.split("-").str[-1].str.replace(r"^\d{2}[A-Z]{3}\d{2}\d*", "", regex=True)
    d["game"] = d.series.str.contains(r"(?:GAME|MATCH|FIGHT)$").astype(int)
    d["draw"] = code.isin(["TIE", "DRAW"]).astype(int)
    d["second"] = [int(e.endswith(c) and len(e) > len(c)) for e, c in zip(event, code)]
    d["team"] = d.series + " " + code
    d["what"] = sport(d.series)
    d["book"], d["hours"] = books.join(d, look or {})
    d["gap"] = d.book - d.p
    old = past(d).sort_values("known")
    mine = pd.merge_asof(d[["team", "at"]].assign(n=d.index).sort_values("at"), old.rename(columns={"closed": "ended"}), left_on="at", right_on="known", by="team", allow_exact_matches=False).set_index("n").sort_index()
    for k in OWN[:-1]:
        d[k] = mine[k].where((d.game == 1) & (d.draw == 0))
    d["rest"] = ((d["at"] - mine.ended).dt.total_seconds() / 86400).where((d.game == 1) & (d.draw == 0))
    return d


def picks(x, d):
    return K.picks(x, d, {k: d[k] for k in PLAIN} | {k: (d.what == k).astype(int) for k in SPORTS}, WORDS)


def load():
    look, unknown = books.lookup(books.fetch())
    d = ready(K.table(), look)
    e = d[d["at"] < HIDDEN].drop_duplicates("event")
    known = e[e.game == 1].groupby("what").book.agg(lambda x: round(float(x.notna().mean()), 2)).to_dict()
    b = d[(d["at"] < EXAM) & d.book.notna()]
    print("::notice::CHECK bookmakers known for", known, "| teams not recognised:", unknown, "| before", EXAM.date(), "prices:", len(b), "average distance", round(float(b.gap.abs().mean()), 3), "alike", round(float(b.book.corr(b.p)), 3), flush=True)
    print("CHECK", len(d), "prices of", d.event.nunique(), "questions about sports. Before the hidden weeks:", e.what.value_counts().to_dict(), "| games", int(e.game.sum()), "| by month", e["at"].dt.strftime("%Y-%m").value_counts().sort_index().tail(12).to_dict(),
          "| with a past", int(e.won.notna().sum()), "| named second", round(float(e[e.game == 1].second.mean()), 2), flush=True)
    return K.steps(d, EXAM, HIDDEN, picks)


def main():
    S.run("a bet", lines(LIST.read_text(encoding="utf-8")), KEPT, SHOWN, load)


if __name__ == "__main__":
    main() if len(sys.argv) < 2 else print(len(lines(LIST.read_text(encoding="utf-8"))), "rules, all readable")
