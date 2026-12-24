"""Knocks on possible data sources and prints what answers. Saves nothing."""
import pandas as pd

from . import live


def main():
    today = pd.Timestamp.now("UTC").tz_convert(None).normalize()
    for city in ("nyc", "chicago", "los-angeles"):
        print("LOOK DRY RUN", live.decide(city, today, today - pd.Timedelta(days=1)), flush=True)
    book = [{"city": "nyc", "day": "2026-12-22", "answer": "46°F to 47°F", "side": "yes", "paid": .4}]
    live.settle(book)
    print("LOOK SETTLED", book)
    print("LOOK HIGHS", live.hourly_high("KLGA", today - pd.Timedelta(days=5), today - pd.Timedelta(days=1)).to_dict())


if __name__ == "__main__":
    main()
