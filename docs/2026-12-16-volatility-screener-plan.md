# グリッド向きボラティリティ・スクリーナー（B）実装プラン

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:subagent-driven-development または superpowers:executing-plans。各タスクは TDD（失敗テスト→実装→通過→commit）。
> **実行方法（本件）**: Codex へ引き継ぐ。

**Goal:** Aで絞った銘柄の日次価格から、グリッドbot適性（スイング頻度×方向感の小ささ）を算出・ランキングする `screen` 機能を、CLIとStreamlitに追加する。

**Architecture:** 価格取得・キャッシュ（`prices.py`／ネット層）と指標算出（`screen.py`／純粋ロジック）を分離。CLI `screen` と Streamlit タブは薄いラッパ。実バックテストは非対象（将来C）。

**Tech Stack:** Python / pandas / yfinance / pytest（既存のstreamlit/requests/xlrd/openpyxlに追加）

**Spec:** `docs/2026-12-16-volatility-screener-design.md`

## Global Constraints

- 指標定義（spec §3 verbatim）: `ret_t = close_t/close_{t-1} − 1` / `daily_vol_annual = stdev(ret)×sqrt(252)` / `swing5 = count(|ret|≥0.05)`（`up5=count(ret≥0.05)`,`down5=count(ret≤−0.05)`）/ `period_return = close_last/close_first − 1` / `max_dd`=累積高値からの最大下落率。
- `grid_score = swing5 × max(0, 1 − |period_return|/T)`、既定 `T=1.0`。`period_return` は小数（%でなく比率）で式に入れる。
- `category`: `swing5 ≥ 中央値` かつ `|period_return| ≤ 0.20` → 「ATM向き」／ `swing5 ≥ 中央値` かつ `period_return > 0.20` → 「罠候補(上昇)」／ それ以外 → 「低頻度/その他」。
- ランキング既定キー `grid_score` 降順。raw指標も必ず列に残す（スコア単独で判断させない）。UI/出力に「候補スコアであり勝敗の断定ではない」注記。
- 価格取得は yfinance、ticker `f"{code}.T"`。取得失敗は **落とさずスキップ（理由を列に残す）**。黙って進めない（原因・影響・対応の3点）。
- 既定は絞った集合のみ（`--limit` 既定100）。キャッシュ `data/prices/<code>.csv`（gitignore済み）、`--refresh-prices` で強制再取得。
- 銘柄コードは文字列。コミットメッセージは `feat:`/`test:` 等の規約。

## Review Focus

- 価格系列が空/1点/極端に短い → `daily_vol_annual`・`period_return` を0除算やNaNで落とさず扱う。→ Task 1でテスト。
- 全銘柄で取得失敗 → 空結果でも例外にせず、理由付きで返す。→ Task 2/3でテスト。
- 下落トレンド（`period_return<0`）→ `|period_return|` で横ばい判定され「罠候補(上昇)」には入らない。→ Task 1でテスト。
- 対象1件のときの `swing5` 中央値と分類が破綻しない。→ Task 1でテスト。
- キャッシュ優先／`force` 再取得の分岐。→ Task 2でテスト（キャッシュ読取のみ・ネット非依存）。

---

### Task 1: 指標算出（screen.py・純粋ロジック）

**Files:**
- Create: `src/stock_search/screen.py`
- Create: `tests/fixtures/sample_prices.csv`（列 `code,date,close`。既知の swing5/period_return を持つ合成系列を複数コードぶん）
- Test: `tests/test_screen.py`

**Interfaces:**
- Consumes: なし（価格は呼び出し側から dict で渡す）
- Produces:
  - `grid_score(swing5: int, period_return: float, t: float = 1.0) -> float`
  - `metrics_for_series(close: pandas.Series) -> dict`（n_days, daily_vol_annual, swing5, up5, down5, period_return, max_dd）
  - `classify(swing5: int, period_return: float, swing5_median: float, threshold: float = 0.20) -> str`
  - `compute_metrics(prices_by_code: dict[str, pandas.DataFrame]) -> pandas.DataFrame`（上記＋code, grid_score, category 列。空dictは空DataFrame）

- [ ] **Step 1: 失敗テストを書く**

