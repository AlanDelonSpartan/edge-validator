# Edge Validator

**Is your backtest a real edge, or just luck?**

**[Try it in your browser](https://alandelonspartan.github.io/edge-validator/)**, on a phone or a computer. There is nothing to install, and your file is not uploaded anywhere.

Edge Validator reads the trades from a backtest and answers with one of three verdicts:
`EDGE`, `NO EDGE` or `INSUFFICIENT DATA`, with the reasons in plain words.

It reads Freqtrade backtest exports directly (checked against the sample exports in the Freqtrade repository),
and a simple CSV from any other tool.

## Why

Try 20 random strategies with no edge at all, keep the best one, and its backtest will often look great.
In our simulation the winner passed a normal significance test **58%** of the time.
Once Edge Validator was told that 20 variants had been tried, that fell to **7%**
(500 simulated searches, `examples/calibration.py`).

## Install the command line tool

Needs Python 3.10 or newer.

```bash
git clone https://github.com/AlanDelonSpartan/edge-validator.git
cd edge-validator
pip install .
```

## Use

```bash
edge-validator backtest-result.zip --strategy MyStrategy --trials 20
```

`--trials` is the number of strategies and parameter sets you tried before choosing this one.
Be honest with it: this number matters more than any other setting.

To check that the profit is not just a rising market, add candles:

```bash
edge-validator trades.csv --trials 20 --candles BTC/USDT=btc_1h.csv
```

### Try the included example

These trades were opened at random moments in a market that drifts up. All data is synthetic.

```bash
edge-validator examples/bull_market_trades.csv --candles DEMO/USDT=examples/bull_market_candles.csv
```

```text
VERDICT: NO EDGE

  Trades                          400
  Win rate / break-even           55.8% / 47.2%
  Average trade                   +0.275%
  95% interval                    +0.080% .. +0.473%
  Profit factor                   1.41
  ...
  Random entries                  +0.242%, p = 0.3849

Why:
  - random entries do about as well (p = 0.385)
```

A profit factor of 1.41 looks good, and without the candles this example gets `EDGE`.
The market did the work, not the strategy.

## What it checks

| Check | Question | Effect |
|---|---|---|
| Block bootstrap | Could luck alone give this average trade? | can reject |
| Trials correction (Šidák) | Is it still convincing after all the variants you tried? | can reject |
| Recent trades | Do the last 30% of trades still make money? | can reject |
| Random entries | Does your timing beat random timing? Needs candles | can reject |
| Trade count | Are there at least 100 trades? | insufficient data |
| Best 2% removed | Does all the profit come from a few trades? | warning |

## Input

**Freqtrade:** the `.zip` or `.json` file from `user_data/backtest_results`.

**CSV trades:** only `profit_ratio` is required. It is the net return after fees, as a fraction (`0.01` = +1%).

| Column | Needed for |
|---|---|
| `profit_ratio` | everything |
| `open_date`, `close_date`, `pair` | random-entry check |
| `is_short`, `leverage` | short and leveraged trades |

**CSV candles:** `date` and `close`. Dates can be ISO 8601 or Unix time.

## From an AI coding agent

The repository includes an [agent skill](skills/edge-validator/SKILL.md). Install it, then ask your agent to check a backtest:

```bash
npx skills add AlanDelonSpartan/edge-validator
```

## From Python

```python
from edge_validator import load_trades, validate

report = validate(load_trades("trades.csv"), trials=20)
print(report.verdict, report.p_adjusted)
```

## How often is it wrong?

Strategies with zero edge, 200 trades each, 2,000 simulations per row. The target is 5%.

| Returns | Wrongly called `EDGE` |
|---|---|
| Normal | 5.3% |
| Fat tails (Student t, 3 df) | 4.8% |
| Few big wins, many small losses | 3.8% |
| Winning and losing streaks (autocorrelation 0.3) | 6.1% |

## Limits

- `EDGE` means the result is hard to explain by luck. It does not promise future profit.
- `NO EDGE` means an edge was not shown. A small real edge can need far more trades.
- It cannot see lookahead bias, missing fees or delisted coins. Wrong trades in, wrong verdict out.
- "Recent trades" is only a true out-of-sample test if you did not tune on that period.
- The random-entry check uses close prices and ignores slippage, funding and overlapping positions.

This is a research tool, not financial advice.

## Contributing

Issues and pull requests are welcome, above all backtests where the verdict looks wrong.
See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

MIT
