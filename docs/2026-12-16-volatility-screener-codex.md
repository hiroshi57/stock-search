# Codex 引き継ぎ: グリッド向きボラティリティ・スクリーナー（B）

> Claude で設計・プラン確定済み。Codex は本プロンプトと参照ファイルだけで実装・検証する。

# 目的
既存の銘柄マスタ検索ツール（A）に、**グリッドbot適性スクリーナー（B）**を追加する。Aで絞った銘柄（または `--codes`）の日次価格から `swing5`（±5%日数）・`period_return`（方向感）・年率ボラ・最大DD・`grid_score`・`category` を算出し、`grid_score` 降順でランキングする `screen` 機能を CLI と Streamlit に足す。実装プランの全4タスク（screen / prices / CLI / Streamlit）を TDD で完了させる。

# 制約
- 使う技術: Python / pandas / yfinance / pytest（既存の streamlit・requests・xlrd・openpyxl に yfinance を追加）。
- 避ける手法: **実バックテスト（5%/5%往復の損益シミュレーション）は作らない**（将来Cの非ゴール）。Bは候補発見まで。
- 守る規約（プランの Global Constraints に厳密準拠）:
  - 指標定義・`grid_score = swing5 × max(0, 1 − |period_return|/T)`（既定 T=1.0, period_return は比率）・`category` 閾値（横ばい `|period_return|≤0.20`、上昇 `>0.20`）はプランどおり。
  - 価格取得は yfinance（ticker `f"{code}.T"`）。**取得失敗は落とさずスキップし理由を残す**。黙って進めず原因・影響・対応の3点で報告。
  - キャッシュ `data/prices/<code>.csv`（gitignore済み）、`--refresh-prices` で強制再取得。既定は絞った集合のみ（`--limit` 既定100）。
  - 出力/UIに「`grid_score` は候補スコアであり勝敗の断定ではない」注記。
  - 銘柄コードは文字列。テストはネット非依存（合成フィクスチャ／キャッシュ読取）。
  - 既存のAのテスト（11件）を壊さない。各タスクごとに pytest 緑→コミット（`feat:` 等）。

# 受け入れ基準
- `pytest` 全緑: 新規 `tests/test_screen.py`・`tests/test_prices.py`・`tests/test_cli_screen.py` ＋ 既存11件維持。
- `python cli.py screen --codes 6857 --cache-dir tests/fixtures/prices_cache --csv` が `grid_score` 列を含む出力を返す（ネット非依存）。
- `python cli.py screen --market プライム --limit 20 --period 1y` が実データ取得→ランキング表示できる（ネット接続時。失敗銘柄はスキップ注記）。
- `streamlit run streamlit_app.py` に「グリッド向き分析」タブが増え、例外なく描画される。
- `requirements.txt` に `yfinance` が加わり、`README.md` に `screen` の使い方と注記がある。

# 参照ファイル
- `docs/2026-12-16-volatility-screener-plan.md`: 実装の正本。タスク・関数署名・テスト・commit単位・Global Constraints・Review Focus。**これに従う。**
- `docs/2026-12-16-volatility-screener-design.md`: 背景・指標定義・非ゴール・builderに委ねる点。
- 既存コード: `src/stock_search/search.py`・`cli.py`・`streamlit_app.py`（拡張対象。作法を踏襲）。
- `README.md`（追記対象）。

# 完了報告の形式
1. 変更/作成したファイル一覧（パス）
2. `pytest` 実行結果（全緑・件数）
3. 動作確認（`cli.py screen` のキャッシュ例の出力、可能なら実データ取得例、`streamlit run` の起動可否）
4. 実装者判断で確定させた点（yfinance の呼び方・英数字コードの扱い・period既定・閾値 等）
5. 未達・保留があれば項目と理由を1行ずつ