```python
# test_screen.py
from stock_search.screen import grid_score, metrics_for_series, classify, compute_metrics
import pandas as pd

def test_swing5_and_period_return_known_series():
    close = pd.Series([100,105,100,95,100])   # ±5%前後の動き・最終=初
    m = metrics_for_series(close)
    assert m["swing5"] >= 1
    assert abs(m["period_return"]) < 1e-9     # 100→100

def test_grid_score_penalizes_trend():
    assert grid_score(10, 0.0) == 10
    assert grid_score(10, 1.0) == 0           # |return|=100%で減点0
    assert grid_score(10, 0.5) == 5

def test_classify_flat_vs_uptrend_vs_downtrend():
    assert classify(10, 0.10, 5) == "ATM向き"
    assert classify(10, 0.50, 5) == "罠候補(上昇)"
    assert classify(10, -0.50, 5) != "罠候補(上昇)"   # 下落は上昇罠ではない

def test_compute_metrics_empty_and_singleton():
    assert len(compute_metrics({})) == 0
    one = {"6857": pd.DataFrame({"close":[100.0]})}
    out = compute_metrics(one)                 # 落ちない
    assert list(out["code"]) == ["6857"]
```

- [ ] **Step 2: テスト実行→失敗確認**  Run: `pytest tests/test_screen.py -v` / Expected: FAIL（未定義）
- [ ] **Step 3: `screen.py` 実装**  Global Constraints の式どおり。短系列・空は NaN/0 を安全に（例: n_days<2 で vol=0, period_return=0）。`category` は `compute_metrics` 内で swing5 中央値を出して付与。
- [ ] **Step 4: テスト実行→通過確認**  Run: `pytest tests/test_screen.py -v` / Expected: PASS
- [ ] **Step 5: Commit**
```bash
git add src/stock_search/screen.py tests/test_screen.py tests/fixtures/sample_prices.csv
git commit -m "feat: add grid-suitability metrics (screen.py)"
```

---

### Task 2: 価格取得・キャッシュ（prices.py）

**Files:**
- Create: `src/stock_search/prices.py`
- Create: `tests/fixtures/prices_cache/6857.csv`（キャッシュ読取テスト用・date,close）
- Test: `tests/test_prices.py`

**Interfaces:**
- Consumes: なし
- Produces:
  - `cache_path(code: str, cache_dir: str | Path) -> Path`
  - `load_cached(code, cache_dir) -> pandas.DataFrame | None`
  - `fetch_prices(codes: list[str], period: str = "1y", cache_dir="data/prices", force: bool = False) -> tuple[dict[str, pandas.DataFrame], dict[str, str]]`
    戻り値: (code→価格DF の dict, code→スキップ理由 の dict)。`force=False` はキャッシュ優先。yfinance ticker は `f"{code}.T"`。取得失敗は skipped に理由を入れ、落とさない。

- [ ] **Step 1: 失敗テストを書く（ネット非依存）**

```python
# test_prices.py
from stock_search.prices import cache_path, load_cached, fetch_prices
from pathlib import Path

def test_cache_path_and_load(tmp_path, monkeypatch):
    # fixtures/prices_cache/6857.csv を cache_dir に見立てて読む
    df = load_cached("6857", "tests/fixtures/prices_cache")
    assert df is not None and "close" in df.columns

def test_fetch_uses_cache_without_network():
    got, skipped = fetch_prices(["6857"], cache_dir="tests/fixtures/prices_cache", force=False)
    assert "6857" in got            # ネットに行かずキャッシュから
```

- [ ] **Step 2: テスト実行→失敗確認**  Run: `pytest tests/test_prices.py -v` / Expected: FAIL
- [ ] **Step 3: `prices.py` 実装**  `force=False` 時はキャッシュがあれば使う。無い/force時のみ yfinance 取得（`yfinance.download` か `Ticker().history`。API詳細は実装時に確認）。取得後キャッシュ保存。失敗は skipped に記録。
- [ ] **Step 4: テスト実行→通過確認**  Run: `pytest tests/test_prices.py -v` / Expected: PASS
- [ ] **Step 5: Commit**
```bash
git add src/stock_search/prices.py tests/test_prices.py tests/fixtures/prices_cache/6857.csv
git commit -m "feat: add price fetch with local cache (prices.py)"
```

