"""Six ways of betting on Kalshi's questions, side by side, with pretend money at the prices really on offer. Written down on 25 December 2026, before the first bet. Nothing is ever bought: no key, no account.

  weather     tomorrow's rain in twenty cities and highest temperature in eight, from the government's forecast
  forecaster  a dozen questions a day, answered without seeing a price (ask.py). Its answer counts for half, the price for the other half
  careful     everything Skud has an opinion on, but only what looks 15 cents too cheap, with half the usual stake
  full        everything Skud has an opinion on, and only its own opinion counts. Every answer that looks too cheap, not just the best one
  favourite   the likeliest answer, if it costs 80 to 95 cents. The crowd tends to pay too much for long shots, so favourites are a little cheap (seventeen.py). Skud's opinion isn't asked
  monkey      a random answer and side. Whoever can't beat the monkey knows nothing

A life     starts with $10,000. When it has lost 30% it stops betting and a new one starts the next day. Its open bets still run out. An open bet counts at what it cost.
Which      the same questions for all: those club.py works out a chance for. Every question is looked at once.
A bet      only what still looks 8 cents too cheap after fees, at 5 to 95 cents. Favourite and monkey pay the best offer and up to a cent more.
Stake      a quarter of what Kelly (1956) says for that chance, 5% of the life at most. Full send: half of it, 10% at most for one answer and 20% for one question. Favourite and monkey: 2%.
True to life   Whole contracts, only as many as are on offer at that moment at such prices, taken from the cheapest up. Kalshi's 7% fee rule, rounded up to the next cent for every bet. If only 12 contracts are there, the bet is 12 contracts.
Private    Kalshi lets members use its data for their own trading, not pass it on. The book is kept encrypted, and only totals are shown, from five settled bets on.

Known weakness   Each life acts as if it were the only one taking the offers, and as if they were still there a second later. Kalshi's demo isn't used, because its prices needn't be those of the real market.
"""
import json
import math
import random
from collections import defaultdict

from cryptography.fernet import InvalidToken

from skud.store import ROOT, now

from . import bets as B
from .proof import OPEN, SURE, behind, proof

BOOK, SHOWN = ROOT / "data" / "stakes.bin", ROOT / "site" / "stakes.json"
NAMES = {"weather": "Weather", "forecaster": "Forecaster", "careful": "Careful", "full": "Full send", "favourite": "Favourites", "monkey": "Monkey"}
START, OUT, FEW = 10000.0, .70, 5
WHAT = {"weather": ("rain", "heat"), "forecaster": ("forecasts",)}             # the others look at everything
EDGE = {"careful": .15}
STAKE = {"weather": (.25, .05, .05), "forecaster": (.25, .05, .05), "careful": (.125, .025, .025), "full": (.5, .10, .20)}          # share of Kelly, most for one answer, most for one question
FLAT = .02
SUBJECTS = {"rain": "Rain", "heat": "Temperature", "airports": "Airports", "mortgages": "Mortgage rates", "forecasts": "The world"}


def fresh(how, n, day):
    return {"id": f"{how}-{n}", "how": how, "n": n, "start": day, "ended": None, "why": None, "cash": START, "bets": [], "curve": []}


def worth(life):
    return life["cash"] + sum(b["cost"] for b in life["bets"] if b["won"] is None)


def begin(book, day):
    for how in NAMES:
        mine = [x for x in book["lives"] if x["how"] == how]
        if not mine or (mine[-1]["ended"] and mine[-1]["ended"] < day):
            book["lives"].append(fresh(how, len(mine) + 1, day))


def fill(offers, good, budget):
    """Takes the cheapest offers first, as long as the price is good. offers: [(price, contracts)]. Gives (contracts, dollars with fees)."""
    n, paid, fees = 0, 0.0, 0.0
    for p, there in sorted(offers):
        if not .05 <= p <= .95:
            continue
        if not good(p):
            break
        most = math.floor((budget - paid - fees - .01) / (p + B.fee(p)))
        k = min(math.floor(there), most)
        if k > 0:
            n, paid, fees = n + k, paid + k * p, fees + k * B.fee(p)
        if k == most:                                                          # the money is used up
            break
    return n, round(paid + math.ceil(round(fees * 100, 6)) / 100, 2) if n > 0 else 0.0


def cheapest(offers):
    return min((p for p, n in offers if n >= 1 and .05 <= p <= .95), default=None)


def wishes(how, chance, look, value, lot):
    """[(how good, ticker, side, what is still a good price, dollars, chance)], best first."""
    out = []
    if how == "monkey":
        t = lot.choice(sorted(chance))
        side = lot.choice(("yes", "no"))
        p = cheapest(look(t)[side])
        return [(0, t, side, lambda q: q <= p + .011, FLAT * value, None)] if p else []
    for t, c in chance.items():
        for side, fair in (("yes", c), ("no", 1 - c)):
            p = cheapest(look(t)[side])
            if p is None:
                continue
            if how == "favourite":
                if p >= .80:
                    out.append((p, t, side, lambda q, p=p: q <= p + .011, FLAT * value, None))
                continue
            good, k = (lambda q, fair=fair: fair - q - B.fee(q) >= EDGE.get(how, B.EDGE)), p + B.fee(p)
            if good(p):
                part, most, _ = STAKE[how]
                out.append((fair - k, t, side, good, value * min(most, part * (fair - k) / (1 - k)), fair))
    return sorted(out, key=lambda x: (-x[0], x[1], x[2]))[:None if how == "full" else 1]


