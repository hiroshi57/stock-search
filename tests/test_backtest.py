import pandas as pd

from stock_search.backtest import simulate_buyhold, simulate_grid, simulate_grid_intraday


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
import pandas as pd

def _ohlc(rows):
    return pd.DataFrame(rows, columns=["open", "high", "low", "close"]).astype(float)


def test_intraday_same_day_roundtrip_wins_more_than_close():
    ohlc = _ohlc([(100, 100, 100, 100), (99, 106, 94, 100)])
    assert simulate_grid_intraday(ohlc)["wins"] > simulate_grid(ohlc["close"])["wins"]


def test_intraday_bigdrop_fills_multiple_slots_same_day():
    ohlc = _ohlc([(100, 100, 100, 100), (90, 90, 82, 85)])
    assert simulate_grid_intraday(ohlc)["open_slots"] >= 2


def test_intraday_uptrend_underperforms_buyhold():
    ohlc = _ohlc([(100, 101, 99, 100), (106, 107, 105, 106), (112, 113, 111, 112), (119, 120, 118, 119)])
    assert simulate_grid_intraday(ohlc)["final_balance"] < simulate_buyhold(ohlc["close"])["final_balance"]


def test_intraday_stop_loss_registers_loss():
    ohlc = _ohlc([(100, 100, 100, 100), (85, 86, 79, 80)])
    assert simulate_grid_intraday(ohlc, stop_loss=0.20)["losses"] >= 1


def test_intraday_empty_safe():
    assert simulate_grid_intraday(_ohlc([]))["final_balance"] is not None


def test_intraday_drawdown_includes_first_close_equity():
    result = simulate_grid_intraday(_ohlc([(100, 100, 100, 100)]))
    assert result["max_dd"] < 0
