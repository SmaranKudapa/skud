"""How sure can we be of bets that are still coming in? A number that may be looked at every day.

An ordinary luck check may only be read once, at a time fixed beforehand. Whoever looks every day and stops at a good moment fools himself. This one may be watched: imagine a doubter who believes every price was fair, and
play with pretend money against him, a quarter of what is in hand on each day of buying, spread over that day's bets. If he is right the money can't be expected to grow, and the chance that it EVER reaches 100 times the start
is below 1 in 100 (Ville, 1939). Shafer (2021) and Ramdas and others (2023) made this into a method, and arXiv 2609.27051 (2026) uses it to referee trading ideas proposed by AI.

Straightened on 31 December 2026. Before, a quarter was staked on each day of SETTLING, as if every bet had been over before the next was bought, and open bets were left out. With fair prices that reached 100 in 14 to 40% of
cases where bets overlapped by a week to a month, and always where "yes" is known early and "no" only at the end. Now it is money that could really have been held: what is staked is gone until the answer is known,
only money in hand can be staked, and an open bet counts for nothing. So it can fall while bets are open, but it can't be fooled by them.
"""
STAKE, SURE, LAST, OPEN = .25, 100, 100, "9999"          # OPEN: a day later than any other, for bets of which nobody wrote down when they were known


def proof(bets):
    """bets: (day bought, day the answer was known, price paid with fee, 1 if won, 0 if lost or None while open). Every bet belongs in here, the open ones too.
    Or (day, price, won) for bets that are always over before the next day's are bought."""
    days, hand, out = {}, 1.0, []
    for b in bets:
        bought, known, cost, won = b if len(b) == 4 else (b[0], *b)
        days.setdefault(bought, []).append((known, cost, won))
    for day in sorted(days):
        hand, out = hand + sum(v for k, v in out if k < day), [(k, v) for k, v in out if k >= day]
        part = STAKE * hand / len(days[day])
        hand -= STAKE * hand
        out += [(known, part / cost * won) for known, cost, won in days[day] if won is not None]
    return round(hand + sum(v for _, v in out), 3)


def behind(bets):
    """Has it lost money on the last 100 bets that were settled? A proof stays high long after an idea has stopped working: on made-up bets 24 of 36 still stood over 100 half a year later. None with fewer bets."""
    done = sorted((b if len(b) == 4 else (b[0], *b) for b in bets), key=lambda b: (b[1], b[0]))
    last = [won - cost for _, _, cost, won in done if won is not None][-LAST:]
    return sum(last) < 0 if len(last) == LAST else None
