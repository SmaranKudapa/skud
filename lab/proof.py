"""How sure can we be of bets that are still coming in? A number that may be looked at every day.

An ordinary luck check may only be read once, at a time fixed beforehand. Whoever looks every day and stops at a good moment fools himself. This one may be watched: imagine a doubter who believes every price was fair, and
play with pretend money against him, a quarter of it each day, spread over that day's bets. If he is right the money can't be expected to grow, and the chance that it EVER reaches 100 times the start is below 1 in 100 (Ville,
1939). Shafer (2021) and Ramdas and others (2023) made this into a method, and arXiv 2609.27051 (2026) uses it to referee trading ideas proposed by AI.
"""
from datetime import date, timedelta

STAKE, SURE = .25, 100


def proof(bets):
    """bets: (day, price paid with fee, 1 if won, None while it is open). Bets of one day are settled together, so they share the stake.
    It only counts up to the first day that has an open bet. "Will it happen by March?" is settled early when it does and late when it doesn't, so whoever counts what is settled so far sees mostly yes, and fair bets on yes would look like proof.
    A bet still open 60 days after the newest one was called off, and is left out."""
    bets, days, money = list(bets), {}, 1.0
    def age(day):
        try:
            return date.fromisoformat(str(day)[:10])
        except ValueError:                                         # not a date: never too old
            return date.max
    newest = max((age(day) for day, _, _ in bets if age(day) < date.max), default=date.min)
    waits = lambda day: age(day) == date.max or newest - age(day) <= timedelta(days=60)
    stop = min((str(day) for day, _, won in bets if won is None and waits(day)), default=None)
    for day, cost, won in bets:
        if won is not None and (stop is None or str(day) < stop):
            days.setdefault(day, []).append(won / cost - 1)
    for day in sorted(days):
        money *= 1 + STAKE * sum(days[day]) / len(days[day])
    return round(money, 3)
