"""Daily price retrieval and CSV cache helpers."""

from pathlib import Path

import pandas as pd
import yfinance as yf


def cache_path(code: str, cache_dir: str | Path) -> Path:
    return Path(cache_dir) / f"{code}.csv"


def has_ohlc(frame: pd.DataFrame | None) -> bool:
    return frame is not None and {"open", "high", "low", "close"}.issubset(frame.columns)


def load_cached(code: str, cache_dir: str | Path) -> pd.DataFrame | None:
    path = cache_path(str(code), cache_dir)
    if not path.is_file():
        return None
    try:
        frame = pd.read_csv(path, dtype={"date": str})
        if "close" not in frame.columns:
            return None
        return frame
    except (OSError, pd.errors.ParserError, UnicodeDecodeError):
        return None


def fetch_prices(
    codes: list[str],
    period: str = "1y",
    cache_dir: str | Path = "data/prices",
    force: bool = False,
    need_ohlc: bool = False,
) -> tuple[dict[str, pd.DataFrame], dict[str, str]]:
    prices: dict[str, pd.DataFrame] = {}
    skipped: dict[str, str] = {}
    cache = Path(cache_dir)
    for raw_code in codes:
        code = str(raw_code)
        if not force:
            cached = load_cached(code, cache)
            if cached is not None and (not need_ohlc or has_ohlc(cached)):
                prices[code] = cached
                continue
        try:
            downloaded = yf.Ticker(f"{code}.T").history(period=period, auto_adjust=True)
            required = ["Open", "High", "Low", "Close"] if need_ohlc else ["Close"]
            if downloaded.empty or not set(required).issubset(downloaded.columns):
                skipped[code] = "yfinance が価格データを返しませんでした"
                continue
            frame = downloaded[required].rename(columns={name: name.lower() for name in required})
            frame.index.name = "date"
            frame = frame.reset_index()
            frame["date"] = pd.to_datetime(frame["date"]).dt.strftime("%Y-%m-%d")
            cache.mkdir(parents=True, exist_ok=True)
            frame.to_csv(cache_path(code, cache), index=False)
            prices[code] = frame
        except Exception as exc:
            skipped[code] = f"{type(exc).__name__}: {exc}"
    return prices, skipped
