"""Prediction markets: rain in sixteen cities nobody had looked at.

Written down on 24 December 2026, before any of this was run, and after rain_again.py came out 2.5 cents ahead on 658 new bets, 9% likely to be luck. Nothing below may be changed after
seeing a result.

Why           If the official chance of rain really is worth more than the crowd's price, it should be so in cities that played no part in finding that out.
Cities        The other places with 60 or more questions from 16 July to 23 December 2026: West Palm Beach, Trenton, St. Louis, Springfield, Providence, Pittsburgh, Oklahoma City, Milwaukee,
              Las Vegas, Lexington, Indianapolis, Newark, Columbus, College Station, Albuquerque and Phoenix. Those with fewer are left out, so sixteen.
Careful       It rains in many cities on the same day, and some of these lie next to cities used before. So this is not wholly new evidence. The luck check counts days, not bets.
Rules         Exactly those of later.py for the many-city question.
Verdict       All checks in bets.py. There are no hidden months, so passing would mean trusting the live paper bets more, not using money.
Private       As in later.py.
"""
from skud import bills

from . import bets as B, club, later
from .insiders import publish

CITY = "DJT TTN STL SGF PVD PIT OKC MKE LAS LEX IND EWR CMH CLL ABQ PHX".split()


def main():
    a, b, ms = later.fetch(["KXRAIN"], lambda m: club.place(m) in CITY, days=3)
    d = later.cities((a, b), ms, CITY)
    rates, need = bills.rates(), B.bar(B.tried("rain_more"))
    groups = {"Bet on rain": d.side == "yes", "Bet on dry": d.side == "no"}
    publish("rain_more", "Chance of rain, sixteen other cities", list(groups), "Average gain on a question that pays $1, after fees",
            lambda opened: {**B.judge(d, rates, need=need), "kind": "bets", "unit": "bets", "from": str(d["at"].min())[:10], "levels": {str(k): B.level(d[g]) for k, g in enumerate(groups.values())}, "sealed": None, "line": []})


if __name__ == "__main__":
    main()
