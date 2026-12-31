"""Says what has been learned in plain words. Every line comes from counted results, with the count beside it."""
import math

BUY = {"momentum": "Buying the biggest risers", "smooth": "Buying names that climb smoothly", "residual": "Buying names that beat the rest",
       "breakout": "Buying names near their highest price", "above_average": "Buying names far above their average price",
       "cross": "Buying names that have started to pull ahead", "consistent": "Buying names that rise on most days",
       "seasonal": "Buying names that did well this time last year", "reversal": "Buying the biggest fallers", "oversold": "Buying sudden, sharp dips",
       "bands": "Buying names far below their usual price", "pullback": "Buying long-run winners after a dip", "calm": "Buying the calmest names",
       "beta": "Buying names that barely follow the market", "laggard": "Buying what fell behind before the month ends"}
WHEN = {"costs": "fees eat the profit", "too few trades": "it trades too rarely to judge", "luck": "the profit looks like luck",
        "falling market": "it loses in falling markets", "wild market": "it struggles in jumpy markets", "one good spell": "all the profit came from one good spell",
        "worse than SPY": "just holding SPY does better", "useless exit": "selling early doesn’t help", "fragile": "a tiny change breaks it", "faded": "it stops working on paper"}
DO = {"hold longer": "holding for longer", "hold shorter": "holding for less time", "fewer names": "buying fewer names", "more names": "spreading over more names",
      "average the spans": "averaging several time spans", "look further back": "looking further back in time", "look less far back": "looking at more recent prices",
      "only in rising markets": "buying only while the market is rising", "only in rising markets, with a buffer": "sitting out until the market has clearly turned up",
      "only in calm markets": "buying only in calm markets", "only rising names": "buying only names already in an uptrend", "drop the filter": "trading in every kind of market",
      "drop the exit": "removing the sell-early rule", "suit the exit": "adding a sell-early rule that fits", "even out risk": "putting less money in jumpy names",
      "choose from everything": "choosing from every name", "stick to stocks": "choosing only single stocks", "stick to asset classes": "choosing among stocks, bonds, property and gold",
      "take anything": "being less picky"}


def learned(known, least=6, show=4):
    """The clearest lessons first: what does better or worse than its rivals by more than a coin flip would explain."""
    out = []

    def add(rows):
        n, w = sum(r[2] for r in rows), sum(r[3] for r in rows)
        base = w / n if n else 0
        if not 0 < base < 1:
            return
        for text, mark, tried, won in rows:
            z = (won - tried * base) / math.sqrt(tried * base * (1 - base))
            if tried >= least and abs(z) >= 0.7:
                out.append({"what": text[z < 0], "mark": mark, "won": won, "of": tried, "up": z > 0, "sure": abs(z) >= 2.5 and tried >= 30, "z": z})
    add([((f"{BUY[k]} works better than most ideas", f"{BUY[k]} rarely beats luck"), k, *v) for k, v in known["kinds"].items()])
    for cause in WHEN:
        add([((f"When {WHEN[cause]}, {DO[h]} often helps", f"When {WHEN[cause]}, {DO[h]} rarely helps"), None, *v)
             for c, h, v in ((*k.split("|"), v) for k, v in known["fixes"].items()) if c == cause])
    out.sort(key=lambda o: -abs(o["z"]))
    pick = [o for o in out if o["up"]][:show] + [o for o in out if not o["up"]][:show]
    return [{**o, "z": round(o["z"], 2)} for o in pick]
