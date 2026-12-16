# 日本株 銘柄マスタ検索

JPX の東証上場銘柄一覧をローカル CSV に保存し、銘柄コード・銘柄名・市場・業種・規模で検索する CLI / Streamlit ツールです。日次価格からグリッド向き候補をスコア化するスクリーナーも利用できます。実損益のバックテストは行いません。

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
```

通常出力は全列を表示する表、`--csv` はヘッダー付き UTF-8 CSV を標準出力へ出します。`--data path\to\file.csv` で読込 CSV を指定できます。

`screen` は A の検索条件または `--codes` で対象を指定し、yfinance の `CODE.T` の日次価格から指標を計算します。価格は `data/prices/<コード>.csv` にキャッシュされ、`--refresh-prices` で再取得します。既定期間は1年、対象上限は100銘柄です。`--sort grid_score|swing5|vol|period_return` で並び順を変更できます。英数字コードも文字列のまま渡し、価格取得できない場合は理由付きでスキップします。

`grid_score` はスイング頻度と期間騰落率から算出する候補スコアであり、勝敗の断定ではありません。利益や損失の検証には別途バックテストが必要です。

## Streamlit

```powershell
streamlit run streamlit_app.py
```

コードまたは銘柄名で検索し、市場・33業種・規模区分を複数選択で絞り込めます。「グリッド向き分析」タブから現在の検索結果を分析できます。価格取得には時間がかかる場合があります。結果は画面表示と CSV ダウンロードに対応します。

## 検算

```powershell
$env:PYTHONPATH = "src;."
python -m pytest -v
```

検索・取得テストは `tests/fixtures/` 内の実データ由来フィクスチャを使用し、テスト時のネット接続は不要です。
