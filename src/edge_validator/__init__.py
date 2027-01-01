"""Edge Validator: is a backtest result an edge, or luck?"""
from .core import Report, validate
from .loaders import Candles, Trade, load_candles, load_trades

__version__ = "0.1.0"
__all__ = ["Candles", "Report", "Trade", "load_candles", "load_trades", "validate"]
