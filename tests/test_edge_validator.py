import csv
import json
import zipfile

import numpy as np
import pytest

from edge_validator import Candles, Trade, list_strategies, load_candles, load_trades, validate
from edge_validator.cli import main


def make(values):
    return [Trade(float(v), opened=i * 10.0, closed=i * 10.0 + 5) for i, v in enumerate(values)]


def noise(mean, n=500, sd=0.02, seed=1):
    return np.random.default_rng(seed).normal(mean, sd, n)


def test_strong_edge_is_found():
    assert validate(make(noise(0.006))).verdict == "EDGE"


def test_losing_strategy_is_rejected():
    report = validate(make(noise(-0.002)))
    assert report.verdict == "NO EDGE"
    assert "the average trade loses money" in report.reasons


def test_few_trades_are_insufficient():
    assert validate(make(noise(0.006, n=40))).verdict == "INSUFFICIENT DATA"


def test_clear_loss_needs_no_more_data():
    assert validate(make(noise(-0.03, n=40))).verdict == "NO EDGE"


def test_known_metrics():
    r = validate(make([0.02, -0.01, 0.02, -0.01]), min_trades=2)
    assert r.expectancy == pytest.approx(0.005)
    assert r.profit_factor == pytest.approx(2)
    assert r.break_even_win_rate == pytest.approx(1 / 3)
    assert r.max_drawdown == pytest.approx(0.01)


def test_more_trials_make_it_harder():
    trades = make(noise(0.0025))
    one, many = validate(trades), validate(trades, trials=50)
    assert many.p_value == one.p_value
    assert many.p_adjusted > one.p_adjusted


def test_strong_edge_survives_many_trials():
    assert validate(make(noise(0.01)), trials=1000, samples=100).verdict == "EDGE"


def test_recent_collapse_is_rejected():
    values = np.concatenate([noise(0.02, 350), noise(-0.004, 150, seed=2)])
    report = validate(make(values))
    assert report.verdict == "NO EDGE"
    assert any("most recent" in reason for reason in report.reasons)


def test_profit_from_a_few_trades_warns():
    values = np.full(200, -0.001)
    values[[10, 80, 150]] = 0.5
    assert any("all profit" in w for w in validate(make(values)).warnings)


def test_false_alarm_rate_is_controlled():
    """Strategies with zero edge must rarely be called an edge."""
    hits = sum(
        validate(make(noise(0, 200, seed=s)), samples=400, seed=s).verdict == "EDGE"
        for s in range(300)
    )
    assert hits / 300 <= 0.09


def market(entry_bonus):
    rng = np.random.default_rng(3)
    steps = rng.normal(0.001, 0.005, 6000)
    entries = np.arange(0, 5900, 20)
    for i in entries:
        steps[i + 1 : i + 6] += entry_bonus
    price = np.exp(np.cumsum(steps))
    trades = [
        Trade(price[i + 5] / price[i] - 1 - 0.002, float(i), float(i + 5), "X") for i in entries
    ]
    return trades, {"X": Candles(np.arange(6000.0), price)}


def test_bull_market_is_not_skill():
    trades, candles = market(0)
    assert validate(trades).expectancy > 0
    report = validate(trades, candles=candles)
    assert report.verdict == "NO EDGE"
    assert any("random entries" in reason for reason in report.reasons)


def test_real_timing_beats_random():
    trades, candles = market(0.002)
    assert validate(trades, candles=candles).verdict == "EDGE"


def test_short_trades_profit_when_price_falls():
    price = np.exp(-0.001 * np.arange(1000.0))
    trades = [Trade(0.003, float(i), float(i + 5), "X", short=True) for i in range(0, 900, 5)]
    report = validate(trades, candles={"X": Candles(np.arange(1000.0), price)}, fee=0)
    assert report.random_expectancy == pytest.approx(1 - np.exp(-0.005), rel=1e-6)


FREQTRADE = {"strategy": {"Demo": {"trades": [
    {"pair": "BTC/USDT", "profit_ratio": -0.01, "open_date": "2024-01-02 00:00:00+00:00",
     "close_date": "2024-01-02 05:00:00+00:00", "is_short": True, "leverage": 2.0},
    {"pair": "BTC/USDT", "profit_ratio": 0.02, "open_date": "2024-01-01 00:00:00+00:00",
     "close_date": "2024-01-01 05:00:00+00:00", "is_short": False, "leverage": 1.0},
]}}}


def test_freqtrade_zip(tmp_path):
    path = tmp_path / "backtest.zip"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("backtest_config.json", json.dumps({"strategy": "Demo"}))
        archive.writestr("backtest.json", json.dumps(FREQTRADE))
    trades = load_trades(path)
    assert [t.profit for t in trades] == [0.02, -0.01]  # sorted by close date
    assert trades[1].short and trades[1].leverage == 2


def test_several_strategies_need_a_choice(tmp_path):
    path = tmp_path / "r.json"
    demo = FREQTRADE["strategy"]["Demo"]
    path.write_text(json.dumps({"strategy": {"A": demo, "B": demo}}))
    with pytest.raises(ValueError, match="choose one"):
        load_trades(path)
    assert len(load_trades(path, "B")) == 2
    assert list_strategies(path) == ["A", "B"]


def test_json_that_is_not_a_backtest(tmp_path):
    path = tmp_path / "r.json"
    path.write_text("[1, 2]")
    assert list_strategies(path) == []
    with pytest.raises(ValueError, match="not a Freqtrade"):
        load_trades(path)


@pytest.mark.parametrize("name", ["broken.json", "broken.zip"])
def test_damaged_files_give_a_clear_error(tmp_path, name):
    path = tmp_path / name
    path.write_bytes(b"{oops")
    with pytest.raises(ValueError, match="damaged"):
        load_trades(path)


def test_flat_trades_do_not_distort_the_win_rate():
    report = validate(make([0.02, 0, 0, -0.01]), min_trades=2)
    assert report.win_rate == 0.5
    assert report.break_even_win_rate == pytest.approx(1 / 3)


def test_bad_profit_is_refused(tmp_path):
    path = tmp_path / "t.csv"
    path.write_text("profit_ratio\n0.01\nnan\n")
    with pytest.raises(ValueError, match="finite"):
        load_trades(path)


def test_cli_json_and_errors(tmp_path, capsys):
    path = tmp_path / "t.csv"
    with path.open("w", newline="") as handle:
        csv.writer(handle).writerows([["profit_ratio"]] + [[v] for v in noise(0.006)])
    assert main([str(path), "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["verdict"] == "EDGE"
    assert main([str(tmp_path / "missing.csv")]) == 2


def test_candles_in_milliseconds(tmp_path):
    path = tmp_path / "c.csv"
    path.write_text("date,close\n1704067200000,1\n1704070800000,2\n")
    assert load_candles(path).time[0] == 1704067200
