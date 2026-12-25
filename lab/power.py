"""Could this test pass at all? Asked before writing one. Every test makes the bar for the next ones higher, so a test that could hardly pass even if the idea is right costs more than it brings.

python -m lab.power bets 400 .5 .04         400 bets at an average price of 50 cents, if the idea really is worth 4 cents a bet after fees
python -m lab.power stocks 6 .03 .05        6 years, if it really is 3% a year ahead of similar stocks after costs, with a lead that swings 5% a year
"""
import json
import math
import sys
from statistics import NormalDist

from skud.store import ROOT

N, WORTH = NormalDist(), 1 / 3


def bar(file):
    f = ROOT / "site" / file
    return min(.01, .10 / (len({x["id"] for x in json.loads(f.read_text(encoding="utf-8"))}) + 1 if f.exists() else 1))


def chance(z, need):
    """Of passing the luck check, if the truth is z standard errors above nothing."""
    return N.cdf(z - N.inv_cdf(1 - need))


def bets(n, price, edge, need):
    return chance(edge * math.sqrt(n / (price * (1 - price))), need)


def stocks(years, edge, swing, need):
    return chance(edge / swing * math.sqrt(years), need)


def main(kind, a, b, c):
    a, b, c = float(a), float(b), float(c)
    need = bar("questions.json" if kind == "bets" else "lab.json")
    p = bets(a, b, c, need) if kind == "bets" else stocks(a, b, c, need)
    target = N.inv_cdf(1 - need) + N.inv_cdf(.8)
    more = math.ceil((target / c) ** 2 * b * (1 - b)) if kind == "bets" else math.ceil((target * c / b) ** 2)
    print(f"Luck bar {need:.2%}. If the idea is right, it would pass {p:.0%} of the time. For 80% it takes {more} {'bets' if kind == 'bets' else 'years'}. {'Worth testing.' if p >= WORTH else 'Not worth a test: find more cases or a bigger effect.'}")


if __name__ == "__main__":
    main(*sys.argv[1:5])
