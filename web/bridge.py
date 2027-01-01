"""Runs inside the browser (Pyodide) and hands results to the page as JSON."""
import json

from edge_validator import list_strategies, load_candles, load_trades, validate


def inspect(path):
    try:
        return json.dumps({"names": list_strategies(path)})
    except Exception as error:  # shown to the user, never hidden
        return json.dumps({"error": str(error)})


def run(path, strategy, trials, candle_path, pair):
    try:
        trades = load_trades(path, strategy or None)
        candles = None
        if candle_path:
            pairs = {t.pair for t in trades}
            if not pair and len(pairs) > 1:
                raise ValueError("several pairs in the trades: type which pair the candles are for")
            candles = {pair or next(iter(pairs), ""): load_candles(candle_path)}
        report = validate(trades, trials=trials, candles=candles)
        return json.dumps({"report": report.to_dict()})
    except KeyError as error:
        return json.dumps({"error": f"missing column {error}"})
    except Exception as error:  # shown to the user, never hidden
        return json.dumps({"error": str(error)})
