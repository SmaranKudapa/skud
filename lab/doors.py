"""How some young number questions settle, and how their answers move from one to the next. Saves nothing, prints no prices of bets."""
import json

import numpy as np
import pandas as pd

from . import club, heat
from .later import pages


def main():
    names = [x["ticker"] for x in json.loads(heat.get(f"{club.API}/series"))["series"] if "Vercel" in json.dumps(x.get("settlement_sources") or "") or "OpenRouter" in json.dumps(x.get("settlement_sources") or "")]
    print("LOOK", len(names), names)
    shown = 0
    for s in names + ["KXSOFRD", "KXJOBLESSCLAIMS", "KXSPRLVL", "KXCONTCLAIMS", "KXEIACRUDEW", "KXTECHLAYOFF"]:
        ms = {m["ticker"]: m for p in ("historical/markets?", "markets?status=settled&") for m in pages(f"{p}series_ticker={s}", "markets")}
        ms = sorted(ms.values(), key=lambda m: m["close_time"])
        if len(ms) < 8:
            continue
        m = ms[-1]
        d = pd.DataFrame([(q["event_ticker"], q["close_time"], pd.to_numeric(str(q.get("expiration_value")).replace("%", "").replace(",", "").replace("$", ""), errors="coerce"), float(q.get("volume_fp") or 0)) for q in ms], columns=["e", "t", "v", "n"])
        g = d.groupby("e").agg(t=("t", "first"), v=("v", "first"), n=("n", "sum"), k=("e", "size")).sort_values("t")
        c = g.v.diff().dropna()
        print("LOOK", s, len(g), "questions", len(ms), "answers", g.t.iloc[0][:16], g.t.iloc[-1][:16], "values", int(g.v.notna().sum()), "typical", round(float(g.v.mean()), 2), "step", round(float(c.abs().median()), 3), "sd", round(float(c.std()), 3), "steps follow each other", round(float(c.autocorr(1)), 2), round(float(c.autocorr(2)), 2),
              "traded per question", int(g.n.median()), "answers with 20 or more traded", int((d.n >= 20).sum()), "strikes", [q.get("floor_strike") for q in ms if q["event_ticker"] == m["event_ticker"]][:9], m.get("strike_type"), flush=True)
        if shown < 2 or not s.endswith(("SPEND", "REQ")):
            shown += 1
            print("LOOK   rules", m["ticker"], m["open_time"][:16], m["close_time"][:16], "|", m["rules_primary"][:700], "|", (m.get("rules_secondary") or "")[:1500].replace("\n", " "), flush=True)
    for u in ("https://vercel.com/ai-gateway/leaderboards", "https://openrouter.ai/rankings", "https://markets.newyorkfed.org/api/rates/secured/sofr/last/5.json"):
        try:
            print("LOOK DOOR", u, heat.get(u)[:300].replace("\n", " "))
        except Exception as e:
            print("LOOK DOOR", u, repr(e)[:150])


if __name__ == "__main__":
    main()
