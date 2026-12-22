# Codex 引き継ぎ: グリッド実バックテスト 日中約定版（C-2）

> Claude で設計・プラン確定済み。Codex は本プロンプトと参照ファイルだけで実装・検証する。

# 目的
既存の実バックテスト（C・終値ベース）に、**日中（高値/安値）約定版（C-2・楽観 安値→高値）**を追加する。価格取得をOHLCに拡張し、`simulate_grid_intraday` と `cli.py backtest --intraday`、Streamlit切替を実装。終値版Cと**併存**。プラン全3タスクを TDD で完了させる。

# 制約
- 使う技術: Python / pandas / pytest（依存追加なし）。
- 避ける手法: **C-2b（保守・高値→安値）・真のティック/分足は作らない**。税・配当等の精密処理もしない。
- 守る規約（プランの Global Constraints＝intraday-design §3・会計は grid-backtest-design §3 と共通）:
  - 会計（shares/手数料/realized_pnl/unrealized/final_balance）はCと同一。**約定価格のみ水準ちょうど**。
  - 日中・楽観: 各日 **①下落フェーズ（買い増し複数段＋損切り）→②上昇フェーズ（利確・同日往復可）→③保有ゼロなら close[t] で再スタート**。初日 t=0 は close[0]。
  - 最大DDは**終値ベース** equity。`close` 列は常に保持（B/C互換）。OHLC欠落キャッシュで `--intraday` は再取得要求 or skip。
  - 出力/UI/READMEに「日中=楽観(安値→高値)のベストシナリオ」注記。銘柄コードは文字列。
  - テストはネット非依存（合成OHLC／OHLCキャッシュフィクスチャ）。**既存27テストを壊さない**（毎タスクで全テスト緑）。各タスク `feat:` 等でコミット。`.venv`/`data`/`.claude`/`.pytest-tmp` はコミットしない（.gitignore済み）。

# 受け入れ基準
- `pytest` 全緑: 新規（`test_prices.py`追記・`test_backtest.py`追記・`test_cli_backtest.py`の--intraday経路）＋ 既存27件維持。
- Task2のテスト（同日往復でwins増／大陰線で複数枠同日約定／上昇で`grid_final<bh_final`維持／`stop_loss`でloss／空で安全）が通る。
- `python cli.py backtest --intraday --codes 6857 --cache-dir tests/fixtures/prices_cache_ohlc --csv` が `grid_final` と `AVERAGE` を含む出力（ネット非依存）。
- `streamlit run streamlit_app.py` に終値/日中の切替が増え例外なく描画。`README.md` に `--intraday` の使い方・前提（OHLC・楽観）記載。

# 参照ファイル
- `docs/2026-12-22-grid-backtest-intraday-plan.md`: 実装の正本（タスク・署名・テスト・commit単位・Global Constraints・Review Focus）。**これに従う。**
- `docs/2026-12-22-grid-backtest-intraday-design.md`: 日中仕様の厳密定義（§3）・非ゴール。
- `docs/2026-12-17-grid-backtest-design.md` §3: 会計式（共通）。
- 既存コード: `src/stock_search/prices.py`・`backtest.py`・`cli.py`・`streamlit_app.py`・`README.md`（拡張対象・作法踏襲）。

# 完了報告の形式
1. 変更/作成したファイル一覧（パス）
2. `pytest` 実行結果（全緑・件数）
3. 動作確認（`backtest --intraday` のキャッシュ例の出力、可能なら実データ例、`streamlit run` 起動可否）
4. 実装者判断で確定させた点（同日・同水準の端数順 / OHLC欠落の扱い / UI切替 等）
5. 未達・保留があれば項目と理由を1行ずつ
