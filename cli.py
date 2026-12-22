"""Command line interface for searching and refreshing the local stock master."""

import argparse
from pathlib import Path
import sys

import pandas as pd

sys.path.insert(0, str(Path(__file__).parent / "src"))

from stock_search.fetch import refresh
from stock_search.search import load_stocks, search
from stock_search.screen import screen_run
from stock_search.backtest import backtest_run

DEFAULT_DATA = Path(__file__).parent / "data" / "listed_stocks.csv"


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="JPX上場銘柄マスタを検索します")
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA, help="銘柄CSVのパス")
    parser.add_argument("--code", help="銘柄コード（前方一致）")
    parser.add_argument("--name", help="銘柄名（部分一致）")
    parser.add_argument("--market", help="市場・商品区分（部分一致）")
    parser.add_argument("--sector", dest="sector33", help="33業種区分（部分一致）")
    parser.add_argument("--sector17", help="17業種区分（部分一致）")
    parser.add_argument("--scale", help="規模区分（部分一致）")
    parser.add_argument("--limit", type=int, help="最大表示件数")
    parser.add_argument("--csv", action="store_true", help="CSV形式で標準出力")
    return parser


def main(argv: list[str] | None = None) -> int:
    args_list = list(sys.argv[1:] if argv is None else argv)
    if args_list and args_list[0] == "screen":
        return _screen_main(args_list[1:])
    if args_list and args_list[0] == "backtest":
        return _backtest_main(args_list[1:])
    refresh_mode = bool(args_list and args_list[0] == "refresh")
    if refresh_mode:
        args_list.pop(0)
    args = _parser().parse_args(args_list)
    try:
        if refresh_mode:
            dataframe = refresh(args.data)
            print(f"更新完了: {len(dataframe)} 銘柄 -> {args.data}")
            return 0
        dataframe = search(
            load_stocks(args.data),
            code=args.code,
            name=args.name,
            market=args.market,
            sector33=args.sector33,
            sector17=args.sector17,
            scale=args.scale,
            limit=args.limit,
        )
        if args.csv:
            sys.stdout.write(dataframe.to_csv(index=False))
        else:
            print(dataframe.to_string(index=False))
            print(f"\n{len(dataframe)} 件")
        return 0
    except Exception as exc:
        print(f"エラー: {exc}", file=sys.stderr)
        return 1


def _screen_main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="グリッド向き候補をスクリーニングします")
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA)
    parser.add_argument("--codes", help="対象コードをカンマ区切りで指定")
    parser.add_argument("--market")
    parser.add_argument("--sector", dest="sector33")
    parser.add_argument("--sector17")
    parser.add_argument("--scale")
    parser.add_argument("--limit", type=int, default=100)
    parser.add_argument("--period", default="1y")
    parser.add_argument("--sort", default="grid_score")
    parser.add_argument("--cache-dir", type=Path, default=Path("data/prices"))
    parser.add_argument("--refresh-prices", action="store_true")
    parser.add_argument("--csv", action="store_true")
    try:
        args = parser.parse_args(argv)
        if args.limit < 0:
            raise ValueError("limit は0以上で指定してください")
        master = pd.DataFrame()
        codes = [code.strip() for code in args.codes.split(",") if code.strip()] if args.codes else None
        if codes is None:
            master = load_stocks(args.data)
            master = search(
                master, market=args.market, sector33=args.sector33,
                sector17=args.sector17, scale=args.scale, limit=args.limit,
            )
        result = screen_run(
            master, codes=codes, period=args.period, sort=args.sort,
            limit=args.limit, cache_dir=str(args.cache_dir), force=args.refresh_prices,
        )
        if args.csv:
            sys.stdout.write(result.to_csv(index=False))
        else:
            print(result.to_string(index=False))
            print(f"\n{len(result)} 件")
        print("注記: grid_score は候補スコアであり、勝敗の断定ではありません。", file=sys.stderr)
        skipped = result.attrs.get("skipped", {})
        if skipped:
            print(f"取得スキップ: {len(skipped)} 件", file=sys.stderr)
            for code, reason in skipped.items():
                print(f"  {code}: {reason}", file=sys.stderr)
        return 0
    except Exception as exc:
        print(f"エラー: {exc}", file=sys.stderr)
        return 1


def _backtest_main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="グリッド実バックテスト（終値または日中OHLC）")
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA)
    parser.add_argument("--codes")
    parser.add_argument("--market")
    parser.add_argument("--sector", dest="sector33")
    parser.add_argument("--sector17")
    parser.add_argument("--scale")
    parser.add_argument("--limit", type=int, default=50)
    parser.add_argument("--period", default="1y")
    parser.add_argument("--capital", type=float, default=1_000_000)
    parser.add_argument("--slots", type=int, default=5)
    parser.add_argument("--step", type=float, default=0.05)
    parser.add_argument("--take", type=float, default=0.05)
    parser.add_argument("--cost", type=float, default=0.0005)
    parser.add_argument("--stop-loss", type=float)
    parser.add_argument("--intraday", action="store_true", help="日中OHLC約定（楽観・安値→高値）で実行")
    parser.add_argument("--detail", metavar="CODE")
    parser.add_argument("--cache-dir", type=Path, default=Path("data/prices"))
    parser.add_argument("--refresh-prices", action="store_true")
    parser.add_argument("--csv", action="store_true")
    try:
        args = parser.parse_args(argv)
        if args.limit < 0:
            raise ValueError("limit は0以上で指定してください")
        codes = [item.strip() for item in args.codes.split(",") if item.strip()] if args.codes else None
        if args.detail:
            codes = [args.detail]
        master = load_stocks(args.data) if codes is None or args.data.exists() else pd.DataFrame()
        result = backtest_run(
            master, codes=codes, market=args.market, sector33=args.sector33,
            sector17=args.sector17, scale=args.scale, period=args.period,
            limit=args.limit, cache_dir=str(args.cache_dir), force=args.refresh_prices,
            intraday=args.intraday,
            capital=args.capital, slots=args.slots, step_down=args.step,
            take_up=args.take, cost=args.cost, stop_loss=args.stop_loss,
        )
        if args.csv:
            sys.stdout.write(result.to_csv(index=False))
        else:
            print(result.to_string(index=False))
        if args.detail and not result.empty:
            row = result.iloc[0]
            print("\n詳細:")
            for column in result.columns[2:]:
                print(f"{column}: {row[column]}")
        print("注記: ガチホ比較を併記しています。過去の結果は将来の利益を保証するものではありません。", file=sys.stderr)
        if args.intraday:
            print("注記: 日中約定は楽観（安値→高値）のベストシナリオです。", file=sys.stderr)
        skipped = result.attrs.get("skipped", {})
        if skipped:
            print(f"取得スキップ: {len(skipped)} 件", file=sys.stderr)
            for code, reason in skipped.items():
                print(f"  {code}: {reason}", file=sys.stderr)
        return 0
    except Exception as exc:
        print(f"エラー: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
