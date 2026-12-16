# 日本株 銘柄マスタ検索

JPX の東証上場銘柄一覧をローカル CSV に保存し、銘柄コード・銘柄名・市場・業種・規模で検索する CLI / Streamlit ツールです。株価データやバックテストは扱いません。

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
```

通常出力は全列を表示する表、`--csv` はヘッダー付き UTF-8 CSV を標準出力へ出します。`--data path\to\file.csv` で読込 CSV を指定できます。

## Streamlit

```powershell
streamlit run streamlit_app.py
```

コードまたは銘柄名で検索し、市場・33業種・規模区分を複数選択で絞り込めます。結果は画面表示と CSV ダウンロードに対応します。

## 検算

```powershell
$env:PYTHONPATH = "src;."
python -m pytest -v
```

検索・取得テストは `tests/fixtures/` 内の実データ由来フィクスチャを使用し、テスト時のネット接続は不要です。
