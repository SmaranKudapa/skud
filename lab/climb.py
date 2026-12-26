"""From $5 as high as it gets, on Kalshi's questions, with pretend money at the prices really on offer. Written down on 25 December 2026, before the first bet. Nothing is ever bought: no key, no account.

A try      starts with $5 and keeps everything it wins in play. Below $1 it is over, stays on the record, and a new one starts at once. Five go on at a time, each in another way.
A way      how much goes on one bet (all of it, half, a fifth, but a dollar at least) and which answers it likes: the best value, likely ones (70% or more), or long shots (35 cents or less). Nine ways in all.
Questions  the same as for the lives in stakes.py, with Skud's own opinion. A try takes the best of what one round brings, one bet a question, as long as it has money.
True to life   Whole contracts, only as many as are on offer when the bet is made, cheapest first, with Kalshi's fees rounded up to the next cent for every bet, as in stakes.py.

What it learns
  how far to trust itself   When Skud says an answer is 10 cents too cheap, how much of that turns out true? It starts at half, with a spread of .35, and every settled bet moves it by Bayes' rule: a little for one
              bet, a lot for a hundred. Once for each subject and once for each kind of price (long shots, middling, likely), and the lower one counts. Skud's opinion is then moved towards the price by that much, and
              what no longer looks 4 cents too cheap is left alone. It learns from every settled bet on Skud's opinion, the lives' too, so a subject it has stopped betting on can earn its way back.
  which way to go   A new try takes the way that has climbed highest so far (the average number of doublings, as if one more try had gone nowhere), plus a bonus for ways hardly tried. None goes on twice at a time.
  The coach (coach.py) reads both and passes them on to the researchers.

Luck       In a fair game only one try in H/5 ever gets to H dollars, whatever the way (Ville, 1939). So with ten tries, one that reaches $50 is no surprise. Fees make it harder still.
Private    As in stakes.py: no question, side or price is shown. Money is shown rounded, and only what has settled.
"""
import json
import math

from skud.store import ROOT, now

from . import bets as B
from .stakes import SUBJECTS, fill, worth

SHOWN = ROOT / "site" / "climb.json"
START, OUT, SLOTS, EDGE, FEW = 5.0, 1.0, 5, .04, 5
SIZE = {"all": 1.0, "half": .5, "fifth": .2}
TASTE = ("value", "likely", "long")
WAYS = ["all-likely", "all-value", "half-value", "fifth-value", "all-long", "half-likely", "fifth-likely", "half-long", "fifth-long"]
NAMES = {**{f"{s}-{t}": f"{a}, {b}" for s, a in (("all", "All in"), ("half", "Half"), ("fifth", "A fifth")) for t, b in (("value", "best value"), ("likely", "likely answers"), ("long", "long shots"))}}
BELIEF, SPREAD, PULL, BONUS = .5, .35, 1, .8
ZONES = {"long": "Long shots", "middle": "Middling", "likely": "Likely answers"}


# ---- learning

def zone(p):
    return "long" if p <= .35 else "likely" if p >= .70 else "middle"


def evidence(book):
    """Every settled bet on Skud's own opinion, each answer once: (idea, chance, what one contract cost with fees, won)."""
    out = {}
    for x in book.get("tries", []) + [x for x in book["lives"] if x["how"] in ("full", "weather", "careful")]:
        for b in x["bets"]:
            if b["won"] is not None and b["fair"] is not None and (b["idea"] != "forecasts" or x["how"] not in ("weather", "careful")):      # there the price is mixed in
                out.setdefault((b["ticker"], b["side"]), (b["idea"], b["fair"], b["cost"] / b["n"], b["won"]))
    return list(out.values())


def trust(rows):
    """How much of the edge Skud claims is real, 0 to 1. Each bet is one noisy look at it: what it made, against what it should have made."""
    a, b = BELIEF / SPREAD ** 2, 1 / SPREAD ** 2
    for _, fair, paid, won in rows:
        claim, noise = fair - paid, max(paid * (1 - paid), .02)
        a, b = a + claim * (won - paid) / noise, b + claim * claim / noise
    return max(0.0, min(1.0, a / b))


def lessons(book):
    rows = evidence(book)
    return ({k: [r for r in rows if r[0] == k] for k in SUBJECTS}, {k: [r for r in rows if zone(r[2]) == k] for k in ZONES})


def heights(tries):
    """{way: (tries, average doublings, score)}. The score decides what is tried next."""
    out = {}
    for w in WAYS:
        d = [math.log2(x["peak"] / START) for x in tries if x["how"] == w]
        out[w] = (len(d), sum(d) / len(d) if d else 0.0, sum(d) / (len(d) + PULL) + BONUS / math.sqrt(len(d) + 1))
    return out


# ---- playing

def begin(book, day):
    tries = book.setdefault("tries", [])
    while len(on := [x["how"] for x in tries if not x["ended"]]) < SLOTS:
        score = heights(tries)
        how = max((w for w in WAYS if w not in on), key=lambda w: score[w][2])                     # a tie goes to the one named first
        n = len(tries) + 1
        tries.append({"id": f"try-{n}", "how": how, "n": n, "start": day, "ended": None, "why": None, "cash": START, "peak": START, "bets": [], "curve": [[day, START]]})


