# Codex 引き継ぎ: 5%往復グリッド実バックテスト（C）

> Claude で設計・プラン確定済み。Codex は本プロンプトと参照ファイルだけで実装・検証する。

# 目的
既存ツール（A=銘柄検索・B=グリッド向きスクリーナー）に、**実バックテスト（C）**を追加する。日次終値に対し「5%下落で買い増し・5%上昇で利確」のグリッド戦略とガチホ（初日全額買って放置）を回し、最終残高・決済勝敗・含み損・最大DDを算出・比較する `backtest` 機能を CLI と Streamlit に足す。実装プランの全3タスク（コアシミュ / 集計＋CLI / Streamlit）を TDD で完了させる。

# 制約
- 使う技術: Python / pandas / pytest（依存追加なし）。価格取得は B の `src/stock_search/prices.py` を再利用。
- 避ける手法: **日中（高値/安値）約定・ザラ場再現は作らない**（C-2・将来）。税・配当・信用・分割の精密処理もしない（調整後終値で吸収）。
- 守る規約（プランの Global Constraints＝spec §3 を厳密適用）:
  - `unit=capital/slots`（既定 1_000_000/5）、`step_down=take_up=0.05`、`cost=0.0005`（買い・売り各々）、`stop_loss=None`（任意）。
  - 会計式（買い/売り/realized_pnl/unrealized/final_balance/max_dd/ガチホ）は spec §3 の定義どおり。
  - 進行順序: t=0で1枠買い → t≥1は **売り→(保有ゼロなら終値で再スタート1枠)→(保有残れば買い増し最大1枠/日)**。
  - 出力/UIに「ガチホ比較を併記・勝てる保証ではない」注記。銘柄コードは文字列。
  - テストはネット非依存（合成終値フィクスチャ／キャッシュ）。**既存20テストを壊さない**（毎タスクで全テスト緑）。各タスクごとに `feat:` 等でコミット。`.venv`/`data`/`.claude` はコミットしない（.gitignore済み）。

# 受け入れ基準
- `pytest` 全緑: 新規 `tests/test_backtest.py`・`tests/test_cli_backtest.py` ＋ 既存20件維持。
- Task1のテスト（単発往復=1勝／右肩上がり→`grid_final<bh_final`／満席塩漬け→`unrealized<0`／`stop_loss`で`losses`加算／空・1点で落ちない）が通る。
- `python cli.py backtest --codes 6857 --cache-dir tests/fixtures/prices_cache --csv` が `grid_final` と `AVERAGE` 行を含む出力を返す（ネット非依存）。
- `python cli.py backtest --market プライム --limit 20` が実データで比較表＋平均を出す（接続時。失敗銘柄はスキップ注記）。
- `streamlit run streamlit_app.py` に「バックテスト」タブが増え例外なく描画。`README.md` に `backtest` の使い方と注記。

# 参照ファイル
- `docs/2026-12-17-grid-backtest-plan.md`: 実装の正本（タスク・関数署名・テスト・commit単位・Global Constraints・Review Focus）。**これに従う。**
- `docs/2026-12-17-grid-backtest-design.md`: 背景・シミュレーション仕様の厳密定義（§3）・非ゴール。
- 既存コード: `src/stock_search/prices.py`（再利用）・`search.py`・`cli.py`・`streamlit_app.py`・`README.md`（拡張対象・作法踏襲）。

# 完了報告の形式
1. 変更/作成したファイル一覧（パス）
2. `pytest` 実行結果（全緑・件数）
3. 動作確認（`cli.py backtest` のキャッシュ例の出力、可能なら実データ例、`streamlit run` の起動可否）
4. 実装者判断で確定させた点（同日売買の端数処理・`--detail` 表示・既定値 等）
5. 未達・保留があれば項目と理由を1行ずつ
