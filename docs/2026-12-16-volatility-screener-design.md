# 設計書: グリッド向きボラティリティ・スクリーナー（B / B-2）

- **作成日**: 2026-12-16
- **リポジトリ**: hiroshi57/stock-search
- **前提**: A（銘柄マスタ検索）完成・push済み。本BはAの上に積む。
- **ステータス**: ドラフト（承認待ち）

---

## 1. 意図（なぜ作るか）

note記事の肝は「**よく荒れる銘柄でも“横ばい”なら5%往復グリッドが効くが、“右肩上がり”だと利益にフタ・含み損を満額抱えて負ける**」。
Bは、Aで絞った銘柄の価格データから「**グリッドbotが効く荒れ方か**」を数値化してランキングし、**候補を発見する**ツール。

ユーザー選択: **B-2 = グリッド向き指標**（単純ボラではなく、スイング頻度×方向感の小ささで測る）。

重要な位置づけ: **Bは候補発見まで**。実際の勝ち負けの断定は、5%/5%往復を実際に回す**将来のC（バックテスト）**が行う。Bはそのための足切り・優先度付け。

---

## 2. ゴール / 非ゴール / アンチゴール

### ゴール
- 対象銘柄集合（Aの検索結果、または `--codes` 指定）の日次価格を取得・キャッシュする。
- 各銘柄について次を算出:
  - `daily_vol_annual`: 日次リターン標準偏差 × √252（年率ボラ, %）
  - `swing5`: `|日次リターン| ≥ 5%` の日数（グリッド発火頻度の代理）＋ `up5`/`down5` 内訳
  - `period_return`: 期間騰落率（末/初 − 1, %）＝方向感
  - `max_dd`: 期間最大ドローダウン（%）
  - `grid_score`: 記事ロジックを見える化したヒューリスティック（下記定義）。ランキングの既定キー。
  - `category`: 「ATM向き（高スイング×横ばい）」「罠候補（高スイング×上昇）」「低頻度」に分類
- CLI `screen` と Streamlit で、ランキング表示・CSV出力。
- 各タスクに `## 検算`（pytest・ネット非依存）。

### 非ゴール
- **実バックテスト**（5%/5%往復の損益シミュレーション）＝将来C。Bはやらない。
- 分足・ティック・リアルタイム・板情報。
- 全4,450銘柄の既定一括取得（レート制限・時間のため絞った集合が既定）。

### アンチゴール
- `grid_score` を「勝てる保証」と誤認させる表現。→ 候補スコアであり断定でないと明記・UIにも注記。
- 単純ボラだけで並べてトレンド銘柄を「向いてる」と誤判定すること（B-1を採らない理由）。

---

## 3. 指標の定義（中核）

日次調整後終値の系列から、各銘柄で算出する。

- `ret_t = close_t / close_{t-1} − 1`
- `daily_vol_annual = stdev(ret) × sqrt(252)`（%表示）
- `swing5 = count(|ret_t| ≥ 0.05)`、`up5 = count(ret_t ≥ 0.05)`、`down5 = count(ret_t ≤ −0.05)`
- `period_return = close_last / close_first − 1`（%表示）
- `max_dd`: 期間中の最大ドローダウン（累積高値からの最大下落率, %）
- `grid_score`（ヒューリスティック・透明な定義）:
  `grid_score = swing5 × max(0, 1 − |period_return| / T)`、既定 `T = 1.0`（=期間騰落±100%で減点0）。
  → **よく揺れる（swing5大）ほど加点、方向感が強い（|period_return|大）ほど減点**。記事の「横ばい高ボラが理想／トレンドは罠」を反映。
- `category`（既定しきい・調整可）:
  - swing5 が中央値以上 **かつ** `|period_return| ≤ 20%` → 「ATM向き」
  - swing5 が中央値以上 **かつ** `period_return > 20%` → 「罠候補（上昇）」
  - それ以外 → 「低頻度 / その他」

ランキング: `grid_score` 降順（既定）。`--sort swing5|vol|period_return` で変更可。raw指標も必ず併記（スコアだけで判断させない）。

---

## 4. データ源（how・私の決定）

- **yfinance**、ticker = `f"{code}.T"`（例 `6857.T`）。期間既定 **1年**（`--period 1y` / `--months N` / 日付指定で変更可）。
- 英数字コード（例 `285A`）は yfinance で取得できない可能性 → **取得失敗は理由付きでスキップ**し、一覧に「取得不可」を残す（落とさない）。実装時に J-Quants / stooq 等の代替を検討（builder判断）。
- **キャッシュ**: `data/prices/<code>.csv` に保存。再実行時は再取得しない。`--refresh-prices` で強制再取得。`data/` は gitignore 済み。
- レート制限配慮: 既定は絞った集合のみ（`--limit` 既定100）。全件取得は明示オプション時のみ。
- 取得失敗時は黙って進めず、原因・影響・対応案の3点で報告（Aと同規約）。

---

## 5. 作り方（決めたhow）

### 構成（Aに追加）
```
src/stock_search/
  prices.py      # fetch_prices(codes, period, cache_dir, force) -> dict[code]->DataFrame（ネット層・薄い）
  screen.py      # compute_metrics(prices_by_code) -> DataFrame / screen(...) -> ranked DataFrame（純粋ロジック・テスト対象）
cli.py           # `screen` サブコマンドを追加
streamlit_app.py # 「グリッド向き」タブ/列を追加
tests/
  test_screen.py          # 合成価格フィクスチャで指標・分類・スコアを検算（ネット非依存）
  fixtures/sample_prices.csv  # 既知のswing5/period_return/volを持つ合成系列
```

### CLI
- `python cli.py screen --market プライム --limit 100 --period 1y` … Aの絞り込みで対象決定→取得→算出→ランキング表
- `python cli.py screen --codes 6857,5803,285A --period 6mo`
- `--csv` でCSV出力、`--sort`、`--refresh-prices`

### Streamlit
- 既存の検索・絞り込みUIに「グリッド向き分析」タブを追加。現在の絞り込み結果に対し `screen` 実行（**取得に時間がかかる旨と件数上限を明示**）。`grid_score`・`swing5`・`period_return`・`category` 列と、ソート・CSVダウンロード。

### 検算（pytest・ネット非依存）
- `compute_metrics`: 合成系列で `swing5`・`up5`/`down5`・`period_return`・`daily_vol_annual`・`max_dd`・`grid_score` が定義どおり。
- `category` 分類の境界（横ばい/上昇）。
- 欠損・1点データ・空集合のハンドリング。
- `prices.fetch_prices` はネット層のため単体テスト対象外（キャッシュ読取のみ軽く確認可）。

### 依存追加
- `yfinance`（＋その依存）。`requirements.txt` に固定。

---

## 6. 検討した作り方（Approaches）

- **B-1 単純ボラ**（却下）: トレンドを見ず、キオクシアのような上昇トレンドを「向いてる」と誤判定＝記事の罠。
- **B-2 グリッド向き指標**（採用）: スイング頻度×方向感の小ささ。記事の教訓を直接反映し、候補と罠を見分けられる。
- **C 実バックテストで直接ランキング**（将来）: 最も正確だが重く、Bの非ゴール。Bで候補を絞ってからCに渡す二段構え。

---

## 7. builderに委ねる点

- `period` 既定・`category` しきい（横ばい/上昇の20%境界）・`grid_score` の減点基準 `T` の最終値（既定案は置く、調整可に）。
- yfinance で取れない英数字コードの代替手段（J-Quants/stooq 等）。
- キャッシュ形式（csv/parquet）。
- Streamlit の見せ方詳細（タブ構成・列順・取得進捗表示）。
