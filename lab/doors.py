"""Rehearses the airport bet on last week's question. Saves nothing and prints no prices."""
import pandas as pd

from . import club
from .later import pages


def main():
    club.questions = lambda s: pages(f"markets?status=settled&series_ticker={s}", "markets")
    asked = {}
    club.bet = lambda i, k, chance: asked.update(chance) or {"ok": 1}
    for key, make in club.airports_now(pd.Timestamp("2026-12-17 18:00", tz="UTC").to_pydatetime()):
        print("LOOK", key, make(), len(asked), "answers; our chances from the lowest line to the highest:", [round(v, 2) for _, v in sorted(asked.items(), key=lambda x: float(x[0].split("-A")[1]))])


if __name__ == "__main__":
    main()
