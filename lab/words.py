"""Prediction markets: betting that a famous person will NOT say the word.

Written down on 24 December 2026, before any of this was run. Nothing below may be changed after seeing a result.

Question            "Will the press secretary say 'crypto' at her next briefing?"
Research            The Wall Street Journal looked at over 35,000 of these: words priced at 50 cents were said about 40% of the time. Resolve Markets found the same lean for Trump's
                    speeches, but smaller (50 cents, said 47%). Bartlett and O'Hara (2026) find that people buy too much "yes" where the answer is mostly no.
Careful             Those studies used the very questions tested here, so passing would mostly repeat them. What is new is whether anything is left at prices really
                    paid, after fees, and in time only bets on new questions can settle it.
Why it might not    The lean was shrinking, the CFTC halted the questions about Trump in November 2026, and somebody may know the speech.
Bet                 Looking at 17:00 UTC every day: the first time an event has a word last seen at 35 to 65 cents, bet NO on the one closest to 50, paying at most a cent more than
                    the last price suggests. One bet per event, filled within a day.
Everything else     Prices, fees, checks and hidden months as in bets.py.
"""
from . import bets as B


def pick(d):
    d = d.assign(off=(d.seen - .5).abs()).sort_values(["at", "off", "ticker"]).drop_duplicates("event")
    return d.assign(side="no", limit=1 - d.seen + .01)


def main():
    c = B.prepare()
    d = pick(B.daily_look(c, "a.seen BETWEEN .35 AND .65 AND contains(m.series, 'MENTION')"))
    B.run("words", "Betting they won’t say it", B.fill(c, d, 24), {"Word seen at 35 to 50 cents": lambda x: x.seen < .5, "50 to 65 cents": lambda x: x.seen >= .5})


if __name__ == "__main__":
    main()
