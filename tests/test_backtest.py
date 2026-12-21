import pandas as pd

from stock_search.backtest import simulate_buyhold, simulate_grid


def test_single_roundtrip_counts_one_win():
    result = simulate_grid(pd.Series([100.0, 105.0]))
    assert result["wins"] == 1 and result["losses"] == 0
    assert result["realized_pnl"] > 0


def test_uptrend_grid_underperforms_buyhold():
    close = pd.Series([100, 106, 112, 119, 126, 134], dtype=float)
    assert simulate_grid(close)["final_balance"] < simulate_buyhold(close)["final_balance"]


def test_downtrend_fills_slots_and_shows_unrealized_loss():
    close = pd.Series([100, 94, 88, 82, 76, 70], dtype=float)
    grid = simulate_grid(close)
    assert grid["unrealized"] < 0
    assert grid["open_slots"] == 5
    # Staggered purchases retain cash during the decline, so this path can
    # finish above buy-and-hold while still carrying an unrealized loss.
    assert grid["final_balance"] > simulate_buyhold(close)["final_balance"]


def test_stop_loss_registers_loss():
    result = simulate_grid(pd.Series([100, 79], dtype=float), stop_loss=0.20)
    assert result["losses"] >= 1


def test_empty_and_singleton_safe():
    assert simulate_grid(pd.Series([], dtype=float))["final_balance"] is not None
    assert simulate_grid(pd.Series([100.0]))["wins"] == 0


def test_buyhold_accounts_for_entry_fee():
    result = simulate_buyhold(pd.Series([100.0]))
    assert result["final_balance"] == 999_500
    assert result["max_dd"] == 0
