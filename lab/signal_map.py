"""Where is there anything to find? Looks at all tests of a kind at once, instead of one at a time. Standard library only.   python -m lab.signal_map

Every test gives a score: how many standard errors it was from nothing. If a whole kind of idea is worthless, its scores spread like luck, with a spread of 1. What is above that is real difference between ideas. So the spread of
hundreds of FAILED tests says whether it is worth writing more of them, long before one passes. It is empirical Bayes, as in Chen and Dim, "High-throughput asset pricing" (arXiv 2311.10685), who find that looking family by family like
this foretells later years as well as anything does.
  real     the spread left once luck is taken out: sqrt(spread squared - 1)
  keep     how much of a score to believe: 1 - 1 / spread squared. A score of 2 in a kind that keeps nothing is worth nothing
  says     "winners" if far more tests than luck allows were above 2 (less than 1% likely by luck), "losers" if only below -2, else "luck". Losers are of little use: the other side of a loss mostly goes to costs
  left     how many of the next 100 ideas of the kind could truly be more than 3 standard errors ahead, seen as kindly as the numbers allow (the spread at the upper end of its 95% range, the ideas shaped like a bell)
  stop     True if there are at least 100 tests and `left` is under a quarter of one idea. Then nobody writes more of the kind, unless a new idea uses a source of data that no earlier one used
  believed the kind's best tests, after pulling every score towards its kind's average by that much. Nothing is ever judged by it. It says where to look, and what to expect
Repeats, repairs and second looks are left out, or one lucky idea would count many times. Rules much alike still make a kind look narrower or wider than it is, so small differences mean nothing.
Corrected on 31 December 2026, some hours after the first version: ideas about when to hold a fund save p and no score, so the first map left them out and called all stock ideas luck. They are a kind of their own now, scored from p. Many of
them were judged with a luck check that was too kind on wild days (clock.py), which explains about two of nine winners, not nine.
Written on 31 December 2026, `left` and `stop` added the same day. Writes site/signal.json."""
import json
import math
from datetime import datetime, timezone
from pathlib import Path
from statistics import NormalDist
from statistics import NormalDist

ROOT = Path(__file__).resolve().parent.parent
MILLS = [("mill", "Formulas for single companies", "stocks"), ("fundmill", "When to hold a fund", "stocks"), ("pickmill", "Which funds to hold", "stocks"), ("centurymill", "49 industries since 1926", "stocks"),
         ("signalmill", "Funds that follow Kalshi", "stocks"), ("askmill", "Kinds of question", "bets"), ("gamemill", "Games", "bets"), ("oddsmill", "Bookmakers' odds", "bets")]
FEW, ENOUGH, HOPE = 15, 100, .25


def rare(got, luck):
    """How often luck alone would give at least this many, if it gives `luck` on average (Poisson)."""
    return 1 - sum(math.exp(-luck) * luck ** k / math.factorial(k) for k in range(got))


def luck_of(x):
    return next((c for c in x.get("checks") or [] if c["check"] == "luck"), None)


def score(p):
    """The standard errors that go with a chance of luck, at most 4 either way."""
    return max(-4.0, min(4.0, NormalDist().inv_cdf(1 - min(max(p, 1e-9), 1 - 1e-9))))


def lone(x):
    return not any(x.get(k) for k in ("twin", "copy", "from")) and isinstance((x.get("first") or {}).get("z"), (int, float))


def left(n, mean, var):
    """Of 100 new ideas, how many could truly be above 3? The highest spread that would still give one as narrow as this 1 time in 20 (chi-square, Wilson and Hilferty 1931)."""
    d, N = n - 1, NormalDist()
    most = d * var / (d * (1 - 2 / (9 * d) + N.inv_cdf(.05) * math.sqrt(2 / (9 * d))) ** 3)
    return 100 * N.cdf((mean - 3) / math.sqrt(most - 1)) if most > 1 else 0.0


