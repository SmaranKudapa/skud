"""Prediction markets: being the house, selling long shots to whoever wants them.

Written down on 24 December 2026, before any of this was run. Nothing below may be changed after seeing a result.

Why it might work   This is what firms such as Susquehanna do: post prices and let others come to you. On Kalshi those who posted prices lost far less than
                    those who took them (Buergi, Deng and Whelan, 2025), and on Polymarket the winners mostly post (Akey and others, 2026).
Why it might not    Whoever takes your offer may know something. That is why poker is part of a trader's training there.
Bet                 Every day at 17:00 UTC, for every open answer last seen at 3 to 10 cents, offer to sell it one cent above that price for a day. At
                    most one offer per question, the cheapest answer.
Filled only if      somebody then buys that answer for MORE than our price, so that we would surely have been reached. Being filled only when buyers push
                    the price up is the honest, unlucky case.
Fees                A quarter of the usual one, which is what Kalshi charges posted offers in the markets where it charges them at all.
Everything else     Checks and hidden months as in bets.py.
"""
from . import bets as B


def cost(p):
    return B.fee(p) / 4


def main():
    c = B.prepare()
    d = B.daily_look(c, "a.seen BETWEEN .03 AND .10").sort_values(["at", "seen"]).drop_duplicates("event").reset_index(drop=True)
    d["id"], d["ask"] = d.index, d.seen + .01
    c.register("offers", d[["id", "ticker", "at", "ask"]])
    hit = c.execute(f"""SELECT id, min(hour) AS bought FROM offers o JOIN '{B.HOURS}' h ON h.ticker = o.ticker AND h.side = 'yes' AND h.hour >= o."at" AND h.hour < o."at" + INTERVAL 24 HOUR
                        AND greatest(h.first, h.last) / 100.0 > o.ask + 1e-9 GROUP BY id""").df()
    m = c.execute(f"SELECT ticker, result, close_time AS closed FROM '{B.MARKETS}'").df()
    got = d.merge(hit, on="id").merge(m, on="ticker")
    got["paid"], got["won"] = 1 - got.ask, (got.result == "no").astype(float)                      # selling yes at 5 cents is buying no at 95
    got = got[got.bought < got.closed]
    B.run("house", "Being the house for long shots", got, {"Sold at 4 or 5 cents": lambda x: x.ask < .055, "6 to 8 cents": lambda x: (x.ask >= .055) & (x.ask < .085), "9 to 11 cents": lambda x: x.ask >= .085}, cost=cost)


if __name__ == "__main__":
    main()