def take(book, idea, key, chance, own, look, day):
    """One question. chance, own: {ticker: chance of yes}, with and without the price mixed in. look: ticker -> {yes: offers, no: offers}."""
    seen = {}

    def once(t):
        seen[t] = seen[t] if t in seen else look(t)
        return seen[t]
    for life in book["lives"]:
        how = life["how"]
        if life["ended"] or idea not in WHAT.get(how, (idea,)) or any(b["idea"] == idea and b["key"] == key for b in life["bets"]):      # club.py's list of what it has looked at lies in another place and can be older than this book
            continue
        left = STAKE.get(how, (0, 0, FLAT))[2] * worth(life)
        for _, t, side, good, dollars, fair in wishes(how, own if how == "full" else chance, once, worth(life), random.Random(f"{idea} {key}")):
            n, cost = fill(once(t)[side], good, min(dollars, left, life["cash"]))
            if n > 0:
                life["cash"] = round(life["cash"] - cost, 2)
                left -= cost
                life["bets"].append({"idea": idea, "key": key, "ticker": t, "side": side, "n": n, "cost": cost, "fair": fair and round(fair, 4), "day": day, "won": None})


def settle(book, result, day):
    known = {}
    for life in book["lives"]:
        for b in life["bets"]:
            if b["won"] is None:
                known[b["ticker"]] = r = known[b["ticker"]] if b["ticker"] in known else result(b["ticker"])
                if r in ("yes", "no"):
                    b["won"], b["settled"] = int(r == b["side"]), day
                    life["cash"] = round(life["cash"] + b["n"] * b["won"], 2)
        if not life["ended"] and worth(life) < OUT * START:
            life.update(ended=day, why=f"Lost {1 - worth(life) / START:.0%}")


def mark(book, day):
    for life in book["lives"]:
        if not life["ended"] or any(b["won"] is None for b in life["bets"]) or not life["curve"] or life["curve"][-1][0] == day:
            life["curve"] = [c for c in life["curve"] if c[0] != day] + [[day, round(worth(life), 2)]]


def page(book, passed=0, tested=0, closer=None):
    lives, subject = [], defaultdict(list)
    for x in book["lives"]:
        done, ahead = [b for b in x["bets"] if b["won"] is not None], [b for b in x["bets"] if b["won"] is None]
        enough = len(done) >= FEW or x.get("shown")
        for b in done:
            subject[b["idea"]].append((b["n"] * b["won"] - b["cost"], b["won"], b["ticker"]))
        lives.append({k: x[k] for k in ("id", "how", "n", "start", "ended", "why")} | {"name": NAMES[x["how"]], "value": round(worth(x)) if enough else None, "curve": [[d, round(v)] for d, v in x["curve"]] if enough else [],
                     "open": len(ahead), "in": round(sum(b["cost"] for b in ahead)), "done": len(done), "won": sum(b["won"] for b in done) if enough else None})
    full = [b for x in book["lives"] if x["how"] == "full" for b in x["bets"]]
    bets = [(b["day"], b.get("settled") or OPEN, b["cost"] / b["n"], b["won"]) for b in full]
    rows, sure, lost = [b for b in full if b["won"] is not None], proof(bets), behind(bets)
    return {"at": now(), "start": START, "out": OUT, "lives": lives, "subjects": sorted([[SUBJECTS[k], len(v), sum(w for _, w, _ in v), round(sum(g for g, _, _ in v))] for k, v in subject.items() if len(v) >= FEW and len({t for _, _, t in v}) >= FEW], key=lambda s: -s[1]),
            "ready": [["An idea has passed every check", f"{passed} of {tested} tested", passed > 0], ["200 different bets settled", f"{len(rows)} so far", len(rows) >= 200],
                      ["Not luck any more", "Too early" if len(rows) < 20 else f"Proof {sure:.1f} of {SURE} needed" + (", but its last 100 bets lost money" if lost and sure >= SURE else ""), len(rows) >= 200 and sure >= SURE and not lost],
                      ["Our own forecasts are closer than the price", "Too early" if not closer or closer.get("ours") is None else "Yes" if closer["ours"] < closer["price"] else "No", bool(closer and closer.get("ours") is not None and closer["done"] >= 100 and closer["ours"] < closer["price"])],
                      ["You say yes", "Never by itself", False]]}


def load(box):
    if BOOK.exists():
        try:
            return json.loads(box.decrypt(BOOK.read_bytes()))
        except InvalidToken:                                                   # the key was changed. What was shown is kept, and new lives start
            print("The book can't be opened any more. New lives start", flush=True)
            from .climb import told
            old = json.loads(SHOWN.read_text())["lives"] if SHOWN.exists() else []
            return {"lives": [{**{k: x[k] for k in ("id", "how", "n", "start")}, "ended": x["ended"] or x["start"], "why": x["why"] or "The key was changed", "cash": x["value"] or START, "bets": [], "curve": x["curve"], "shown": x["value"] is not None} for x in old], "tries": told()}
    return {"lives": []}


def save(book, box, **more):
    text = json.dumps(book).encode()
    try:
        same = BOOK.exists() and box.decrypt(BOOK.read_bytes()) == text
    except InvalidToken:
        same = False
    if not same:                                    # locking the same book again gives other letters, so git would keep one more copy of nothing new
        BOOK.write_bytes(box.encrypt(text))
    SHOWN.write_text(json.dumps(page(book, **more), separators=(",", ":")))
