# 日本株 銘柄マスタ検索ツール（A-2）実装プラン

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.
> **実行方法（本件）**: ユーザー方針により Codex へ引き継ぐ。各タスクは TDD（失敗テスト→実装→通過→commit）で進める。

**Goal:** JPXの上場銘柄一覧を取得・整形し、コード/銘柄名/市場/業種/規模で検索できるPython土台の上に、CLIとStreamlitの2つの見せ方を載せる。

**Architecture:** `fetch`（取得・整形・CSV保存）と `search`（読込・絞り込み）の純粋関数を中核に置き、`cli.py` と `streamlit_app.py` はその薄いラッパ。価格・ボラは扱わず（将来Bで列追加）、ローカル単一CSVで完結。

**Tech Stack:** Python / pandas / xlrd(.xls読込・要確認) / requests / streamlit / pytest

**Spec:** `docs/superpowers/specs/2026-12-16-stock-master-search-design.md`

## Global Constraints

- 銘柄コードは **文字列** として扱う（英数字コード例 `130A`・先頭ゼロ保持）。
- 整形後の正準列（この順・この名前）:
  `["コード","銘柄名","市場・商品区分","33業種コード","33業種区分","17業種コード","17業種区分","規模コード","規模区分"]`
  （`日付` は保持してよいが検索対象外。実装者判断）
- 検索の一致規則: `code`=前方一致(startswith) / `name`=部分一致(contains) / `market`・`sector33`・`sector17`・`scale`=部分一致(contains)。すべて `na=False`、AND結合。
- 成果物は `## 検算`（pytest）を伴う（データ分析規約）。
- 取得失敗時は黙って続けず、原因・影響・対応案の3点で報告する（例外メッセージに `refresh` 案内）。
- JPXの配布URLは `fetch.py` 内の定数1か所に閉じ込める。

## Review Focus

- 引数なし検索 → 全件（または `limit` 件）を返す。→ Task 2 でテスト。
- 該当なし → 空DataFrameを返す（例外にしない）。→ Task 2 でテスト。
- 英数字コードの前方一致が文字列として機能（`130A`・`13` で前方一致）。→ Task 2 でテスト。
- 複数条件のAND結合（market かつ sector33）。→ Task 2 でテスト。
- CSV未生成で `load_stocks` → `FileNotFoundError` に「`refresh` を実行」の案内を含める。→ Task 2 でテスト。

---

### Task 1: データ取得・整形（fetch）

**Files:**
- Create: `stock-search/src/stock_search/__init__.py`
- Create: `stock-search/src/stock_search/fetch.py`
- Create: `stock-search/tests/fixtures/sample_data_j.xls`（実データ数十行を切り出したフィクスチャ）
- Test: `stock-search/tests/test_fetch.py`

**Interfaces:**
- Consumes: なし
- Produces:
  - `JPX_URL: str`（定数）
  - `clean(raw: pandas.DataFrame) -> pandas.DataFrame` — 生データ→正準列・コード文字列化（純粋関数）
  - `read_xls(path) -> pandas.DataFrame` — `.xls` を読む（エンジンは実装者確認）
  - `refresh(out_path: str | Path, url: str = JPX_URL) -> pandas.DataFrame` — DL→read→clean→CSV保存し、clean済みDFを返す

- [ ] **Step 1: 失敗テストを書く（clean の検算）**

```python
# test_fetch.py
from stock_search.fetch import read_xls, clean
FIXTURE = "tests/fixtures/sample_data_j.xls"

def test_clean_produces_canonical_columns_and_string_code():
    raw = read_xls(FIXTURE)
    df = clean(raw)
    assert list(df.columns)[:9] == [
        "コード","銘柄名","市場・商品区分","33業種コード","33業種区分",
        "17業種コード","17業種区分","規模コード","規模区分",
    ]
    assert df["コード"].map(type).eq(str).all()      # コードは全て文字列
    assert len(df) == <フィクスチャ行数>               # 実装時にフィクスチャ行数で確定
```

- [ ] **Step 2: テストを実行し失敗を確認**

Run: `pytest stock-search/tests/test_fetch.py -v`
Expected: FAIL（`clean` 未定義 / モジュール無し）

