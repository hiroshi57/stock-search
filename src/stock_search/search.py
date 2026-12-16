"""Offline search and option lists for normalized JPX stock data."""

from pathlib import Path

import pandas as pd


def load_stocks(path: str | Path) -> pd.DataFrame:
    """Load the local stock CSV, preserving codes as strings."""
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(
            f"銘柄データがありません: {path}。先に `python cli.py refresh` を実行してください。"
        )
    return pd.read_csv(path, dtype={"コード": str}, keep_default_na=False)


def search(
    df: pd.DataFrame,
    *,
    code: str | None = None,
    name: str | None = None,
    market: str | None = None,
    sector33: str | None = None,
    sector17: str | None = None,
    scale: str | None = None,
    limit: int | None = None,
) -> pd.DataFrame:
    """Filter by prefix/substring criteria, combining active criteria with AND."""
    criteria = [
        ("コード", code, "prefix"),
        ("銘柄名", name, "contains"),
        ("市場・商品区分", market, "contains"),
        ("33業種区分", sector33, "contains"),
        ("17業種区分", sector17, "contains"),
        ("規模区分", scale, "contains"),
    ]
    mask = pd.Series(True, index=df.index)
    for column, value, match_type in criteria:
        if value is None or value == "":
            continue
        values = df[column].astype("string")
        if match_type == "prefix":
            matches = values.str.startswith(str(value), na=False)
        else:
            matches = values.str.contains(str(value), na=False, regex=False)
        mask &= matches
    result = df.loc[mask]
    if limit is not None:
        if limit < 0:
            raise ValueError("limit は0以上で指定してください")
        result = result.head(limit)
    return result.copy()


def _options(df: pd.DataFrame, column: str) -> list[str]:
    values = df[column].dropna().astype(str).str.strip()
    return sorted(value for value in values.unique().tolist() if value)


def list_markets(df: pd.DataFrame) -> list[str]:
    return _options(df, "市場・商品区分")


def list_sectors33(df: pd.DataFrame) -> list[str]:
    return _options(df, "33業種区分")


def list_scales(df: pd.DataFrame) -> list[str]:
    return _options(df, "規模区分")
