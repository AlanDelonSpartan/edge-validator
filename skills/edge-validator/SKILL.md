---
name: edge-validator
description: Checks whether a trading backtest shows a real edge or just luck. Use when the user has backtest trades (a Freqtrade export or a CSV) and asks if a strategy is profitable, reliable, overfitted or ready for live trading.
---

# Edge Validator

Run the check with the `edge-validator` program. Do not estimate the statistics yourself.

## 1. Install

Ask before installing. It needs Python 3.10 or newer, and its only dependency is NumPy.

```bash
pip install git+https://github.com/AlanDelonSpartan/edge-validator
```

If the user does not want to install anything, point them to https://alandelonspartan.github.io/edge-validator/, which runs in the browser without uploading the file.

## 2. Ask for the number of trials

Ask: "How many strategies and parameter sets did you try before this one?" Hyperopt epochs count.
This number changes the verdict more than any other setting. Never fill it in silently. If the user does not know, run it with 1 and with a cautious estimate, and show both.

## 3. Run it

```bash
edge-validator backtest-result.zip --strategy MyStrategy --trials 20 --json
```

- Trades: a Freqtrade `.zip` or `.json` export, or a CSV with a `profit_ratio` column (net of fees, `0.01` = +1%).
- `--strategy` is needed only when the export holds several strategies. The error message lists them.
- Add `--candles PAIR=candles.csv` (columns `date` and `close`, repeatable) whenever candles are available. Without them, a rising market alone can produce `EDGE`.
- `--fee` is the cost per side for the random-entry comparison. The default is `0.001`, which is 0.1%.

## 4. Report the result

Give the verdict first, then every entry in `reasons` and `warnings`.

- `EDGE`: luck is an unlikely explanation. This does not promise future profit.
- `NO EDGE`: these trades do not show an edge. A small real edge may need more trades; see `trades_needed`.
- `INSUFFICIENT DATA`: fewer than 100 trades.

Say what the check cannot see: lookahead bias, missing fees or slippage, and delisted coins.

Do not lower `--trials` or `--min-trades`, or drop trades, to get a better verdict. Do not place orders or change a live bot because of a verdict. This is a research tool, not financial advice.
