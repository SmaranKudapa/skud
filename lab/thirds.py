"""Prediction markets: do people pay too much for answers that are neither first nor second?

Written down on 29 December 2026, before any of this was run as a test of its own, and before the hidden months were opened for it. Nothing below may be changed after seeing a result.

How it was found    Not by thinking. It is the best of the first 67 rules of the question mill (askmill.py), "Third and lower places": 2.3 cents a bet ahead on 1,461 bets to the end of 2024, 4.5% likely to be luck in the exam from January to June 2025, where it
                    was ahead by 2.4 cents on 777 bets and 1% was needed. It is the only rule for bets that got as far as the exam. As it was picked for looking good on those months, a pass on them means little here. The hidden months decide.
Why it might work   A question with several answers sells dreams. Those who don't believe in the first two spread small money over the rest, and somebody who sells to them ties up 80 cents to win 20. Together the answers cost more than a dollar, and the
                    extra has to sit somewhere. The first batch showed that it doesn't sit in second place (2.7 cents behind). Long shots being too dear is the best known mistake of betting markets (Buergi, Deng and Whelan, 2026).
Why it might not    house.py sold long shots of every kind and lost 4 cents. This one leaves out the cheapest (under 8 cents) and asks that the answers add up to more than a dollar. That may be the reason or an accident of searching.
Bet                 Exactly the mill's rule. At 17:00 UTC, on the first day it fits: "no" on an answer in third place or lower whose yes costs more than 8 and less than 30 cents, in a question whose traded answers cost more than 102 cents together. One bet a
                    question, on the one traded most. Filled if somebody really paid at most 2 cents above the last price within six hours. Held to the end.
Everything else     Prices, fees, checks and hidden months as in bets.py, with the luck bar of every other idea. The hidden months are opened once and only if everything else is passed.
Could it pass?      At 2.3 cents a bet and 82 cents a "no", 3,400 bets are needed to be found four times in five. About 2,200 are in the months known so far, and the hidden ones hold more questions than all the years before.
"""
from . import askmill as K, bets as B

RULE = {"name": "Third and lower places", "side": "no", "rule": "(rank > 2) & (p > 0.08) & (p < 0.3) & (total > 1.02)"}


def main():
    b = K.picks(RULE, K.table())
    assert any(x["name"] == RULE["name"] and x["rule"] == RULE["rule"] and x["side"] == RULE["side"] for x in K.lines(K.LIST.read_text(encoding="utf-8")))
    B.run("thirds", "Third place and below", b, {"Weather": lambda x: x.kind == "weather", "Markets and the economy": lambda x: x.kind.isin(["market", "economy", "crypto"]), "Everything else": lambda x: ~x.kind.isin(["weather", "market", "economy", "crypto"])})


if __name__ == "__main__":
    main()
