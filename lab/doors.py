"""Rehearses the live paper bets with the clock set back. Saves nothing and prints no prices."""
import pandas as pd

from . import club


def main():
    for idea, todo, at in (("rain", club.rain_now, "2026-12-23 22:30"), ("mortgages", club.mortgages_now, "2026-12-23 22:00"), ("airports", club.airports_now, "2026-12-24 17:30")):
        n = 0
        for key, make in todo(pd.Timestamp(at, tz="UTC").to_pydatetime()):
            n += 1
            real, asked = club.bet, {}
            club.bet = lambda i, k, chance: asked.update(chance) or {"ok": 1}
            try:
                make()
                side = [s for t in list(asked)[:6] for s, p in club.offers(t).items() if p is not None]
                print("LOOK", idea, key, "answers", len(asked), "our chances add up to", round(sum(asked.values()), 2), "offers found", len(side), flush=True)
            except Exception as e:
                print("LOOK", idea, key, "ERROR", repr(e)[:300], flush=True)
            club.bet = real
        print("LOOK", idea, n, "questions")


if __name__ == "__main__":
    main()
