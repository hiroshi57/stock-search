"""Local Streamlit browser and grid-suitability screener for JPX stocks."""

from pathlib import Path
import sys

import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).parent / "src"))

from stock_search.fetch import CANONICAL_COLUMNS, refresh
from stock_search.search import list_markets, list_scales, list_sectors33, load_stocks, search
from stock_search.screen import screen_run
from stock_search.backtest import backtest_run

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

search_tab, grid_tab, backtest_tab = st.tabs(["銘柄マスタ検索", "グリッド向き分析", "バックテスト"])
with search_tab:
    code_or_name = st.text_input("コードまたは銘柄名", placeholder="例: 130A / キオクシア")
    market_values = st.multiselect("市場・商品区分", list_markets(stocks))
    sector_values = st.multiselect("33業種区分", list_sectors33(stocks))
    scale_values = st.multiselect("規模区分", list_scales(stocks))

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

with grid_tab:
    st.caption("grid_score は候補スコアであり、勝敗の断定ではありません。")
    st.caption("日次価格を取得するため時間がかかる場合があります。対象上限は最大100銘柄です。")
    period = st.selectbox("価格期間", ["1y", "6mo", "3mo", "2y", "5y"], index=0)
    screen_limit = st.number_input("対象銘柄数", min_value=1, max_value=100, value=min(100, max(1, len(filtered))))
    sort_key = st.selectbox("並び順", ["grid_score", "swing5", "daily_vol_annual", "period_return"])
    refresh_prices = st.checkbox("価格キャッシュを更新")
    if st.button("グリッド向き分析を実行", disabled=filtered.empty):
        with st.spinner("価格データを取得して指標を計算しています..."):
            result = screen_run(
                filtered,
                period=period,
                sort=sort_key,
                limit=int(screen_limit),
                cache_dir=str(Path(__file__).parent / "data" / "prices"),
                force=refresh_prices,
            )
        st.dataframe(result, use_container_width=True, hide_index=True)
        st.download_button(
            "分析結果をCSVダウンロード",
            data=result.to_csv(index=False).encode("utf-8-sig"),
            file_name="grid_screener.csv",
            mime="text/csv",
            disabled=result.empty,
        )
        skipped = result.attrs.get("skipped", {})
        if skipped:
            st.warning(f"取得できずスキップした銘柄: {len(skipped)} 件")
            for code, reason in skipped.items():
                st.caption(f"{code}: {reason}")

with backtest_tab:
    st.caption("ガチホ比較を併記しています。過去の結果は将来の利益を保証するものではありません。")
    bt_mode = st.radio("約定方式", ["終値", "日中（楽観・安値→高値）"], horizontal=True)
    bt_intraday = bt_mode.startswith("日中")
    if bt_intraday:
        st.caption("日中約定は楽観（安値→高値）のベストシナリオです。OHLCデータを使います。")
    else:
        st.caption("日次終値で判定する簡易バックテストです。税・配当は含みません。")
    backtest_codes = st.text_input("対象コード（カンマ区切り。空欄なら現在の検索結果）", placeholder="6857,5803")
    bt_period = st.selectbox("バックテスト期間", ["1y", "6mo", "3mo", "2y", "5y"], index=0)
    bt_limit = st.number_input("バックテスト対象上限", min_value=1, max_value=500, value=50)
    bt_capital = st.number_input("運用資金", min_value=1_000, value=1_000_000, step=100_000)
    bt_slots = st.number_input("枠数", min_value=1, max_value=100, value=5)
    bt_step = st.number_input("買い増し下落率", min_value=0.001, max_value=0.99, value=0.05, step=0.01)
    bt_take = st.number_input("利確上昇率", min_value=0.001, max_value=5.0, value=0.05, step=0.01)
    bt_cost = st.number_input("片道コスト率", min_value=0.0, max_value=0.1, value=0.0005, format="%.4f")
    bt_stop = st.number_input("損切り率（0で無効）", min_value=0.0, max_value=0.99, value=0.0, step=0.01)
    bt_refresh = st.checkbox("バックテスト価格キャッシュを更新")
    if st.button("バックテストを実行", disabled=filtered.empty and not backtest_codes.strip()):
        explicit_codes = [code.strip() for code in backtest_codes.split(",") if code.strip()] or None
        with st.spinner("価格データを取得してバックテストしています..."):
            result = backtest_run(
                filtered, codes=explicit_codes, period=bt_period, limit=int(bt_limit),
                cache_dir=str(Path(__file__).parent / "data" / "prices"), force=bt_refresh,
                intraday=bt_intraday,
                capital=float(bt_capital), slots=int(bt_slots), step_down=float(bt_step),
                take_up=float(bt_take), cost=float(bt_cost),
                stop_loss=float(bt_stop) if bt_stop else None,
            )
        st.dataframe(result, use_container_width=True, hide_index=True)
        st.download_button(
            "バックテスト結果をCSVダウンロード",
            data=result.to_csv(index=False).encode("utf-8-sig"),
            file_name="grid_backtest_intraday.csv" if bt_intraday else "grid_backtest.csv",
            mime="text/csv", disabled=result.empty,
        )
        for code, reason in result.attrs.get("skipped", {}).items():
            st.caption(f"取得スキップ {code}: {reason}")
