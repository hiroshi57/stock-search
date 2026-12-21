# 設計書: 5%往復グリッド実バックテスト（C / 終値ベース）

- **作成日**: 2026-12-17
- **リポジトリ**: hiroshi57/stock-search
- **前提**: A（銘柄検索）・B（グリッド向きスクリーナー）完成・push済み。CはBの価格取得（yfinanceキャッシュ）を再利用。
- **ステータス**: ドラフト（承認待ち）

---

## 1. 意図（なぜ作るか）

note記事の本体。「5%下落で買い増し・5%上昇で利確」の往復グリッドを実際に回し、
**決済勝敗・実現利益・含み損・最終残高・最大DD**を算出して**ガチホ（初日全額買って放置）と比較**する。
記事の核心（**勝率100%でもガチホの約1/3**＝利益にフタ・含み損を満額抱える構造）を再現・検証できるようにする。

ユーザー選択: **C-1 = 終値ベース**（日次終値だけでルール判定。既存キャッシュで完結・再現性重視）。

---

## 2. ゴール / 非ゴール / アンチゴール

### ゴール
- 1銘柄の日次終値系列に対し、グリッド戦略とガチホを回して指標を返す（純粋関数・テスト可能）。
- 複数銘柄のバッチ比較表＋平均集計（記事の「49社平均」に相当）。
- CLI `backtest` と Streamlit タブで出力。パラメータ可変（既定は記事準拠）。
- 各タスクに `## 検算`（pytest・ネット非依存）。

### 非ゴール
- 日中（高値/安値）約定・ザラ場再現（C-2。将来）。
- 税・配当・貸株・信用・分割の精密処理（分割は調整後終値で吸収、税は非対象）。
- 戦略の最適化・パラメータ探索。

### アンチゴール
- 「このbotで勝てる」と読める表現。→ 記事どおり**ガチホ比較を必ず併記**し、構造的な負けを可視化する。

---

## 3. シミュレーション仕様（終値ベース・厳密定義）

記号: 日次終値列 `p[0..T-1]`（Bのキャッシュ＝調整後終値を使用）。

### パラメータ（既定=記事）
- `capital = 1_000_000`、`slots = 5` → `unit = capital/slots = 200_000`
- `step_down = 0.05`（買い増しトリガー）、`take_up = 0.05`（利確トリガー）
- `cost = 0.0005`（片道0.05%。買い・売りそれぞれに課す＝往復0.10%）
- `stop_loss = None`（任意。例 0.20 で各枠が買値−20%に達したら強制損切り＝記事の改良案③）

### 枠（slot）の会計
- **買い**（価格 p で1枠）: `shares = unit / p`、`cash -= unit`、`cash -= unit*cost`（手数料）。slotに `buy_price=p, shares, buy_fee=unit*cost` を記録。`last_buy_price = p`。
- **売り**（価格 p で1枠）: `gross = shares*p`、`sell_fee = gross*cost`、`cash += gross - sell_fee`。
  `realized_pnl += (gross - sell_fee) - (unit + buy_fee)`。利確なら `wins += 1`、損切りなら `losses += 1`。

### 進行（t=0 → T-1、毎日の終値で判定）
1. **初日 t=0**: 1枠を `p[0]` で買う。`last_buy_price = p[0]`。
2. **t≥1、各日**（この順で処理）:
   1. **売り判定**: 保有する各枠について
      - `p[t] >= buy_price*(1+take_up)` なら利確（win）。
      - `stop_loss` 指定時、`p[t] <= buy_price*(1-stop_loss)` なら強制損切り（loss）。
   2. **売り後に保有ゼロなら再スタート**: その日の終値 `p[t]` で1枠買う（初日と同じ扱い）。
   3. **保有が残っていれば買い増し判定（最大1枠/日）**: 空き枠があり `p[t] <= last_buy_price*(1-step_down)` なら1枠買う。
      （1日で複数段ぶん下げても買い増しは**1日1枠まで**＝終値粒度の簡約。設計上の明示的な決定。）
3. **最終日 t=T-1 の評価**:
   - 保有各枠の時価 `shares*p[last]`。`open_value = Σ shares*p[last]`。
   - `含み損益 = Σ (shares*p[last] − (unit + buy_fee))`（払った額に対する評価損益。負なら含み損）。
   - `最終残高 = cash + open_value`。
   - `決済成績 = wins勝 losses敗`、`実現利益 = realized_pnl`。

