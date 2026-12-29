"""Which kinds of question have been asked most since February 2026, leaving out sports, coins, stock indexes and speeches? Counts only: no prices, no winners. Saves nothing."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

from . import club, later

SKIP = {"Sports", "Crypto", "Financials", "Mentions"}


def count(s):
    try:
        ms = {m["ticker"]: m for p in ("historical/markets?", "markets?status=settled&") for m in later.pages(f"{p}series_ticker={s['ticker']}", "markets")
              if m.get("result") in ("yes", "no") and m["close_time"] >= "2026-01-29" and float(m.get("volume_fp") or 0) >= 200}
    except Exception as e:
        return s, None, str(e)[:80]
    return s, ms, ""


def main():
    every = [s for s in club.ask("series?include_volume=true")["series"] if s.get("category") not in SKIP and "MENTION" not in s["ticker"]]
    print("LOOK series", len(every), Counter(s.get("category") for s in every).most_common(), flush=True)
    often = [s for s in every if s.get("frequency") in ("hourly", "daily", "weekly", "monthly") and float(s.get("volume_fp") or s.get("volume") or 0) >= 20000]
    print("LOOK asked often and traded", len(often), flush=True)
    with ThreadPoolExecutor(4) as pool:
        got = list(pool.map(count, often))
    print("LOOK failed", [(s["ticker"], e) for s, ms, e in got if ms is None][:10])
    rows = [(len({m["event_ticker"] for m in ms.values()}), len(ms), s, max(m["close_time"] for m in ms.values())[:10]) for s, ms, e in got if ms]
    for q, n, s, last in sorted(rows, key=lambda r: -r[0])[:230]:
        src = ",".join(x.get("name", "") for x in (s.get("settlement_sources") or []))[:40]
        print("LOOK", s["category"][:13], "|", s["ticker"], "|", s["title"][:60], "|", s["frequency"], "| questions", q, "| answers", n, "| last", last, "|", src)


if __name__ == "__main__":
    main()
