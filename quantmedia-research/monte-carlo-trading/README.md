# Monte Carlo trading simulation

Code and data behind
[What 100,000 paths reveal about drawdown, risk and position sizing](https://quantmedia.io/learn/monte-carlo-trading-drawdown-position-sizing.html).

**Everything here is synthetic.** The trades are invented. Nothing in this folder
is evidence about a market, a strategy or a trader.

| File | Contents |
|---|---|
| `mc.py` | Four ways to draw trades, path statistics, exact answers and full enumeration |
| `run.py` | Every experiment of the article, with fixed seeds. About two minutes, no internet |
| `datasets/` | Two lists with the same ten returns in different order |
| `outputs/scenarios.csv` | 44 scenarios, simulated and exact values side by side |
| `outputs/results.json` | Everything the article shows |

```bash
pip install -r ../requirements-verified.txt
python run.py
python ../tests/test_monte_carlo_trading.py     # 9 tests
```

To try your own numbers without Python, use the
[Monte Carlo trading simulator](https://quantmedia.io/tools/monte-carlo-trading-simulator.html).
It is a separate implementation in JavaScript, tested against the same exact values.

Free to use and cite with attribution. Code: MIT.
