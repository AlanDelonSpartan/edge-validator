"""Create synthetic example files. No real market or account data is used."""
import csv
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
START = datetime(2024, 1, 1, tzinfo=timezone.utc)
FEE = 0.001
HOURS, HOLD = 24 * 600, 12


def write(name, header, rows):
    with (HERE / name).open("w", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(header)
        writer.writerows(rows)


def trades(price, entries):
    for i in entries:
        profit = price[i + HOLD] / price[i] - 1 - 2 * FEE
        yield [
            "DEMO/USDT",
            (START + timedelta(hours=int(i))).isoformat(),
            (START + timedelta(hours=int(i) + HOLD)).isoformat(),
            f"{profit:.6f}",
        ]


rng = np.random.default_rng(42)
entries = np.sort(rng.choice(np.arange(0, HOURS - HOLD, HOLD), 400, replace=False))
steps = rng.normal(0.0004, 0.006, HOURS)  # a market that simply drifts up
steps[0] = 0
bull = 100 * np.exp(np.cumsum(steps))
skilled = steps.copy()
for i in entries:
    skilled[i + 1 : i + 1 + HOLD] += 0.0006  # price really does rise after these entries
skill = 100 * np.exp(np.cumsum(skilled))

columns = ["pair", "open_date", "close_date", "profit_ratio"]
for name, price in (("bull_market", bull), ("real_edge", skill)):
    write(f"{name}_trades.csv", columns, trades(price, entries))
    write(f"{name}_candles.csv", ["date", "close"],
          [[(START + timedelta(hours=i)).isoformat(), f"{p:.4f}"] for i, p in enumerate(price)])
