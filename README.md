# 日本株 銘柄マスタ検索

JPX の東証上場銘柄一覧をローカル CSV に保存し、銘柄コード・銘柄名・市場・業種・規模で検索する CLI / Streamlit ツールです。日次価格からグリッド向き候補をスコア化するスクリーナーと、終値ベースの実バックテストを利用できます。

## セットアップ

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

## データ更新

```powershell
python cli.py refresh
```

JPX から取得した最新データは `data/listed_stocks.csv` に保存されます。更新後は CSV を使ってオフライン検索できます。

## CLI

```powershell
python cli.py --name キオクシア
python cli.py --code 130
python cli.py --market プライム --sector 電気機器 --limit 50
python cli.py --scale "TOPIX Core30" --csv
python cli.py screen --codes 6857,5803,285A --period 1y --limit 100
python cli.py screen --market プライム --limit 20 --period 1y
python cli.py screen --codes 6857 --cache-dir tests/fixtures/prices_cache --csv
python cli.py backtest --codes 6857 --cache-dir tests/fixtures/prices_cache --csv
python cli.py backtest --intraday --codes 6857 --cache-dir tests/fixtures/prices_cache_ohlc --csv
python cli.py backtest --market プライム --limit 20 --period 1y
python cli.py backtest --codes 6857 --detail 6857 --stop-loss 0.20
```

通常出力は全列を表示する表、`--csv` はヘッダー付き UTF-8 CSV を標準出力へ出します。`--data path\to\file.csv` で読込 CSV を指定できます。

`screen` は A の検索条件または `--codes` で対象を指定し、yfinance の `CODE.T` の日次価格から指標を計算します。価格は `data/prices/<コード>.csv` にキャッシュされ、`--refresh-prices` で再取得します。既定期間は1年、対象上限は100銘柄です。`--sort grid_score|swing5|vol|period_return` で並び順を変更できます。英数字コードも文字列のまま渡し、価格取得できない場合は理由付きでスキップします。

`grid_score` はスイング頻度と期間騰落率から算出する候補スコアであり、勝敗の断定ではありません。利益や損失の検証には別途バックテストが必要です。

`backtest` は日次の調整後終値で「下落時に買い増し・上昇時に利確」をシミュレーションし、ガチホ（初日に全額購入）との最終残高・決済勝敗・含み損・最大ドローダウンを比較します。既定は資金100万円、5枠、5%買い増し/利確、片道コスト0.05%、損切りなしです。`--step`、`--take`、`--capital`、`--slots`、`--cost`、`--stop-loss` で変更できます。結果は過去データ上の比較であり、将来の利益を保証するものではありません。税・配当・日中の高値安値による約定は含みません。

`--intraday` を付けると調整後OHLCの日足で水準到達を判定します。日中の順序は楽観（安値→高値）と仮定し、同日に買って利確するケースも含むベストシナリオです。OHLCがないキャッシュは再取得され、取得できない銘柄はスキップします。最大ドローダウンとガチホ比較は終値ベースです。

## Streamlit

```powershell
streamlit run streamlit_app.py
```

コードまたは銘柄名で検索し、市場・33業種・規模区分を複数選択で絞り込めます。「グリッド向き分析」タブから候補分析、「バックテスト」タブから現在の検索結果または指定コードのガチホ比較を実行できます。バックテストでは終値版と日中（楽観・安値→高値）版を切り替えられます。価格取得には時間がかかる場合があります。結果は画面表示と CSV ダウンロードに対応します。

## 検算

```powershell
$env:PYTHONPATH = "src;."
python -m pytest -v
```

検索・取得テストは `tests/fixtures/` 内の実データ由来フィクスチャを使用し、テスト時のネット接続は不要です。

## ダッシュボード（単一HTML・相場ボード）

検索(A)・スクリーナー(B)・バックテスト(C)の結果を1枚にまとめた、外部依存ゼロの単一HTMLダッシュボード。
「勝率100%でもガチホに負ける」構造を一望できる（終値ベース・スナップショット）。

```powershell
# 1) 実データを生成（JPXマスタ + yfinanceから算出。--universe で Core30+Large70+記事銘柄 約100社）
python scripts/gen_dashboard_data.py --universe --out dashboard_data.json --period 1y
# 2) 単一HTMLに結合
python scripts/build_dashboard.py
# 3) dashboard.html をブラウザで開くだけ（サーバ不要）
```

- `scripts/gen_dashboard_data.py` … 銘柄ごとの指標・バックテスト・資産曲線を計算し JSON 出力（`## 検算`つき）
- `scripts/dashboard_template.html` … デザイン本体（`docs/DESIGN.md` の様式=相場ボードに準拠）
- `scripts/build_dashboard.py` … テンプレ + データ → `dashboard.html`
- 注記: 終値ベースの簡易検証。税・配当・スリッページ未考慮。投資助言ではありません。
