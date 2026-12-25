"""Writes down prediction market prices as they are now. python -m pc.collect <folder>

What a question cost at some hour can hardly be found out later, so having it makes for better tests. Reads public prices without a key. The files stay on this
computer: Kalshi lets members use its data for their own trading, not pass it on."""
import gzip
import json
import sys
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

KALSHI = "https://external-api.kalshi.com/trade-api/v2/markets?status=open&limit=1000&series_ticker="
SERIES = """KXERCOTNORTHW KXERCOTWESTW KXERCOTHOUW KXMISOINDW KXPJMWESTW KXPJMDOMW KXPJMAEPDAYW KXTXERCOTPEAKD KXTSAW KXTSAD KX30YMORTW KXRAIN KXSNOW KXJOBLESSCLAIMS KXTGAW
            KXRAINNYCM KXRAINCHIM KXRAINMIAM KXRAINSEAM KXRAINSFOM KXRAINLAXM KXRAINHOUM KXRAINDALM KXRAINDENM KXRAINAUSM
            KXTRUMPMENTION KXSECPRESSMENTION KXWARSHMENTION KXVANCEMENTION KXUSFLYCAN
            KXSUEZWEEKLY KXPANAMAWEEKLY KXHORMUZWEEKLY KXBABELMANDEBWEEKLY KXBIGGESTQUAKE""".split()
OTHERS = {"ercot": "https://www.ercot.com/api/1/services/read/dashboards/systemWidePrices.json"}          # this week's Texas power prices, for the weekly question
KEEP = ("ticker", "yes_bid_dollars", "yes_ask_dollars", "last_price_dollars", "volume_fp", "open_interest_fp", "yes_bid_size_fp", "yes_ask_size_fp")


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "skud/1.0", "Accept": "application/json"}), timeout=40) as r:
        return json.load(r)


def main(folder, get=get, wait=time.sleep):
    now, n, lines = datetime.now(timezone.utc), 0, []
    for s in SERIES:
        try:
            m = get(KALSHI + s).get("markets", [])
        except Exception as e:                                          # one that doesn't answer mustn't stop the others
            print(s, type(e).__name__)
            continue
        n += len(m)
        lines.append({"at": now.isoformat(timespec="seconds"), "of": s, "prices": [[q.get(k) for k in KEEP] for q in m]})
        wait(.3)
    for name, url in OTHERS.items():
        try:
            lines.append({"at": now.isoformat(timespec="seconds"), "of": name, "raw": get(url)})
        except Exception as e:
            print(name, type(e).__name__)
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    with gzip.open(folder / f"{now:%Y-%m-%d}.jsonl.gz", "at", encoding="utf-8") as f:
        f.writelines(json.dumps(x, separators=(",", ":")) + "\n" for x in lines)
    print(n, "prices")


if __name__ == "__main__":
    main(sys.argv[1])