def settle(book, result, day):
    """result: ticker -> yes, no or None."""
    known = {}
    for x in book.get("tries", []):
        new = []
        for b in x["bets"]:
            if b["won"] is None:
                t = b["ticker"]
                known[t] = r = known[t] if t in known else result(t)
                if r in ("yes", "no"):
                    b["won"], b["settled"] = int(r == b["side"]), day
                    x["cash"] = round(x["cash"] + b["n"] * b["won"], 2)
                    new.append(b)
        if new:
            v = round(worth(x), 2)
            x["peak"] = max(x["peak"], v)
            x["curve"].append([day, v])
            if not x["ended"] and v < OUT:
                lost = max((b for b in new if not b["won"]), key=lambda b: b["cost"], default=new[-1])
                x.update(ended=day, why=f"Lost its last big bet, on {SUBJECTS[lost['idea']].lower()}")


def choose(way, seen, subject, price):
    """seen: [(idea, key, ticker, side, chance, cheapest price)]. Gives (idea, key, ticker, side, chance, trust), best first, one a question."""
    taste, out = way.split("-")[1], []
    for idea, key, ticker, side, fair, p in seen:
        k = p + B.fee(p)
        t = min(subject[idea], price[zone(k)])
        edge = t * (fair - k)
        if edge < EDGE or (taste == "likely" and k + edge < .70) or (taste == "long" and p > .35):
            continue
        out.append(({"value": edge, "likely": k + edge, "long": edge / k}[taste], idea, key, ticker, side, fair, t))
    best = {}
    for x in sorted(out, key=lambda x: (-x[0], x[3], x[4])):
        best.setdefault(x[1:3], x[1:])
    return list(best.values())


def play(book, found, look, day):
    """found: [(idea, key, {ticker: chance}, {ticker: offers a moment ago})], everything one round brought. look: asks for the offers again when a bet is made."""
    seen = []
    for idea, key, own, tables in found:
        for ticker, c in own.items():
            for side, fair in (("yes", c), ("no", 1 - c)):
                p = min((p for p, n in tables.get(ticker, {}).get(side, []) if n >= 1 and .05 <= p <= .95), default=None)
                if p is not None:
                    seen.append((idea, key, ticker, side, fair, p))
    if not seen:
        return
    a, b = lessons(book)
    subject, price, fresh = {k: trust(v) for k, v in a.items()}, {k: trust(v) for k, v in b.items()}, {}
    for x in book["tries"]:
        if x["ended"]:
            continue
        size = SIZE[x["how"].split("-")[0]]
        have = {(b["idea"], b["key"]) for b in x["bets"]}
        for idea, key, ticker, side, fair, t in choose(x["how"], seen, subject, price):
            if x["cash"] < .1 * worth(x):
                break
            if (idea, key) in have:
                continue
            fresh[ticker] = fresh[ticker] if ticker in fresh else look(ticker)
            n, cost = fill(fresh[ticker][side], lambda q: t * (fair - q - B.fee(q)) >= EDGE, min(max(size * worth(x), 1), x["cash"]))
            if n > 0:
                x["cash"] = round(x["cash"] - cost, 2)
                x["bets"].append({"idea": idea, "key": key, "ticker": ticker, "side": side, "n": n, "cost": cost, "fair": round(fair, 4), "day": day, "won": None})


# ---- showing

def about(v):
    """Rounded, so a price can't be worked out from it: to half a dollar, or to two digits."""
    return round(v * 2) / 2 if v < 20 else float(f"{v:.2g}")


def page(book):
    tries, (subject, price), high = book.get("tries", []), lessons(book), heights(book.get("tries", []))
    row = lambda name, r: {"name": name, "n": len(r), "said": round(sum(x[1] for x in r) / len(r), 2) if len(r) >= FEW else None, "won": round(sum(x[3] for x in r) / len(r), 2) if len(r) >= FEW else None, "trust": round(trust(r), 2) if len(r) >= FEW else BELIEF}
    live = {k: [len(r), round(sum(x[3] - x[2] for x in r) / math.sqrt(sum(x[2] * (1 - x[2]) for x in r)), 2)] for k, r in subject.items() if len(r) >= 20}
    top = max((x["peak"] for x in tries), default=START)
    return {"at": now(), "start": START, "out": OUT, "best": about(top), "luck": round(min(1, len(tries) * START / top), 2) if tries else None,
            "tries": [{k: x[k] for k in ("id", "how", "n", "start", "ended", "why")} | {"name": NAMES[x["how"]], "value": 0.0 if x["ended"] and worth(x) < .25 else about(worth(x)), "peak": about(x["peak"]), "curve": [[d, about(v)] for d, v in x["curve"]],
                      "open": sum(b["won"] is None for b in x["bets"]), "done": sum(b["won"] is not None for b in x["bets"]), "won": sum(b["won"] or 0 for b in x["bets"])} for x in tries],
            "ways": sorted([{"name": NAMES[w], "tries": n, "average": about(START * 2 ** mean)} for w, (n, mean, _) in high.items() if n], key=lambda w: -w["average"]),
            "subjects": [row(SUBJECTS[k], r) for k, r in subject.items()], "prices": [row(ZONES[k], r) for k, r in price.items()], "live": live}


def save(book):
    SHOWN.write_text(json.dumps(page(book), separators=(",", ":")))


def told():
    """What was shown, for the day the lock on the book changes: the past stays, what was still going counts as over."""
    if not SHOWN.exists():
        return []
    return [{**{k: x[k] for k in ("id", "how", "n", "start", "peak", "curve")}, "ended": x["ended"] or x["start"], "why": x["why"] or "The key was changed", "cash": x["value"], "bets": []} for x in json.loads(SHOWN.read_text())["tries"]]
