"""Local Streamlit browser for the JPX listed-stocks master."""

from pathlib import Path
import sys

import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).parent / "src"))

from stock_search.fetch import CANONICAL_COLUMNS, refresh
from stock_search.search import (
    list_markets,
    list_scales,
    list_sectors33,
    load_stocks,
    search,
)

DATA_PATH = Path(__file__).parent / "data" / "listed_stocks.csv"

st.set_page_config(page_title="日本株 銘柄マスタ検索", layout="wide")
st.title("日本株 銘柄マスタ検索")

if st.button("データ更新"):
    try:
        updated = refresh(DATA_PATH)
        st.success(f"{len(updated):,} 銘柄を更新しました")
        st.rerun()
    except Exception as exc:
        st.error(f"データ更新に失敗しました: {exc}")

try:
    stocks = load_stocks(DATA_PATH)
except FileNotFoundError:
    stocks = pd.DataFrame(columns=CANONICAL_COLUMNS)
    st.info("銘柄CSVがありません。上の「データ更新」を押すか、`python cli.py refresh` を実行してください。")

code_or_name = st.text_input("コードまたは銘柄名", placeholder="例: 130A / キオクシア")
market_options = list_markets(stocks)
sector_options = list_sectors33(stocks)
scale_options = list_scales(stocks)
market_values = st.multiselect("市場・商品区分", market_options)
sector_values = st.multiselect("33業種区分", sector_options)
scale_values = st.multiselect("規模区分", scale_options)

filtered = stocks.copy()
if code_or_name:
    by_code = search(filtered, code=code_or_name)
    by_name = search(filtered, name=code_or_name)
    filtered = pd.concat([by_code, by_name]).drop_duplicates().reset_index(drop=True)
if market_values:
    filtered = filtered[filtered["市場・商品区分"].isin(market_values)]
if sector_values:
    filtered = filtered[filtered["33業種区分"].isin(sector_values)]
if scale_values:
    filtered = filtered[filtered["規模区分"].isin(scale_values)]

st.write(f"検索結果: {len(filtered):,} 件")
st.dataframe(filtered, use_container_width=True, hide_index=True)
st.download_button(
    "CSVをダウンロード",
    data=filtered.to_csv(index=False).encode("utf-8-sig"),
    file_name="listed_stocks.csv",
    mime="text/csv",
    disabled=filtered.empty,
)
