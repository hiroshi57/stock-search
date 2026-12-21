# 5%往復グリッド実バックテスト（C）実装プラン

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:subagent-driven-development または superpowers:executing-plans。各タスクは TDD（失敗テスト→実装→通過→commit）。
> **実行方法（本件）**: Codex へ引き継ぐ。

**Goal:** 日次終値から「5%下落で買い増し・5%上昇で利確」のグリッド戦略とガチホを回し、最終残高・勝敗・含み損・最大DDを比較する `backtest` 機能を CLI と Streamlit に追加する。

**Architecture:** `backtest.py` に純粋関数（`simulate_grid`/`simulate_buyhold`）と集計（`backtest_run`）を置き、CLI/Streamlit は薄いラッパ。価格取得は B の `prices.py` を再利用。終値ベース（C-1）。

**Tech Stack:** Python / pandas / pytest（依存追加なし）

**Spec:** `docs/2026-12-17-grid-backtest-design.md`

## Global Constraints（spec §3 を厳密適用）

- `unit = capital/slots`（既定 capital=1_000_000, slots=5 → 200_000）。`step_down=take_up=0.05`、`cost=0.0005`（買い・売り各々）、`stop_loss=None`。
- 買い: `shares=unit/p`、`cash-=unit`、`cash-=unit*cost`、slotに`buy_price,shares,buy_fee=unit*cost`、`last_buy_price=p`。
- 売り: `gross=shares*p`、`sell_fee=gross*cost`、`cash+=gross-sell_fee`、`realized_pnl+=(gross-sell_fee)-(unit+buy_fee)`。利確=win、`stop_loss`発動=loss。
- 進行（t=0で1枠買い。t≥1は **売り→(保有ゼロなら終値で再スタート1枠)→(保有残れば買い増し最大1枠/日：空き枠あり且つ `p<=last_buy_price*(1-step_down)`)** の順）。
- 終了: `open_value=Σshares*p_last`、`unrealized=Σ(shares*p_last-(unit+buy_fee))`、`final_balance=cash+open_value`。
- `max_dd=min_t(equity_t/peak-1)`、`equity_t=cash+Σshares*p[t]`。
- ガチホ: `shares_bh=capital/p[0]`、`final_balance=shares_bh*p_last-capital*cost`、同式で`max_dd`。
- 出力/UIに「ガチホ比較を併記・勝てる保証ではない」注記。コードは文字列。テストはネット非依存。既存20テストを壊さない。

## Review Focus

- 右肩上がり単調系列 → `grid_final < bh_final`（記事の構造）。→ Task1でテスト。
- 下げ続けて5枠満席のまま終了 → `unrealized<0` かつ `final_balance<bh_final`。→ Task1でテスト。
- 全枠利確→保有ゼロ→翌日終値で再スタートが起きる。→ Task1でテスト。
- `cost` 控除と `stop_loss` の `losses` 加算。→ Task1でテスト。
- 空/1点系列で落ちない（`final_balance`等が定義可能）。→ Task1でテスト。

---

### Task 1: コアシミュレーション（backtest.py・純粋関数）

**Files:**
- Create: `src/stock_search/backtest.py`
- Create: `tests/fixtures/bt_roundtrip.csv`・`bt_uptrend.csv`・`bt_downtrend.csv`（列 `date,close`。手計算できる単純系列）
- Test: `tests/test_backtest.py`

**Interfaces:**
- Consumes: なし
- Produces:
  - `simulate_grid(close: pandas.Series, *, capital=1_000_000, slots=5, step_down=0.05, take_up=0.05, cost=0.0005, stop_loss=None) -> dict`（キー: `final_balance, realized_pnl, unrealized, wins, losses, max_dd, open_slots`）
  - `simulate_buyhold(close: pandas.Series, *, capital=1_000_000, cost=0.0005) -> dict`（キー: `final_balance, max_dd`）

- [ ] **Step 1: 失敗テストを書く**

```python
# test_backtest.py
from stock_search.backtest import simulate_grid, simulate_buyhold
import pandas as pd

def test_single_roundtrip_counts_one_win():
    # 100 -> 105(+5%) で1枠利確
    r = simulate_grid(pd.Series([100.0, 105.0]))
    assert r["wins"] == 1 and r["losses"] == 0
    assert r["realized_pnl"] > 0

def test_uptrend_grid_underperforms_buyhold():
    close = pd.Series([100,106,112,119,126,134], dtype=float)  # 単調上昇
    g = simulate_grid(close); b = simulate_buyhold(close)
    assert g["final_balance"] < b["final_balance"]

def test_downtrend_fills_slots_and_shows_unrealized_loss():
    close = pd.Series([100,94,88,82,76,70], dtype=float)       # 5枠埋まり塩漬け
    g = simulate_grid(close)
    assert g["unrealized"] < 0
    assert g["final_balance"] < simulate_buyhold(close)["final_balance"]

def test_stop_loss_registers_loss():
    close = pd.Series([100,79], dtype=float)                   # -21% で -20%損切り発動
    r = simulate_grid(close, stop_loss=0.20)
    assert r["losses"] >= 1

def test_empty_and_singleton_safe():
    assert simulate_grid(pd.Series([], dtype=float))["final_balance"] is not None
    assert simulate_grid(pd.Series([100.0]))["wins"] == 0
```

