# Skud

Five agents that look for trading strategies, throw out the fakes and paper trade the rest. Paper only: no code here can place an order. Not financial advice.

| Agent | Job |
|---|---|
| Scout | Thinks up strategies: random ones, ones like what has worked, and changed copies of strong ones |
| Tester | Backtests each one and runs four checks |
| Judge | Opens the sealed years, once per family of strategies |
| Trader | Paper trades the best 12, $10,000 each |
| Coach | Retires what breaks and tells Scout where to look next |

They run four times a day on GitHub Actions. Each saves its work when it finishes, and `site/` shows it.

```bash
pip install -r requirements.txt
python -m pytest -q tests
python -m skud.run all --practice    # bundled prices, no keys
python -m skud.run prove             # made-up markets: does it tell real from fake?
```

Real runs need `ALPACA_KEY_ID` and `ALPACA_SECRET_KEY` as Actions secrets. A Trading account's paper keys work, and so do a Broker sandbox's client ID and secret.

## The checks
Fixed in `skud/checks.py` before anything was scored: makes money at double costs, beats random picks by a margin that grows with every attempt, works in most eras, survives small changes, and works in sealed years it never saw.

## Limits
- The stock list was picked today, so it leans towards winners. Random controls swap like for like, which removes most of that.
- Paper fills are simulated at the next day's close plus 0.05% a side. No orders are sent.
- Small real edges are usually rejected. See `data/proof.json`.
- "On trial" means not proven. Those have failed or not yet faced at least one check.
