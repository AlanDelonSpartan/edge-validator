"""Read trades (CSV or Freqtrade backtest export) and candles (CSV)."""
from __future__ import annotations

import csv
import json
import math
import zipfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import numpy as np


@dataclass(frozen=True)
class Trade:
    """One closed trade. `profit` is the NET return as a fraction (0.01 = +1%)."""

    profit: float
    opened: float | None = None  # unix seconds
    closed: float | None = None
    pair: str = ""
    short: bool = False
    leverage: float = 1.0


@dataclass(frozen=True)
class Candles:
    time: np.ndarray  # unix seconds, ascending
    close: np.ndarray


def parse_time(value: object) -> float | None:
    if value is None or str(value).strip() == "":
        return None
    text = str(value).strip()
    try:
        number = float(text)
    except ValueError:
        stamp = datetime.fromisoformat(text.replace("Z", "+00:00"))
        if stamp.tzinfo is None:
            stamp = stamp.replace(tzinfo=timezone.utc)
        return stamp.timestamp()
    return number / 1000 if number > 1e11 else number  # milliseconds -> seconds


def _trade(row: dict) -> Trade:
    raw = row.get("profit_ratio")
    if raw in (None, ""):
        raw = row.get("profit")
    if raw in (None, ""):
        raise ValueError("each trade needs a 'profit_ratio' (or 'profit') value")
    profit = float(raw)
    if not math.isfinite(profit):
        raise ValueError(f"profit must be a finite number, got {raw!r}")
    return Trade(
        profit=profit,
        opened=parse_time(row.get("open_date")),
        closed=parse_time(row.get("close_date")),
        pair=str(row.get("pair") or ""),
        short=str(row.get("is_short") or "").lower() in ("true", "1"),
        leverage=float(row.get("leverage") or 1.0),
    )


def _pick(data: dict, strategy: str | None) -> list[dict]:
    strategies = data.get("strategy")
    if not isinstance(strategies, dict) or not strategies:
        raise ValueError("no 'strategy' section: not a Freqtrade backtest export")
    if strategy is None:
        if len(strategies) > 1:
            raise ValueError(f"several strategies found, choose one: {sorted(strategies)}")
        strategy = next(iter(strategies))
    if strategy not in strategies:
        raise ValueError(f"strategy {strategy!r} not found, available: {sorted(strategies)}")
    return strategies[strategy]["trades"]


def load_trades(path: str | Path, strategy: str | None = None) -> list[Trade]:
    """Load trades from .csv, or from a Freqtrade .json / .zip backtest export."""
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix == ".csv":
        with path.open(newline="", encoding="utf-8-sig") as handle:
            rows = list(csv.DictReader(handle))
    elif suffix == ".json":
        rows = _pick(json.loads(path.read_text(encoding="utf-8")), strategy)
    elif suffix == ".zip":
        rows = None
        with zipfile.ZipFile(path) as archive:
            for name in sorted(archive.namelist()):
                if not name.endswith(".json"):
                    continue
                data = json.loads(archive.read(name))
                if isinstance(data, dict) and isinstance(data.get("strategy"), dict):
                    rows = _pick(data, strategy)
                    break
        if rows is None:
            raise ValueError("no backtest result found inside the zip")
    else:
        raise ValueError(f"unsupported file type {suffix!r}: use .csv, .json or .zip")
    trades = [_trade(row) for row in rows]
    if all(t.closed is not None for t in trades):
        trades.sort(key=lambda t: t.closed)
    return trades


def load_candles(path: str | Path) -> Candles:
    """Load a CSV with 'date' and 'close' columns."""
    with Path(path).open(newline="", encoding="utf-8-sig") as handle:
        rows = list(csv.DictReader(handle))
    if len(rows) < 2:
        raise ValueError("candle file needs at least two rows")
    time = np.array([parse_time(r["date"]) for r in rows], dtype=float)
    close = np.array([float(r["close"]) for r in rows])
    if not (np.isfinite(time).all() and np.isfinite(close).all() and (close > 0).all()):
        raise ValueError("candles need valid dates and positive close prices")
    order = np.argsort(time)
    return Candles(time[order], close[order])