- [ ] **Step 2: テスト実行→失敗確認**  Run: `pytest tests/test_backtest.py -v` / Expected: FAIL
- [ ] **Step 3: `backtest.py` 実装**  Global Constraints の順序・式どおり。欠損/非正値は除外、空/1点は安全に（`final_balance=capital`等）。
- [ ] **Step 4: テスト実行→通過確認**  Expected: PASS
- [ ] **Step 5: Commit**
```bash
git add src/stock_search/backtest.py tests/test_backtest.py tests/fixtures/bt_*.csv
git commit -m "feat: add 5% grid vs buy-and-hold simulation (backtest.py)"
```

---

### Task 2: 集計（backtest_run）＋ CLI `backtest` サブコマンド

**Files:**
- Modify: `cli.py`（`backtest` サブコマンド）
- Modify: `src/stock_search/backtest.py`（`backtest_run` を追加）
- Test: `tests/test_cli_backtest.py`

**Interfaces:**
- Consumes: `search.search`/`load_stocks`, `prices.fetch_prices`, `simulate_grid`/`simulate_buyhold`
- Produces: `backtest_run(df_master, *, codes=None, period="1y", limit=50, cache_dir="data/prices", force=False, **params) -> pandas.DataFrame`
  列: `code,name,grid_final,bh_final,wins,losses,realized_pnl,unrealized,grid_max_dd,bh_max_dd,grid_vs_bh`。末尾に `code="AVERAGE"` の平均行。`attrs["skipped"]`。

- [ ] **Step 1: 失敗テストを書く**  `--codes`＋`--cache-dir tests/fixtures/prices_cache` でネット非依存、出力に `grid_final` と `AVERAGE` 行。
```python
# test_cli_backtest.py
from stock_search_cli import main
def test_cli_backtest_outputs_comparison(capsys):
    rc = main(["backtest","--codes","6857","--cache-dir","tests/fixtures/prices_cache","--csv"])
    out = capsys.readouterr().out
    assert rc == 0 and "grid_final" in out and "AVERAGE" in out
```
- [ ] **Step 2: テスト実行→失敗確認**
- [ ] **Step 3: 実装**  `backtest` サブコマンド: Aの絞り込み or `--codes`→`fetch_prices`→各銘柄 `simulate_grid`/`simulate_buyhold`→比較表＋平均行。`--capital/--slots/--step/--take/--cost/--stop-loss/--period/--limit/--detail <code>/--csv/--cache-dir/--refresh-prices`。`--detail` は1銘柄の内訳。スキップは注記。注記「勝てる保証ではない」。
- [ ] **Step 4: テスト実行→通過確認**
- [ ] **Step 5: Commit**
```bash
git add cli.py src/stock_search/backtest.py tests/test_cli_backtest.py
git commit -m "feat: add `backtest` CLI subcommand with buy-and-hold comparison"
```

---

### Task 3: Streamlit タブ ＋ README

**Files:**
- Modify: `streamlit_app.py`（「バックテスト」タブ）
- Modify: `README.md`
- Test: `tests/test_streamlit_app.py`（既存スモーク維持、可能ならタブ描画を1アサーション）

**Interfaces:**
- Consumes: `backtest.backtest_run` / `search.*`
- Produces: 対象（絞り込み or コード）＋パラメータを指定して実行する「バックテスト」タブ（比較表・平均・CSVダウンロード・注記）

- [ ] **Step 1: 失敗テスト（AppTestでタブ含め例外なく描画）**
- [ ] **Step 2: 失敗確認**
- [ ] **Step 3: 実装**  薄く `backtest_run` を呼ぶタブ。README に `python cli.py backtest ...` 例・ガチホ比較の見方・注記。
- [ ] **Step 4: 通過確認**（AppTest不可環境なら手動起動確認）
- [ ] **Step 5: Commit**
```bash
git add streamlit_app.py README.md tests/test_streamlit_app.py
git commit -m "feat: add backtest tab and docs"
```

---

## Self-Review（記入済み）

- **Spec coverage**: シミュレーション=Task1 / 集計・CLI=Task2 / Streamlit・README=Task3 / 検算=各Task / 非ゴール(日中約定・税)は作らない。網羅。
- **Type consistency**: `simulate_grid(Series,...)->dict`・`simulate_buyhold(Series,...)->dict`・`backtest_run(...)->DataFrame` をTask2/3がそのまま使用。会計式・列名は Global Constraints に一元化。
- **Review Focus**: 5項目をTask1に割付済み。
- **Proportion**: Spec より短く、式・署名・テスト名に限定（関数本体は書かない）。
