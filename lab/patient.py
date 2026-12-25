"""Prediction markets: offering to bet "no" and waiting, instead of taking the price on the table.

Written down on 24 December 2026, before any of this was run. Nothing below may be changed after seeing a result.

Research            Up to April 2025, people who posted offers at 50 cents or more on Kalshi made 2.6% on average, while those who took offers lost 31% over all prices (Buergi, Deng and Whelan, 2026).
                    People buy too much "yes" in questions that mostly end in no, and those on the other side gain 1.9 cents a question where one person or company decides
                    the answer (Bartlett and O'Hara, 2026).
Careful             Those studies used many of the very bets tested here. The hidden months are newer than the first one, but not than the second.
Differs from        house.py, which sold long shots at 3 to 10 cents and lost 4 cents a bet. The studies say posting pays on the dear side of middling prices, not there. This is a new idea.
Bet                 Every day at 17:00 UTC, among a question's open answers last seen at 20 to 50 cents, take the one nearest 35 and offer to sell it one cent above that price, for a day. That is a
                    bet on no at 49 to 79 cents. One offer per question over its whole life, the first time it qualifies.
Filled only if      somebody then buys that answer for MORE than our price, so that we would surely have been reached. This is the unlucky case on purpose.
Why it might not    Whoever takes the offer may know something.
Fees                A quarter of the usual one, as in house.py.
Everything else     Checks and hidden months as in bets.py.
"""
from . import bets as B
from .house import cost


def offers(d):
    return d.assign(off=(d.seen - .35).abs()).sort_values(["at", "off", "ticker"]).drop_duplicates("event").reset_index(drop=True)


def main():
    c = B.prepare()
    d = offers(B.daily_look(c, "a.seen BETWEEN .20 AND .50"))
    d["id"], d["ask"] = d.index, d.seen + .01
    c.register("offers", d[["id", "ticker", "at", "ask"]])
    hit = c.execute(f"""SELECT id, min(hour) AS bought FROM offers o JOIN '{B.HOURS}' h ON h.ticker = o.ticker AND h.side = 'yes' AND h.hour >= o."at" AND h.hour < o."at" + INTERVAL 24 HOUR
                        AND greatest(h.first, h.last) / 100.0 > o.ask + 1e-9 GROUP BY id""").df()
    m = c.execute(f"SELECT ticker, result, close_time AS closed FROM '{B.MARKETS}'").df()
    got = d.merge(hit, on="id").merge(m, on="ticker")
    got["paid"], got["won"] = 1 - got.ask, (got.result == "no").astype(float)
    got = got[got.bought < got.closed]
    B.run("patient", "Offering no and waiting", got, {"Yes seen at 20 to 34 cents": lambda x: x.seen < .345, "35 to 50 cents": lambda x: x.seen >= .345}, cost=cost)


if __name__ == "__main__":
    main()
