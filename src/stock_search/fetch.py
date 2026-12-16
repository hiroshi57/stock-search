"""Download and normalize the JPX listed-stocks master."""

from pathlib import Path
import tempfile

import pandas as pd
import requests

JPX_URL = "https://www.jpx.co.jp/markets/statistics-equities/misc/tvdivq0000001vg2-att/data_j.xlsx"

CANONICAL_COLUMNS = [
    "コード", "銘柄名", "市場・商品区分", "33業種コード", "33業種区分",
    "17業種コード", "17業種区分", "規模コード", "規模区分",
]


def read_xls(path: str | Path) -> pd.DataFrame:
    """Read JPX Excel data, retaining all cells as strings."""
    suffix = Path(path).suffix.lower()
    engine = "xlrd" if suffix == ".xls" else "openpyxl"
    return pd.read_excel(path, dtype=str, engine=engine).fillna("")


def clean(raw: pd.DataFrame) -> pd.DataFrame:
    """Return the canonical columns, with identifiers and labels trimmed."""
    missing = [column for column in CANONICAL_COLUMNS if column not in raw.columns]
    if missing:
        raise ValueError(f"JPXデータに必須列がありません: {', '.join(missing)}")

    result = raw.copy()
    for column in result.columns:
        result[column] = result[column].map(
            lambda value: value.strip() if isinstance(value, str) else value
        )
    result["コード"] = result["コード"].astype(str).str.strip()
    columns = CANONICAL_COLUMNS.copy()
    if "日付" in result.columns:
        columns.append("日付")
    return result.loc[:, columns].reset_index(drop=True)


def refresh(out_path: str | Path, url: str = JPX_URL) -> pd.DataFrame:
    """Download, normalize, and save the latest JPX master as UTF-8 CSV."""
    out_path = Path(out_path)
    try:
        response = requests.get(url, timeout=60, headers={"User-Agent": "Mozilla/5.0"})
        response.raise_for_status()
        out_path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(suffix=Path(url).suffix or ".xlsx", delete=False) as temp:
            temp.write(response.content)
            temp_path = Path(temp.name)
        try:
            dataframe = clean(read_xls(temp_path))
        finally:
            temp_path.unlink(missing_ok=True)
        dataframe.to_csv(out_path, index=False, encoding="utf-8-sig")
        return dataframe
    except Exception as exc:
        raise RuntimeError(
            f"JPX銘柄マスタの更新に失敗しました: {exc}. "
            "影響: データCSVは更新されていません。対応: URL/通信状況を確認して refresh を再実行してください。"
        ) from exc
