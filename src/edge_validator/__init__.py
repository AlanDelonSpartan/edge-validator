"""Edge Validator: is a backtest result an edge, or luck?"""
from .core import Report, validate
from .loaders import Candles, Trade, list_strategies, load_candles, load_trades

__version__ = "0.2.0"
__all__ = ["Candles", "Report", "Trade", "list_strategies", "load_candles", "load_trades", "validate"]
