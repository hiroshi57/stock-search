"""Pure metrics and ranking helpers for grid-suitability screening."""

import math

import pandas as pd

from stock_search.prices import fetch_prices
from stock_search.search import search


def grid_score(swing5: int, period_return: float, t: float = 1.0) -> float:
    """Score frequent swings while penalizing strong net direction."""
    if t <= 0:
        raise ValueError("t は0より大きい値を指定してください")
    return float(swing5 * max(0.0, 1.0 - abs(period_return) / t))


def metrics_for_series(close: pd.Series) -> dict:
    values = pd.to_numeric(close, errors="coerce").dropna().astype(float)
    values = values[values > 0]
    returns = values.pct_change().dropna()
    n_days = len(values)
    if n_days < 2:
        period_return = 0.0
        daily_vol_annual = 0.0
    else:
        period_return = float(values.iloc[-1] / values.iloc[0] - 1.0)
        daily_vol_annual = float(returns.std(ddof=1) * math.sqrt(252))
        if not math.isfinite(daily_vol_annual):
            daily_vol_annual = 0.0
    return {
        "n_days": n_days,
        "daily_vol_annual": daily_vol_annual,
        "swing5": int((returns.abs() >= 0.05).sum()),
        "up5": int((returns >= 0.05).sum()),
        "down5": int((returns <= -0.05).sum()),
        "period_return": period_return,
        "max_dd": float((values / values.cummax() - 1.0).min()) if n_days else 0.0,
    }


def classify(
    swing5: int,
    period_return: float,
    swing5_median: float,
    threshold: float = 0.20,
) -> str:
    if swing5 >= swing5_median and abs(period_return) <= threshold:
        return "ATM向き"
    if swing5 >= swing5_median and period_return > threshold:
        return "罠候補(上昇)"
    return "低頻度/その他"


def compute_metrics(prices_by_code: dict[str, pd.DataFrame]) -> pd.DataFrame:
    columns = [
        "code", "n_days", "daily_vol_annual", "swing5", "up5", "down5",
        "period_return", "max_dd", "grid_score", "category",
    ]
    rows = []
    for code, prices in prices_by_code.items():
        if "close" not in prices.columns:
            raise ValueError(f"{code}: close 列がありません")
        metrics = metrics_for_series(prices["close"])
        rows.append({"code": str(code), **metrics})
    if not rows:
        return pd.DataFrame(columns=columns)
    result = pd.DataFrame(rows)
    median = result["swing5"].median()
    result["grid_score"] = result.apply(
        lambda row: grid_score(row["swing5"], row["period_return"]), axis=1
    )
    result["category"] = result.apply(
        lambda row: classify(row["swing5"], row["period_return"], median), axis=1
    )
    return result[columns]


def screen_run(
    df_master: pd.DataFrame,
    *,
    codes: list[str] | None = None,
    period: str = "1y",
    sort: str = "grid_score",
    limit: int = 100,
    cache_dir: str = "data/prices",
    force: bool = False,
) -> pd.DataFrame:
    if codes is None:
        selected = search(df_master, limit=limit)
        codes = selected["コード"].astype(str).tolist()
    else:
        codes = [str(code) for code in codes[:limit]]
    prices, skipped = fetch_prices(codes, period=period, cache_dir=cache_dir, force=force)
    result = compute_metrics(prices)
    sort_column = {"vol": "daily_vol_annual"}.get(sort, sort)
    if sort_column not in result.columns:
        raise ValueError(f"未対応のソート列です: {sort}")
    result = result.sort_values(sort_column, ascending=False, kind="stable").reset_index(drop=True)
    result.attrs["skipped"] = skipped
    return result