- [ ] **Step 3: `read_xls`・`clean`・`refresh`・`JPX_URL` を `fetch.py` に実装**

`clean` は列を正準列へ正規化（余分な空白 strip、`コード` を `astype(str)`）。`refresh` は `requests` でDL→一時ファイル→`read_xls`→`clean`→`to_csv(out_path, index=False, encoding="utf-8-sig")`。`.xls` エンジンは xlrd を第一候補に、不可なら代替（実装者判断、design §7）。

- [ ] **Step 4: テストを実行し通過を確認**

Run: `pytest stock-search/tests/test_fetch.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add stock-search/src/stock_search/__init__.py stock-search/src/stock_search/fetch.py \
        stock-search/tests/test_fetch.py stock-search/tests/fixtures/sample_data_j.xls
git commit -m "feat: add JPX listed-stocks fetch and clean"
```

---

### Task 2: 検索モジュール（search）

**Files:**
- Create: `stock-search/src/stock_search/search.py`
- Create: `stock-search/tests/fixtures/sample_stocks.csv`（clean 後スキーマの小さなCSV・数十行、英数字コード `130A` を1行含む）
- Test: `stock-search/tests/test_search.py`

**Interfaces:**
- Consumes: 正準列スキーマ（Global Constraints）
- Produces:
  - `load_stocks(path: str | Path) -> pandas.DataFrame`（未生成時 `FileNotFoundError` に `refresh` 案内文）
  - `search(df, *, code=None, name=None, market=None, sector33=None, sector17=None, scale=None, limit=None) -> pandas.DataFrame`
  - `list_markets(df) -> list[str]` / `list_sectors33(df) -> list[str]` / `list_scales(df) -> list[str]`（重複除去・ソート）

- [ ] **Step 1: 失敗テストを書く（Review Focus を含む）**

```python
# test_search.py
from stock_search.search import load_stocks, search
import pytest
DF = load_stocks("tests/fixtures/sample_stocks.csv")

def test_search_by_name_substring():
    assert (search(DF, name="電").銘柄名.str.contains("電")).all()

def test_search_code_prefix_keeps_alnum_string():
    r = search(DF, code="130")
    assert "130A" in set(r["コード"])

def test_search_and_combines_market_and_sector():
    r = search(DF, market="プライム", sector33="電気機器")
    assert (r["市場・商品区分"].str.contains("プライム")).all()
    assert (r["33業種区分"].str.contains("電気機器")).all()

def test_no_match_returns_empty_not_error():
    assert len(search(DF, name="該当なし銘柄XYZ")) == 0

def test_no_args_returns_all_or_limit():
    assert len(search(DF)) == len(DF)
    assert len(search(DF, limit=3)) == 3

def test_load_missing_csv_hints_refresh():
    with pytest.raises(FileNotFoundError) as e:
        load_stocks("tests/fixtures/does_not_exist.csv")
    assert "refresh" in str(e.value)
```

- [ ] **Step 2: テストを実行し失敗を確認**

Run: `pytest stock-search/tests/test_search.py -v`
Expected: FAIL（`search` 未定義）

- [ ] **Step 3: `load_stocks`・`search`・`list_*` を `search.py` に実装**

`load_stocks` は `read_csv(..., dtype={"コード": str})`。欠損時は `FileNotFoundError("... `refresh` を実行してください")`。`search` は Global Constraints の一致規則どおり AND でブールマスクを積み、最後に `limit` で `head`。

- [ ] **Step 4: テストを実行し通過を確認**

Run: `pytest stock-search/tests/test_search.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add stock-search/src/stock_search/search.py stock-search/tests/test_search.py \
        stock-search/tests/fixtures/sample_stocks.csv
git commit -m "feat: add stock search/filter module"
```

---

### Task 3: CLI

**Files:**
- Create: `stock-search/cli.py`
- Test: `stock-search/tests/test_cli.py`

**Interfaces:**
- Consumes: `search.load_stocks` / `search.search`、`fetch.refresh`
- Produces: `main(argv: list[str]) -> int`（検索結果を stdout に出力、`--csv` でCSV、`refresh` サブコマンドで再取得）

- [ ] **Step 1: 失敗テストを書く**

