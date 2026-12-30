"""What a trade really costs, from the practice orders, for everything that looks ahead.

The tests assume 0.05% for every purchase and sale (engine.COST), and that stays as it is: a rule that has been judged is never judged again by other marks. But paper trading from now on, and the breaker, use what orders have cost.
One day's orders all go out within minutes of each other, so a market that moves in those minutes looks like a cost, or a gift. Two things against that. Purchases and sales are averaged apart and count half each, since a move that hurts
the one helps the other. And it is days that count, not orders: ten imagined days at 0.05% are mixed in, so that one odd day changes little and thirty change nearly everything. Never below 0.05%.
"""
import json

from .store import ROOT

COST = 0.0005          # the same as engine.COST, written again because the practice accounts run without numpy

START = 10
OLD = ("2026-12-29", 0.001544)          # the first day, before the two sides were kept apart


def note(book, day, side, dollars, paid):
    """One filled order. paid: dollars lost against the price just before it."""
    d = book["costs"].setdefault("days", {}).setdefault(day, {})
    x = d.setdefault(side, [0, 0.0, 0.0])
    x[0], x[1], x[2] = x[0] + 1, round(x[1] + dollars, 2), round(x[2] + paid, 5)


def one_day(d):
    """A day's cost, or None where only one side traded: then a move of the market can't be told from a cost, so it counts half (see cost)."""
    sides = [x[2] / x[1] for x in d.values() if x[1] > 0]
    return (sum(sides) / len(sides), len(sides) / 2) if sides else (0.0, 0.0)


def cost(root=ROOT, book=None):
    f = root / "data" / "lives.json"
    if book is None:
        book = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    c = book.get("costs") or {}
    got = [one_day(d) for d in (c.get("days") or {}).values()] + ([(OLD[1], .5)] if c.get("n") else [])
    return max(COST, (START * COST + sum(v * w for v, w in got)) / (START + sum(w for _, w in got)))