### 最大ドローダウン（両戦略共通）
- 各日の `equity_t = cash + Σ(保有shares * p[t])`（グリッド）/ `shares_bh * p[t]`（ガチホ）。
- `max_dd = min_t( equity_t / running_peak_t − 1 )`（負の%）。

### ガチホ（比較対象）
- 初日に全額: `shares_bh = capital / p[0]`、初回手数料 `capital*cost` を控除（`cash_bh = −capital*cost` 相当）。
- `最終残高_bh = shares_bh * p[last] − capital*cost`、`最大DD_bh` は上式。

---

## 4. 作り方（決めたhow）

### 構成（A/Bに追加）
```
src/stock_search/
  backtest.py   # simulate_grid / simulate_buyhold / backtest_run（純粋ロジック＋集計）
cli.py          # `backtest` サブコマンド追加
streamlit_app.py# 「バックテスト」タブ追加
tests/
  test_backtest.py
  fixtures/bt_*.csv  # 既知結果の合成終値系列（往復・右肩上がり・満席塩漬け 等）
```

### API
- `simulate_grid(close: pandas.Series, *, capital=1_000_000, slots=5, step_down=0.05, take_up=0.05, cost=0.0005, stop_loss=None) -> dict`
  戻り値キー: `final_balance, realized_pnl, unrealized, wins, losses, max_dd, open_slots`
- `simulate_buyhold(close, *, capital=1_000_000, cost=0.0005) -> dict`
  戻り値キー: `final_balance, max_dd`
- `backtest_run(df_master, *, codes=None, period="1y", limit=50, cache_dir="data/prices", force=False, **params) -> pandas.DataFrame`
  列: `code, name, grid_final, bh_final, wins, losses, realized_pnl, unrealized, grid_max_dd, bh_max_dd, grid_vs_bh(=grid_final-bh_final)`。
  末尾に**平均行**（`code="AVERAGE"`）を付す（記事の49社平均に相当）。`result.attrs["skipped"]` にスキップ理由。

### CLI
- `python cli.py backtest --codes 285A,9984,5803 --period 1y`（比較表＋平均）
- `python cli.py backtest --market プライム --limit 50 --stop-loss 0.20`
- `--capital/--slots/--step/--take/--cost/--detail <code>`（単一銘柄の内訳）、`--csv`

### Streamlit
- 「バックテスト」タブ: 対象（絞り込み or コード）とパラメータを指定して実行、比較表・平均・CSVダウンロード。「ガチホ比較を併記／勝てる保証ではない」注記。

### 検算（pytest・ネット非依存）
- `simulate_grid` を合成系列で手計算値と一致確認:
  - 1往復（+5%で利確）で `wins=1`・`realized_pnl` が手数料込みの既知値。
  - **右肩上がり単調**系列 → `grid_final < bh_final`（記事の構造を再現）。
  - 下げ続けて5枠満席のまま終了 → `unrealized<0`・`final_balance<bh_final`。
  - `cost` 控除が効く／`stop_loss` で `losses` 加算。
  - 空・1点系列で落ちない。
- `simulate_buyhold` の `final_balance/max_dd`。
- `backtest_run` の平均行・列構成（キャッシュフィクスチャ使用）。

### 依存
- 追加なし（pandas のみ。価格取得はB再利用）。

---

## 5. 検討した作り方（Approaches）

- **C-1 終値ベース**（採用）: 日次終値で判定。単純・再現性高・既存キャッシュで完結。記事の構造的結論の再現に十分。
- **C-2 日中(高値/安値)ベース**（将来）: 「瞬間」に近いがOHLC取得と同日約定順の仮定が必要。C-1の上に拡張可能。
- **イベント駆動の汎用バックテストFW導入**（却下）: 過剰。記事の単一戦略には重い。

---

## 6. builderに委ねる点
- 同日に売りと買いが両立する際の端数・丸めの扱い（仕様の順序は§3で固定、実装細部は任せる）。
- `--detail` の内訳表示（トレードログの列・粒度）。
- Streamlit の表レイアウト・平均行の強調。
- 合成フィクスチャの具体値（手計算できる単純な系列にする）。
