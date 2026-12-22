# 設計書: グリッド実バックテスト 日中約定版（C-2 / 楽観・安値→高値）

- **作成日**: 2026-12-22
- **リポジトリ**: hiroshi57/stock-search
- **前提**: A/B/C 完成・push済み。C-2 は C の枠組みを再利用し、終値ベース（C-1）と**併存**する。
- **ステータス**: ドラフト（承認待ち）

---

## 1. 意図（なぜ作るか）

C（終値ベース）は「+5%/−5%に触れた瞬間」を終値でしか見られなかった。C-2 は**各日の高値/安値**を使い、
記事の「**+5%上がった瞬間に利確／−5%下がった瞬間に買い**」をより忠実に再現する。
日中の値幅を使うので、**1日で複数段の買い増し・複数枠の利確・同日内の往復**まで表現できる。

ユーザー選択: **C-2a = 楽観（安値→高値）**。同日に買いと売りが両方タッチした場合、「下げてから戻す」順と仮定し、
グリッドに最も有利なベストシナリオで検証する（記事の「ベストでも負ける」を最も厳しく検証するため）。

---

## 2. ゴール / 非ゴール / アンチゴール

### ゴール
- 価格取得を **OHLC（open/high/low/close）** に拡張（キャッシュも拡張）。既存の終値ベース機能（B/C）は従来どおり動く。
- `simulate_grid_intraday(ohlc, ...)` を実装し、`cli.py backtest --intraday` で呼べる。終値版Cと併存。
- 返り値・比較表の形は C と同一（`final_balance, realized_pnl, unrealized, wins, losses, max_dd, open_slots` / ガチホ比較）。
- 各タスクに `## 検算`（pytest・ネット非依存）。

### 非ゴール
- 真のティック/分足。日足OHLCの範囲内で「水準にタッチしたら約定」を仮定するだけ。
- C-2b（保守・高値→安値）は今回作らない（将来オプション化可）。
- 税・配当・信用・分割の精密処理。

### アンチゴール
- 同日順の仮定を隠すこと。→ 「楽観（安値→高値）＝ベストシナリオ」と出力/READMEに明記。

---

## 3. シミュレーション仕様（日中・楽観・厳密定義）

記号: 日次 `open[t], high[t], low[t], close[t]`（Bのキャッシュ拡張＝調整後OHLC）。パラメータは C と同じ
（`capital=1_000_000, slots=5, step_down=take_up=0.05, cost=0.0005, stop_loss=None`、`unit=capital/slots`）。
会計（shares・手数料・realized_pnl・unrealized・final_balance）は C（spec 2026-12-17 §3）と同一。**約定価格だけが異なる**（終値ではなく水準ちょうど）。

### 進行（t=0 で初日1枠を `close[0]` で買う。t≥1、各日 `low→high` の順と仮定）
1. **下落フェーズ（low まで下げたと仮定）＝ 買い増し／損切り**（空き枠がある限り繰り返し）:
   - 次の買い水準 `lvl = last_buy_price*(1-step_down)`。`low[t] <= lvl` かつ空き枠ありなら **`lvl` で1枠買う**。`last_buy_price=lvl`。
     さらに `lvl = lvl*(1-step_down)` と下げて、`low[t] <= lvl` の間・空き枠がある間くり返す（**1日で複数段**可）。
   - `stop_loss` 指定時、保有枠で `low[t] <= buy_price*(1-stop_loss)` のものは **その損切り水準で強制売却**（loss）。
2. **上昇フェーズ（high まで戻したと仮定）＝ 利確**:
   - 保有する各枠（**この日に買った枠も含む＝同日往復可**）について、`high[t] >= buy_price*(1+take_up)` なら
     **`buy_price*(1+take_up)` で売却**（win）。
3. **再スタート**: フェーズ2後に保有ゼロなら、その日の **`close[t]`** で1枠買う（Cと同じ）。
4. **最終日**: 保有枠を `close[last]` で評価。`unrealized`・`final_balance` は C と同一定義。

### 約定価格（ポイント）
- 買い: グリッド水準 `lvl`（＝`last_buy_price*0.95^k`）で約定。`shares = unit/lvl`。
- 売り: `buy_price*1.05` で約定。手数料は C と同じく両サイド `cost`。

### 最大ドローダウン
- C と同じく **終値ベースの equity** で算出（`equity_t = cash + Σshares*close[t]`）。日中安値は約定判定のみに使い、DDは終値で比較可能性を保つ（設計上の決定）。

### ガチホ
- C と同一（`close` で評価）。

---

## 4. 作り方（決めたhow）

### 価格取得の拡張（prices.py）
- `fetch_prices` が **OHLC を取得・キャッシュ**（キャッシュ列: `date,open,high,low,close`）。`close` は従来どおり残すので B/C はそのまま動く。
- 既存の「close のみ」キャッシュしか無い銘柄で C-2 を回す場合は **OHLC が無い → 強制再取得**（または skip 理由）。`fetch_prices(..., need_ohlc=True)` で要求。

### API（backtest.py に追加）
- `simulate_grid_intraday(ohlc: pandas.DataFrame, *, capital=1_000_000, slots=5, step_down=0.05, take_up=0.05, cost=0.0005, stop_loss=None) -> dict`（返り値キーは `simulate_grid` と同一）
- `backtest_run(..., intraday: bool=False, ...)`: `intraday=True` で各銘柄を `simulate_grid_intraday` で回す（OHLC要求）。

### CLI
- `python cli.py backtest --intraday --codes 285A,9984 --period 1y`（日中・楽観）
- 既存の終値版は `--intraday` なしで従来どおり。注記に「日中=楽観(安値→高値)のベストシナリオ」。

### Streamlit
- 「バックテスト」タブに **終値版/日中版の切替**（チェックボックス or ラジオ）を追加。注記つき。

### 検算（pytest・ネット非依存）
- 合成 OHLC フィクスチャで:
  - 同日に安値が買い水準・高値が+5%に達する日 → **同日往復で win が増える**（終値版より wins が多い）。
  - 1日の大陰線（low が複数段下）→ **複数枠を同日に約定**。
  - 右肩上がり（gap up 連続）→ `grid_final < bh_final`（記事の構造は日中でも維持）。
  - `stop_loss` が安値到達で loss 加算。
  - OHLC 欠落時のハンドリング（再取得要求 or skip）。空/1点で落ちない。

### 依存
- 追加なし（yfinance は OHLC を返す）。

---

## 5. 検討した作り方（Approaches）
- **C-2a 楽観（安値→高値）**（採用）: グリッドにベストシナリオ。記事の主張を最も厳しく検証。
- **C-2b 保守（高値→安値）**（将来）: 下振れを厳しく見る。`order="pessimistic"` としてオプション追加可能。
- **終値版Cを置換**（却下）: 併存させ、比較できる方が有用。

---

## 6. builderに委ねる点
- 同日に「買い水準」と「損切り水準」が同時に該当する場合の端数・順序（§3の順序は固定、細部は任せる）。
- OHLC 欠落キャッシュの扱い（再取得 or skip）の最終実装。
- Streamlit の切替UIの見せ方。
- 合成OHLCフィクスチャの具体値（手計算できる単純な系列）。