```python
# test_cli.py — main() を直接呼び、CSVパスを環境変数 or 引数で差し込む
from stock_search_cli import main   # 実体は cli.py（パス解決は実装者）

def test_cli_name_search_outputs_code(capsys, monkeypatch):
    # フィクスチャCSVを使うよう DATA パスを注入（--data オプション想定）
    rc = main(["--data", "tests/fixtures/sample_stocks.csv", "--name", "電", "--csv"])
    out = capsys.readouterr().out
    assert rc == 0
    assert "コード" in out            # CSVヘッダ
```

- [ ] **Step 2: テストを実行し失敗を確認**

Run: `pytest stock-search/tests/test_cli.py -v`
Expected: FAIL

- [ ] **Step 3: `cli.py` に argparse 実装**

オプション: `--data`（既定は `data/listed_stocks.csv`）/ `--code --name --market --sector --sector17 --scale --limit --csv`、サブコマンド `refresh`。表示は見やすい表、`--csv` で `to_csv`。表整形・`--json` 追加は実装者判断（design §7）。テスト用に `--data` で読込元を差し替え可能にする。

- [ ] **Step 4: テストを実行し通過を確認**

Run: `pytest stock-search/tests/test_cli.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add stock-search/cli.py stock-search/tests/test_cli.py
git commit -m "feat: add CLI for stock search and refresh"
```

---

### Task 4: Streamlit 表 ＋ 仕上げ（requirements / README）

**Files:**
- Create: `stock-search/streamlit_app.py`
- Create: `stock-search/requirements.txt`
- Create: `stock-search/README.md`
- Test: `stock-search/tests/test_streamlit_app.py`（`streamlit.testing.v1.AppTest` のスモーク。環境で不可なら手動確認ステップに置換・実装者判断）

**Interfaces:**
- Consumes: `search.load_stocks` / `search.search` / `search.list_*`、`fetch.refresh`
- Produces: Streamlit アプリ（検索ボックス＋市場・33業種・規模の複数選択＋一覧テーブル＋件数＋CSVダウンロード＋データ更新ボタン）

- [ ] **Step 1: 失敗テストを書く（AppTest スモーク）**

```python
# test_streamlit_app.py
from streamlit.testing.v1 import AppTest
def test_app_renders_table():
    at = AppTest.from_file("streamlit_app.py").run()
    assert not at.exception
```

- [ ] **Step 2: テストを実行し失敗を確認**

Run: `pytest stock-search/tests/test_streamlit_app.py -v`
Expected: FAIL（アプリ無し）

- [ ] **Step 3: `streamlit_app.py` 実装＋ `requirements.txt`・`README.md`**

検索・絞り込みは `search` モジュールを呼ぶだけの薄い層。`list_*` で選択肢生成、`st.dataframe` で表示、`st.download_button` でCSV、`st.button("データ更新")` で `fetch.refresh`。CSV未生成時は「データ更新を押す / `python cli.py refresh`」を案内。`requirements.txt` に依存固定、`README.md` に CLI例・`streamlit run streamlit_app.py`・refresh手順。

- [ ] **Step 4: テストを実行し通過を確認**

Run: `pytest stock-search/tests/test_streamlit_app.py -v`
Expected: PASS（AppTest不可環境なら手動起動確認に置換）

- [ ] **Step 5: Commit**

```bash
git add stock-search/streamlit_app.py stock-search/requirements.txt stock-search/README.md \
        stock-search/tests/test_streamlit_app.py
git commit -m "feat: add Streamlit browser table and docs"
```

---

## Self-Review（記入済み）

- **Spec coverage**: データ取得=Task1 / 検索5軸=Task2 / CLI=Task3 / Streamlit=Task4 / refresh=Task1+CLI+Streamlit / 検算=各Task / B拡張性=正準列＋薄いUIで担保。網羅。
- **Type consistency**: `search(df, *, code,name,market,sector33,sector17,scale,limit)` は Task2定義をTask3/4がそのまま使用。正準列名は Global Constraints に一元化。
- **Review Focus**: 5項目すべて Task2 のテストに割付済み。
- **Proportion**: Spec より短く、本文は署名・テスト名・一致規則の決定に限定（関数本体は書かない）。
