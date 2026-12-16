# Codex 引き継ぎ: 日本株 銘柄マスタ検索ツール（A-2）

> Claude で設計・プラン確定済み。Codex は本プロンプトと参照ファイルだけで実装・検証する（会話文脈は持たない前提で書き切っている）。

# 目的
JPXの上場銘柄一覧（`data_j.xls`）を取得・整形してローカルCSVに保存し、コード/銘柄名/市場/業種/規模で検索できるPython土台を作る。その上に **CLI** と **Streamlit のブラウザ表** を載せる。実装プランの全4タスク（fetch / search / CLI / Streamlit）を TDD で完了させる。

# 制約
- 使う技術: Python / pandas / xlrd（`.xls`読込・不可なら代替可） / requests / streamlit / pytest。
- 避ける手法: 価格データ・ボラティリティ計算・バックテスト本体は **作らない**（将来Bフェーズ・非ゴール）。DBや認証付きWebアプリにしない（ローカル単一CSVに留める）。
- 守る規約:
  - 銘柄コードは **文字列**（英数字コード `130A`・先頭ゼロ保持）。
  - 整形後の正準列（この順・この名前）: `["コード","銘柄名","市場・商品区分","33業種コード","33業種区分","17業種コード","17業種区分","規模コード","規模区分"]`。
  - 検索一致規則: `code`=前方一致 / `name`=部分一致 / `market`・`sector33`・`sector17`・`scale`=部分一致。すべて `na=False`・AND結合・`limit`でhead。
  - JPX配布URLは `fetch.py` の定数1か所に閉じ込める（実装時に最新URLを確認）。
  - 取得失敗・CSV未生成は黙って進めず、例外メッセージに `refresh` 実行を案内する。
  - 各タスクは失敗テスト→実装→通過→commit の順（プランのStep通り）。commit 前に `bash ~/.claude/scripts/self-review-check.sh --mode codex` を通す（`.claude/rules/self-review-evidence.md`）。

# 受け入れ基準
- `pytest` が全タスク緑。特に `search` の5軸と Review Focus 5項目（引数なし=全件、該当なし=空、英数字コード前方一致、market×sector33 のAND、CSV未生成で`FileNotFoundError`に`refresh`案内）のテストが通る。
- `python cli.py --name キオクシア` 等で検索結果が表示でき、`--csv` でコード列を含むCSVが出力され、`python cli.py refresh` でJPXから再取得できる。
- `streamlit run streamlit_app.py` で検索ボックス＋市場・33業種・規模の絞り込み＋一覧表＋CSVダウンロード＋データ更新が動く（AppText不可環境なら手動起動で確認）。
- `requirements.txt`・`README.md`（CLI例・streamlit起動・refresh手順）が揃う。

# 参照ファイル
- `docs/superpowers/plans/2026-12-16-stock-master-search.md`: 実装の正本。タスク分割・各関数の署名・テスト名/アサーション・commit単位・Global Constraints・Review Focus。**これに従って実装する。**
- `docs/superpowers/specs/2026-12-16-stock-master-search-design.md`: 背景・ゴール/非ゴール・データ源・構成図・builderに委ねる点（§7）。
- `CLAUDE.md` / `AGENTS.md`（リポジトリ直下）: コミットメッセージ規約（`feat:` 等）・禁止事項・データ分析規約（`## 検算`＝pytest）。
- `.claude/rules/self-review-evidence.md`: commit前 self-review の手順。

# 完了報告の形式
次を箇条書きで返す。
1. 変更/作成したファイル一覧（パス）。
2. `pytest` の実行結果（緑であること。件数も）。
3. 動作確認: `cli.py` の検索例の実出力と、`streamlit run` の起動可否。
4. 実装者判断で確定させた点（`.xls`読込エンジン、JPX `data_j.xls` の最新URL、フィクスチャ行数、CLI表整形の仕様など）。
5. 未達・保留があればその項目と理由を1行ずつ。
