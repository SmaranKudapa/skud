"""Shares of AI companies on the AI Gateway leaderboard (CC-BY 4.0, Vercel): do they agree with how questions were settled? Saves nothing, prints no prices of bets."""
import base64
import gzip
import json

import pandas as pd

from . import heat
from .later import pages

URL = "https://vercel.com/api/ai/leaderboard-export?dataset={}&modality={}&from={}&to={}"


def main():
    out = {}
    for ds, mod in (("labs", "all"), ("labs", "text"), ("models", "all")):
        for a, b in (("2025-10-01", "2025-12-31"), ("2026-01-01", "2026-03-31"), ("2026-04-01", "2026-06-30"), ("2026-07-01", "2026-09-30"), ("2026-10-01", "2026-12-24")):
            try:
                d = json.loads(heat.get(URL.format(ds, mod, a, b)))
            except Exception as e:
                print("LOOK", ds, mod, a, repr(e)[:200])
                continue
            r = pd.DataFrame(d["rows"])
            print("LOOK", ds, mod, a, {k: v for k, v in d.items() if k != "rows"}, len(r), list(r.columns), r.head(2).to_dict("records") if len(r) else "", flush=True)
            if ds == "labs" and len(r):
                out[f"{mod} {a}"] = r.to_csv(index=False)
    vals = {}
    for s in "KXZAIVSPEND KXZAIVREQ KXOSSPEND KXOPENVSPEND KXOPENVREQ KXOPENSOURCESHARE KXMOONVSPEND KXGOOGVSPEND KXGOOGVREQ KXDEEPVREQ KXANTHVSPEND KXANTHVREQ".split():
        ms = {m["ticker"]: m for p in ("historical/markets?", "markets?status=settled&") for m in pages(f"{p}series_ticker={s}", "markets")}
        vals[s] = {e: v for e, v in {(m["event_ticker"].split("-")[1]): m.get("expiration_value") for m in ms.values()}.items()}
        m = min(ms.values(), key=lambda m: m["close_time"])
        print("LOOK first", s, m["open_time"][:16], m["close_time"][:16], m["rules_primary"][:260], "|", (m.get("rules_secondary") or "")[:420].replace("\n", " "), flush=True)
    b = base64.b64encode(gzip.compress(json.dumps({"rows": out, "settled": vals}).encode(), 9)).decode()
    for i in range(0, len(b), 4000):
        print("BLOB", b[i:i + 4000])


if __name__ == "__main__":
    main()