---

### Task 3: screen 統合 ＋ CLI `screen` サブコマンド

**Files:**
- Modify: `cli.py`（`screen` サブコマンド追加）
- Create: `src/stock_search/__init__.py` は既存。統合関数は `screen.py` に追加してよい。
- Test: `tests/test_cli_screen.py`

**Interfaces:**
- Consumes: `search.search`/`load_stocks`（対象コード決定）, `prices.fetch_prices`, `screen.compute_metrics`
- Produces: `screen_run(df_master, *, codes=None, period, sort, limit, cache_dir, force) -> pandas.DataFrame`（screen.py）／ CLI `screen` が標準出力に表/CSV

- [ ] **Step 1: 失敗テストを書く**  `--codes 6857` ＋ `--cache-dir tests/fixtures/prices_cache` を使い、ネット非依存で `grid_score` 列を含む出力を確認。
```python
# test_cli_screen.py
from stock_search_cli import main   # cli.py
def test_cli_screen_outputs_grid_score(capsys):
    rc = main(["screen","--codes","6857","--cache-dir","tests/fixtures/prices_cache","--csv"])
    out = capsys.readouterr().out
    assert rc == 0 and "grid_score" in out
```
- [ ] **Step 2: テスト実行→失敗確認**  Expected: FAIL
- [ ] **Step 3: 実装**  `screen` サブコマンド: Aの絞り込み（`--market/--sector/...`）または `--codes` で対象決定→`fetch_prices`→`compute_metrics`→`--sort`（既定 grid_score 降順）→`--limit`。`--cache-dir`/`--refresh-prices`/`--period`/`--csv`。スキップ銘柄は末尾に件数と理由を注記。
- [ ] **Step 4: テスト実行→通過確認**  Expected: PASS
- [ ] **Step 5: Commit**
```bash
git add cli.py src/stock_search/screen.py tests/test_cli_screen.py
git commit -m "feat: add `screen` CLI subcommand"
```

---

### Task 4: Streamlit タブ ＋ requirements/README

**Files:**
- Modify: `streamlit_app.py`（「グリッド向き分析」タブ）
- Modify: `requirements.txt`（`yfinance` 追加）
- Modify: `README.md`（screen の使い方・注記）
- Test: `tests/test_streamlit_app.py`（既存スモークが通ること。可能なら screen タブの描画を1アサーション追加）

**Interfaces:**
- Consumes: `screen.screen_run` / `search.*`
- Produces: Streamlit に現在の絞り込み結果へ `screen` を実行するタブ（件数上限・取得時間の注意書き、`grid_score`/`swing5`/`period_return`/`category` 列、ソート、CSVダウンロード、「候補スコアであり断定でない」注記）

- [ ] **Step 1: 失敗テストを書く**  AppTest で screen タブを含むアプリが例外なく描画される。
- [ ] **Step 2: テスト実行→失敗確認**
- [ ] **Step 3: 実装**  タブ追加（薄く `screen` を呼ぶだけ）。`requirements.txt` に `yfinance` 追加。README に `python cli.py screen ...` 例と注記。
- [ ] **Step 4: テスト実行→通過確認**（AppTest不可環境なら手動起動確認）
- [ ] **Step 5: Commit**
```bash
git add streamlit_app.py requirements.txt README.md tests/test_streamlit_app.py
git commit -m "feat: add grid-suitability tab and docs"
```

---

## Self-Review（記入済み）

- **Spec coverage**: 指標=Task1 / 取得・キャッシュ=Task2 / screen統合・CLI=Task3 / Streamlit・依存・README=Task4 / 検算=各Task / 非ゴール(実バックテスト)は作らない。網羅。
- **Type consistency**: `compute_metrics(dict[str,DataFrame])->DataFrame`、`fetch_prices(...)->(dict, dict)`、`grid_score(int,float,float)->float` をTask3/4がそのまま使用。列名は Global Constraints に一元化。
- **Review Focus**: 5項目をTask1/2/3のテストに割付済み。
- **Proportion**: Spec より短く、式・署名・テスト名に限定（関数本体は書かない）。
