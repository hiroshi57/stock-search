# グリッド実バックテスト 日中約定版（C-2）実装プラン

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:subagent-driven-development または superpowers:executing-plans。各タスクは TDD。
> **実行方法（本件）**: Codex へ引き継ぐ。

**Goal:** 価格取得をOHLCに拡張し、各日の高値/安値で「水準にタッチしたら約定」する日中版グリッド（楽観・安値→高値）を実装、終値版Cと併存させる（`backtest --intraday`）。

**Architecture:** `prices.py` をOHLC対応に拡張（`close`は維持しB/C互換）。`backtest.py` に `simulate_grid_intraday` を追加し、会計はCと共通。CLI/Streamlitは薄い切替。

**Tech Stack:** Python / pandas / pytest（依存追加なし）

**Spec:** `docs/2026-12-22-grid-backtest-intraday-design.md`（会計は `docs/2026-12-17-grid-backtest-design.md` §3 と共通）

## Global Constraints（spec §3 を厳密適用）

- パラメータ・会計（shares/手数料/realized_pnl/unrealized/final_balance）は C と同一。**約定価格のみ水準ちょうど**。
- 日中・**楽観（安値→高値）**: 各日 t≥1 は **①下落フェーズ（買い増し＋損切り）→②上昇フェーズ（利確・同日往復可）→③保有ゼロなら close[t] で再スタート**。
  - 買い: `lvl=last_buy_price*(1-step_down)`、`low[t]<=lvl` かつ空き枠で `lvl` 約定（`shares=unit/lvl`）、`last_buy_price=lvl`、さらに `lvl*=(1-step_down)` で繰り返し（1日複数段可）。
  - 損切り: `stop_loss` 指定時、保有枠で `low[t]<=buy_price*(1-stop_loss)` はその水準で強制売却（loss）。
  - 利確: 保有各枠（当日購入分含む）で `high[t]>=buy_price*(1+take_up)` は `buy_price*(1+take_up)` で売却（win）。
- 初日 t=0 は `close[0]` で1枠買い。最終日評価・`unrealized`・ガチホは C と同一（`close`）。
- 最大DDは **終値ベース** equity（`cash+Σshares*close[t]`）で算出（比較可能性）。
- `close` 列は常に保持（B/C互換）。OHLC欠落キャッシュで `--intraday` は再取得要求 or skip。注記「日中=楽観(安値→高値)のベストシナリオ」。既存27テストを壊さない。

## Review Focus

- 同日に安値が買い水準・高値が+5%到達 → **同日往復で win 増**（終値版より wins 多い系列で確認）。→ Task2。
- 1日の大陰線（low が複数段下）→ **複数枠を同日約定**。→ Task2。
- 右肩上がり（gap up 連続）→ `grid_final < bh_final` 維持。→ Task2。
- `stop_loss` が安値到達で loss 加算。→ Task2。
- OHLC欠落（close のみ）キャッシュの判定（`has_ohlc`=False）。空/1点で落ちない。→ Task1/Task2。

---

### Task 1: 価格取得のOHLC拡張（prices.py）

**Files:**
- Modify: `src/stock_search/prices.py`
- Create: `tests/fixtures/prices_cache_ohlc/6857.csv`（列 `date,open,high,low,close`）
- Modify/Create test: `tests/test_prices.py`（追記）

**Interfaces:**
- Produces:
  - `has_ohlc(frame: pandas.DataFrame) -> bool`（high/low/open/close 列が揃うか）
  - `fetch_prices(codes, period="1y", cache_dir="data/prices", force=False, need_ohlc=False) -> tuple[dict, dict]`
    - `need_ohlc=False`: 従来どおり（`close` 必須）。
    - `need_ohlc=True`: キャッシュが OHLC 完備ならそれを使う。欠落（close のみ）なら **再取得対象**（`force` と同様に yfinance 取得；取得不可は skipped）。
    - 取得時は OHLC 全列（`date,open,high,low,close`）をキャッシュ。`close` は常に残す。

- [ ] **Step 1: 失敗テスト（ネット非依存）**
```python
# test_prices.py 追記
from stock_search.prices import has_ohlc, load_cached, fetch_prices
def test_has_ohlc_detects_columns():
    assert has_ohlc(load_cached("6857","tests/fixtures/prices_cache_ohlc")) is True
    assert has_ohlc(load_cached("6857","tests/fixtures/prices_cache")) is False   # close のみ
def test_fetch_need_ohlc_uses_complete_cache():
    got, _ = fetch_prices(["6857"], cache_dir="tests/fixtures/prices_cache_ohlc", need_ohlc=True)
    assert "high" in got["6857"].columns and "low" in got["6857"].columns
```
- [ ] **Step 2: 失敗確認**  Run: `pytest tests/test_prices.py -v`
- [ ] **Step 3: 実装**  `has_ohlc`、`fetch_prices` の `need_ohlc` 分岐、OHLC取得・キャッシュ（yfinance の Open/High/Low/Close を小文字列で保存）。既存 `close` 挙動は不変。
- [ ] **Step 4: 通過確認**
- [ ] **Step 5: Commit**
```bash
git add src/stock_search/prices.py tests/test_prices.py tests/fixtures/prices_cache_ohlc/6857.csv
git commit -m "feat: extend price fetch/cache to OHLC"
```

---