def kind(name, lab, tests):
    """tests: [(score, name, later score or None)]"""
    z = [t[0] for t in tests]
    n, mean = len(z), sum(z) / len(z)
    var = sum((v - mean) ** 2 for v in z) / (n - 1)
    keep = max(0.0, 1 - 1 / var) if var > 0 else 0.0
    if (var - 1) / math.sqrt(2 / n) < 1.64:                           # not clearly wider than luck
        keep = 0.0
    best = sorted(((mean + keep * (v - mean), v, what) for v, what, _ in tests), reverse=True)[:3]
    again = [(v, later) for v, _, later in tests if later is not None]
    up, down, luck = sum(v > 2 for v in z), sum(v < -2 for v in z), .0228 * n
    says = "winners" if up and rare(up, luck) < .01 else "losers" if down and rare(down, luck) < .01 else "luck"
    hope = left(n, mean, var) if var > 0 else 0.0
    return {"name": name, "lab": lab, "says": says, "left": round(hope, 2), "stop": n >= ENOUGH and hope < HOPE, "n": n, "mean": round(mean, 2), "spread": round(math.sqrt(var), 2), "real": round(math.sqrt(max(0, var - 1)), 2) if keep else 0, "keep": round(keep, 2),
            "up": up, "down": down, "luck": round(luck, 1), "scores": sorted(round(max(-6, min(6, v)), 1) for v in z),
            "best": [{"name": w, "score": round(v, 2), "believed": round(b, 2)} for b, v, w in best],
            "again": {"n": len(again), "first": round(sum(a for a, _ in again) / len(again), 2), "then": round(sum(b for _, b in again) / len(again), 2)} if again else None}


def look(root=ROOT):
    read = lambda f: json.loads((root / f).read_text(encoding="utf-8")) if (root / f).exists() else []
    out = []
    for f, name, lab in MILLS:
        T = [(x["first"]["z"], x["name"], (x.get("exam") or {}).get("z") if not (x.get("exam") or {}).get("why") else None) for x in read(f"data/{f}.json") if lone(x)]
        if len(T) >= FEW:
            out.append(kind(name, lab, T))
    days = {x["id"] for x in read("site/lab.json") if luck_of(x) and (luck_of(x).get("z") is None or x["id"] in ("januaryfunds", "swap", "farshares"))}      # ideas about WHEN to hold a fund save p and no z
    for f, name, lab, of in (("site/lab.json", "Picking companies, by hand", "stocks", lambda i: i not in days), ("site/lab.json", "Days to hold a fund, by hand", "stocks", lambda i: i in days),
                             ("site/questions.json", "Betting ideas tested by hand", "bets", lambda i: True)):
        T = []
        for x in read(f):
            c = luck_of(x)
            if c and of(x["id"]) and not x["id"].endswith(("_again", "_old")) and x["id"] not in ("house", "patient"):      # those two posted offers instead of taking them, which loses in a way of its own
                z, later = c.get("z") if x["id"] not in days else score(c["got"]), luck_of(x.get("sealed") or {})
                if z:
                    T.append((z, x["name"], score(later["got"]) if later and lab == "stocks" else None))
        if len(T) >= FEW:
            out.append(kind(name, lab, T))
    return sorted(out, key=lambda k: (["winners", "luck", "losers"].index(k["says"]), -k["up"] / k["luck"]))


def main():
    k = look()
    (ROOT / "site" / "signal.json").write_text(json.dumps({"at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "kinds": k}), encoding="utf-8")
    for x in k:
        print(f"{x['name']:32} {x['says']:8} {x['n']:4} tests  mean {x['mean']:5}  spread {x['spread']:4}  real {x['real']:4}  above 2: {x['up']} (luck {x['luck']})  below -2: {x['down']}  later {x['again']}  left {x['left']}{'  STOP' if x['stop'] else ''}")


if __name__ == "__main__":
    main()
