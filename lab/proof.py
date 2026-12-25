"""How sure can we be of bets that are still coming in? A number that may be looked at every day.

An ordinary luck check may only be read once, at a time fixed beforehand. Whoever looks every day and stops at a good moment fools himself. This one may be watched: imagine a doubter who believes every price was fair, and
play with pretend money against him, a quarter of it each day, spread over that day's bets. If he is right the money can't be expected to grow, and the chance that it EVER reaches 100 times the start is below 1 in 100 (Ville,
1939). Shafer (2021) and Ramdas and others (2023) made this into a method, and arXiv 2609.27051 (2026) uses it to referee trading ideas proposed by AI.
"""
STAKE, SURE = .25, 100


def proof(bets):
    """bets: (day, price paid with fee, 1 if won). Bets of one day are settled together, so they share the stake."""
    days, money = {}, 1.0
    for day, cost, won in bets:
        days.setdefault(day, []).append(won / cost - 1)
    for day in sorted(days):
        money *= 1 + STAKE * sum(days[day]) / len(days[day])
    return round(money, 3)
