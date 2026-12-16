import pandas as pd

from stock_search.screen import classify, compute_metrics, grid_score, metrics_for_series


def test_swing5_and_period_return_known_series():
    metrics = metrics_for_series(pd.Series([100, 105, 100, 95, 100]))
    assert metrics["swing5"] >= 1
    assert abs(metrics["period_return"]) < 1e-9


def test_grid_score_penalizes_trend():
    assert grid_score(10, 0.0) == 10
    assert grid_score(10, 1.0) == 0
    assert grid_score(10, 0.5) == 5


def test_classify_flat_vs_uptrend_vs_downtrend():
    assert classify(10, 0.10, 5) == "ATM向き"
    assert classify(10, 0.50, 5) == "罠候補(上昇)"
    assert classify(10, -0.50, 5) != "罠候補(上昇)"


def test_compute_metrics_empty_and_singleton():
    assert compute_metrics({}).empty
    result = compute_metrics({"6857": pd.DataFrame({"close": [100.0]})})
    assert list(result["code"]) == ["6857"]


def test_compute_metrics_preserves_code_and_raw_metrics():
    result = compute_metrics({"285A": pd.DataFrame({"close": [100, 106, 100]})})
    assert result.loc[0, "code"] == "285A"
    assert {"swing5", "up5", "down5", "daily_vol_annual", "max_dd", "grid_score", "category"} <= set(result.columns)
