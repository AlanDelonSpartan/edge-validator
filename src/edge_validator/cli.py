"""Command line: edge-validator trades.csv --trials 20"""
from __future__ import annotations

import argparse
import json
import sys

from .core import Report, validate
from .loaders import load_candles, load_trades


def _pct(value: float | None) -> str:
    return "n/a" if value is None else f"{value * 100:+.3f}%"


def _rate(value: float | None) -> str:
    return "n/a" if value is None else f"{value * 100:.1f}%"


def render(r: Report) -> str:
    rows = [
        ("Trades", str(r.trades)),
        ("Win rate / break-even", f"{_rate(r.win_rate)} / {_rate(r.break_even_win_rate)}"),
        ("Average trade", _pct(r.expectancy)),
        ("95% interval", f"{_pct(r.ci_low)} .. {_pct(r.ci_high)}"),
        ("Profit factor", "n/a" if r.profit_factor is None else f"{r.profit_factor:.2f}"),
        ("Max drawdown (sum of trades)", _rate(r.max_drawdown)),
        (f"Luck p-value (x{r.trials} trials)", f"{r.p_value:.4f} -> {r.p_adjusted:.4f}"),
        ("Most recent trades, average", _pct(r.holdout_expectancy)),
        ("Average without best 2%", _pct(r.expectancy_without_top)),
    ]
    if r.random_p_value is not None:
        rows.append(("Random entries", f"{_pct(r.random_expectancy)}, p = {r.random_p_value:.4f}"))
    if r.trades_needed is not None:
        rows.append(("Trades needed for this edge", f"~{r.trades_needed}"))
    lines = [f"VERDICT: {r.verdict}", ""]
    lines += [f"  {name:<32}{value}" for name, value in rows]
    for title, items in (("Why", r.reasons), ("Warnings", r.warnings)):
        if items:
            lines += ["", f"{title}:"] + [f"  - {item}" for item in items]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="edge-validator", description="Is your backtest an edge, or luck?"
    )
    parser.add_argument("trades", help="CSV, or a Freqtrade backtest .json / .zip")
    parser.add_argument("--strategy", help="strategy name, if the export holds several")
    parser.add_argument("--trials", type=int, default=1,
                        help="how many variants you tried before this one (default 1)")
    parser.add_argument("--candles", action="append", default=[], metavar="PAIR=FILE",
                        help="candle CSV (date, close) for the random-entry check; repeatable")
    parser.add_argument("--fee", type=float, default=0.001,
                        help="cost per side for random entries (default 0.001 = 0.1%%)")
    parser.add_argument("--min-trades", type=int, default=100)
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--json", action="store_true", help="print JSON")
    args = parser.parse_args(argv)
    try:
        candles = {}
        for item in args.candles:
            pair, sep, file = item.partition("=")
            if not sep:
                raise ValueError(f"--candles expects PAIR=FILE, got {item!r}")
            candles[pair] = load_candles(file)
        report = validate(
            load_trades(args.trades, args.strategy), trials=args.trials, candles=candles,
            fee=args.fee, min_trades=args.min_trades, seed=args.seed,
        )
    except (OSError, ValueError, KeyError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    print(json.dumps(report.to_dict(), indent=2) if args.json else render(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