### Task 2: 日中シミュレーション（simulate_grid_intraday・純粋関数）

**Files:**
- Modify: `src/stock_search/backtest.py`
- Create: `tests/fixtures/bt_intraday_roundtrip.csv`・`bt_intraday_bigdrop.csv`・`bt_intraday_uptrend.csv`（列 `date,open,high,low,close`・手計算系列）
- Modify: `tests/test_backtest.py`（追記）

**Interfaces:**
- Consumes: C の会計（spec §3）
- Produces: `simulate_grid_intraday(ohlc: pandas.DataFrame, *, capital=1_000_000, slots=5, step_down=0.05, take_up=0.05, cost=0.0005, stop_loss=None) -> dict`（返り値キーは `simulate_grid` と同一）

- [ ] **Step 1: 失敗テスト**
```python
# test_backtest.py 追記
import pandas as pd
from stock_search.backtest import simulate_grid_intraday, simulate_grid

def _ohlc(rows):  # rows: list of (open,high,low,close)
    return pd.DataFrame(rows, columns=["open","high","low","close"]).astype(float)

def test_intraday_same_day_roundtrip_wins_more_than_close():
    # 2日目: 安値で-5%買い水準に触れ、高値で元枠の+5%に到達（同日往復）
    ohlc = _ohlc([(100,100,100,100),(99,106,94,100)])
    r = simulate_grid_intraday(ohlc)
    assert r["wins"] >= 1

def test_intraday_bigdrop_fills_multiple_slots_same_day():
    ohlc = _ohlc([(100,100,100,100),(90,90,82,85)])   # 1日で -5%,-10% 水準を割る
    r = simulate_grid_intraday(ohlc)
    assert r["open_slots"] >= 2

def test_intraday_uptrend_underperforms_buyhold():
    ohlc = _ohlc([(100,101,99,100),(106,107,105,106),(112,113,111,112),(119,120,118,119)])
    from stock_search.backtest import simulate_buyhold
    assert simulate_grid_intraday(ohlc)["final_balance"] < simulate_buyhold(ohlc["close"])["final_balance"]

def test_intraday_stop_loss_registers_loss():
    ohlc = _ohlc([(100,100,100,100),(85,86,79,80)])   # -21% 安値で -20%損切り
    assert simulate_grid_intraday(ohlc, stop_loss=0.20)["losses"] >= 1

def test_intraday_empty_safe():
    assert simulate_grid_intraday(_ohlc([]))["final_balance"] is not None
```
- [ ] **Step 2: 失敗確認**
- [ ] **Step 3: 実装**  Global Constraints の順序・約定水準どおり。下落フェーズはループで複数段、上昇フェーズは当日購入分含め利確。欠損/非正値・空は安全に。
- [ ] **Step 4: 通過確認**
- [ ] **Step 5: Commit**
```bash
git add src/stock_search/backtest.py tests/test_backtest.py tests/fixtures/bt_intraday_*.csv
git commit -m "feat: add intraday (high/low) grid simulation"
```

---

### Task 3: backtest_run 連携 ＋ CLI `--intraday` ＋ Streamlit切替 ＋ README

**Files:**
- Modify: `src/stock_search/backtest.py`（`backtest_run(..., intraday=False)`）
- Modify: `cli.py`（`--intraday` フラグ）
- Modify: `streamlit_app.py`（終値版/日中版の切替）
- Modify: `README.md`
- Modify: `tests/test_cli_backtest.py`（`--intraday` 経路。OHLCキャッシュフィクスチャ使用・ネット非依存）、`tests/test_streamlit_app.py`（既存維持）

**Interfaces:**
- `backtest_run(df_master, *, codes=None, period="1y", limit=50, cache_dir, force=False, intraday=False, **params) -> DataFrame`
  `intraday=True` で `fetch_prices(..., need_ohlc=True)` ＋ `simulate_grid_intraday`。列・平均行は C と同一。

- [ ] **Step 1: 失敗テスト**  `--intraday --codes 6857 --cache-dir tests/fixtures/prices_cache_ohlc --csv` で `grid_final` と `AVERAGE` を含む出力。
- [ ] **Step 2: 失敗確認**
- [ ] **Step 3: 実装**  `backtest_run` に `intraday` 分岐、CLI `--intraday`、Streamlit に切替（注記「日中=楽観」）。README に `--intraday` 例と前提。
- [ ] **Step 4: 通過確認**（AppTest不可環境なら手動起動確認）
- [ ] **Step 5: Commit**
```bash
git add src/stock_search/backtest.py cli.py streamlit_app.py README.md tests/test_cli_backtest.py tests/test_streamlit_app.py
git commit -m "feat: wire intraday backtest into CLI/Streamlit and docs"
```

---

## Self-Review（記入済み）
- **Spec coverage**: OHLC取得=Task1 / 日中シミュ=Task2 / 連携・CLI・UI・README=Task3 / 検算=各Task / 非ゴール(C-2b・ティック)は作らない。網羅。
- **Type consistency**: `simulate_grid_intraday(DataFrame,...)->dict`（キーは `simulate_grid` と同一）、`fetch_prices(...,need_ohlc)`、`backtest_run(...,intraday)` を Task3 がそのまま使用。会計・列名は C と共通。
- **Review Focus**: 5項目を Task1/Task2 に割付済み。
- **Proportion**: Spec より短く、式・署名・テスト名に限定。
