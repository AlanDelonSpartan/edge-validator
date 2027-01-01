"""The statistical checks and the verdict."""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field

import numpy as np

from .loaders import Candles, Trade

EDGE, NO_EDGE, INSUFFICIENT = "EDGE", "NO EDGE", "INSUFFICIENT DATA"


@dataclass
class Report:
    verdict: str
    trades: int
    win_rate: float  # trades that closed exactly flat are left out
    break_even_win_rate: float | None
    expectancy: float
    ci_low: float
    ci_high: float
    profit_factor: float | None
    max_drawdown: float
    p_value: float
    p_adjusted: float
    trials: int
    holdout_expectancy: float
    expectancy_without_top: float
    trades_needed: int | None
    random_p_value: float | None = None
    random_expectancy: float | None = None
    reasons: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


def block_bootstrap_means(x: np.ndarray, samples: int, rng: np.random.Generator) -> np.ndarray:
    """Circular block bootstrap: keeps short streaks of related trades together."""
    n = len(x)
    block = max(1, round(n ** (1 / 3)))
    blocks = math.ceil(n / block)
    offsets = np.arange(block)
    means = np.empty(samples)
    for i in range(samples):
        starts = rng.integers(0, n, blocks)
        means[i] = x[((starts[:, None] + offsets) % n).ravel()[:n]].mean()
    return means


def random_entry_means(
    trades: list[Trade],
    candles: dict[str, Candles],
    fee: float,
    samples: int,
    rng: np.random.Generator,
) -> tuple[np.ndarray, float] | None:
    """Same pairs, directions and holding times, but random entry moments.

    Returns the random means and the real mean of the trades that could be compared.
    """
    usable = [
        t for t in trades
        if t.pair in candles and t.opened is not None and t.closed is not None
    ]
    if not usable:
        return None
    start, end = min(t.opened for t in usable), max(t.closed for t in usable)
    total, used, real = np.zeros(samples), 0, 0.0
    for t in usable:
        c = candles[t.pair]
        hold = t.closed - t.opened
        lo = np.searchsorted(c.time, start, "left")
        hi = np.searchsorted(c.time, min(end, c.time[-1]) - hold, "right")
        if hi <= lo:
            continue
        entry = rng.integers(lo, hi, samples)
        exit_ = np.searchsorted(c.time, c.time[entry] + hold, "right") - 1
        move = c.close[exit_] / c.close[entry] - 1
        total += t.leverage * ((-move if t.short else move) - 2 * fee)
        real += t.profit
        used += 1
    return (total / used, real / used) if used else None


def _max_drawdown(x: np.ndarray) -> float:
    """Drawdown in summed per-trade returns (fixed stake, no compounding)."""
    curve = np.concatenate([[0.0], np.cumsum(x)])
    return float((np.maximum.accumulate(curve) - curve).max())


def validate(
    trades: list[Trade],
    *,
    trials: int = 1,
    candles: dict[str, Candles] | None = None,
    fee: float = 0.001,
    min_trades: int = 100,
    alpha: float = 0.05,
    holdout: float = 0.3,
    samples: int = 5000,
    seed: int = 7,
) -> Report:
    """Check whether the trades show an edge.

    trials: how many strategies / parameter sets you tried before choosing this one.
    fee: cost per side, used only for the random-entry comparison.
    """
    if len(trades) < 2:
        raise ValueError("need at least two trades")
    if trials < 1:
        raise ValueError("trials must be 1 or more")
    if not 0 < holdout < 1:
        raise ValueError("holdout must be between 0 and 1")

    # The smallest possible p-value is 1/samples, so many trials need more samples.
    samples = max(samples, math.ceil(4 * trials / alpha))
    rng = np.random.default_rng(seed)
    x = np.array([t.profit for t in trades])
    n, mean, sd = len(x), float(x.mean()), float(x.std(ddof=1))
    wins, losses = x[x > 0], x[x < 0]

    boot = block_bootstrap_means(x, samples, rng)
    ci_low, ci_high = (float(v) for v in np.quantile(boot, [0.025, 0.975]))
    # Shift the bootstrap so its true mean is zero, then ask how often luck does this well.
    p = float((np.sum(boot - mean >= mean) + 1) / (samples + 1))
    p_adjusted = float(-math.expm1(trials * math.log1p(-p))) if p < 1 else 1.0

    tail = x[-max(1, round(n * holdout)):]
    top = max(1, math.ceil(n * 0.02))
    without_top = float(np.sort(x)[:-top].mean())
    break_even = None
    if len(wins) and len(losses):
        loss = -losses.mean()
        break_even = float(loss / (wins.mean() + loss))

    report = Report(
        verdict=NO_EDGE,
        trades=n,
        win_rate=len(wins) / max(1, len(wins) + len(losses)),
        break_even_win_rate=break_even,
        expectancy=mean,
        ci_low=ci_low,
        ci_high=ci_high,
        profit_factor=float(wins.sum() / -losses.sum()) if len(losses) else None,
        max_drawdown=_max_drawdown(x),
        p_value=p,
        p_adjusted=p_adjusted,
        trials=trials,
        holdout_expectancy=float(tail.mean()),
        expectancy_without_top=without_top,
        # one-sided 5% test with 80% power
        trades_needed=math.ceil((2.487 * sd / mean) ** 2) if mean > 0 else None,
    )

    fails = report.reasons
    if mean <= 0:
        fails.append("the average trade loses money")
    elif p_adjusted >= alpha:
        fails.append(f"luck explains this result too easily (adjusted p = {p_adjusted:.3f})")
    if mean > 0 and report.holdout_expectancy <= 0:
        fails.append(f"the most recent {holdout:.0%} of trades lose money")

    if candles:
        result = random_entry_means(trades, candles, fee, samples, rng)
        if result is None:
            report.warnings.append("no trades matched the candles; random-entry check skipped")
        else:
            means, real = result
            report.random_expectancy = float(means.mean())
            report.random_p_value = float((np.sum(means >= real) + 1) / (samples + 1))
            if report.random_p_value >= alpha:
                fails.append(
                    f"random entries do about as well (p = {report.random_p_value:.3f})"
                )
    else:
        report.warnings.append(
            "no candles given: a rising market alone could explain a profit"
        )

    if mean > 0 and without_top <= 0:
        report.warnings.append(f"all profit comes from the best {top} trade(s)")
    if any(t.closed is None for t in trades):
        report.warnings.append("close dates missing: trades are assumed to be in time order")
    if trials == 1:
        report.warnings.append("trials = 1: if you tried more variants, pass the real number")

    if n < min_trades and ci_high > 0:
        report.verdict = INSUFFICIENT
        fails.insert(0, f"only {n} trades, at least {min_trades} required")
    elif not fails:
        report.verdict = EDGE
    return report
