"""Could this test pass at all? Asked before writing one. Every test makes the bar for the next ones higher, so a test that could hardly pass even if the idea is right costs more than it brings.

python -m lab.power bets 400 .5 .04         400 bets at an average price of 50 cents, if the idea really is worth 4 cents a bet after fees
python -m lab.power stocks 6 .03 .05        6 years, if it really is 3% a year ahead of similar stocks after costs, with a lead that swings 5% a year
python -m lab.power events 80 20 .01        80 separate events a year among large companies, held 20 days, if each really is worth 1% more than similar stocks BEFORE costs (six years, insiders.experiment)

Events: how much one stock swings against its 50 lookalikes comes from our own finished tests on real prices (1.5 to 1.9% times the square root of the days held: dividends, buybacks, surprise, congress). The 0.92 comes from 18 settings of
made-up markets run through insiders.experiment's own checks (31 December 2026). Events that come in clumps, or always from the same few companies, count for less than their number. The other checks take away about another tenth.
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


def events(a_year, held, gain, need, cost=.001, years=6, swing=.019):
    """gain: per event over lookalikes, before costs. cost: each way."""
    return chance(.92 * (gain - 2 * cost) / (swing * math.sqrt(held)) * math.sqrt(a_year * years), need)


def needed(a_year, held, need, cost=.001, years=6, swing=.019, p=WORTH):
    """What an event must be worth before costs to pass with chance p. A study must show about twice that."""
    return 2 * cost + (N.inv_cdf(1 - need) + N.inv_cdf(p)) * swing * math.sqrt(held) / .92 / math.sqrt(a_year * years)


def main(kind, a, b, c):
    a, b, c = float(a), float(b), float(c)
    if not (ROOT / "site" / ("questions.json" if kind == "bets" else "lab.json")).exists():
        print("CAREFUL: the list of finished tests isn't here (it is on branch data), so the bar below is the mildest one, 1%. The real one is stricter.")
    if kind == "events":
        need = bar("lab.json")
        p, least = events(a, b, c, need), needed(a, b, need)
        return print(f"Luck bar {need:.2%}. If the idea is right, it would pass {p:.0%} of the time. For one in three each event must be worth {least:.2%} before costs, so a study should show {2 * least:.2%}. {'Worth testing.' if p >= WORTH else 'Not worth a test: find more cases or a bigger effect.'}")
    need = bar("questions.json" if kind == "bets" else "lab.json")
    p = bets(a, b, c, need) if kind == "bets" else stocks(a, b, c, need)
    target = N.inv_cdf(1 - need) + N.inv_cdf(.8)
    more = math.ceil((target / c) ** 2 * b * (1 - b)) if kind == "bets" else math.ceil((target * c / b) ** 2)
    print(f"Luck bar {need:.2%}. If the idea is right, it would pass {p:.0%} of the time. For 80% it takes {more} {'bets' if kind == 'bets' else 'years'}. {'Worth testing.' if p >= WORTH else 'Not worth a test: find more cases or a bigger effect.'}")


if __name__ == "__main__":
    main(*sys.argv[1:5])
