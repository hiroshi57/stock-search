"""ダッシュボード用の実データを生成する。

銘柄マスタ・価格キャッシュ(yfinance)から、各銘柄の
- スクリーナー指標(B): daily_vol / swing5 / period_return / grid_score / category
- バックテスト(C 終値ベース): grid_final / bh_final / 勝敗 / 実現益 / 含み損 / 最大DD
- 資産曲線(grid / buy&hold)
を計算し、単一HTMLに埋め込む JSON を書き出す。

使い方:
    python scripts/gen_dashboard_data.py --out dashboard_data.json --period 1y

注意: これは「スナップショット生成器」。市場データは日々変わるため、生成日を meta に残す。
"""

from __future__ import annotations

import argparse
import json
from datetime import date
from pathlib import Path

import pandas as pd

from stock_search.search import load_stocks
from stock_search.prices import fetch_prices
from stock_search.screen import metrics_for_series, grid_score, classify
from stock_search.backtest import simulate_grid, simulate_buyhold

# 記事銘柄＋カテゴリが散らばるように選んだ母集団
DEFAULT_CODES = [
    "285A",  # キオクシア（高ボラ・暴騰＝罠）
    "6857",  # アドバンテスト（上昇）
    "6920",  # レーザーテック（高ボラ）
    "9984",  # ソフトバンクG（横ばい気味）
    "5803",  # フジクラ
    "7974",  # 任天堂
    "7203",  # トヨタ（低ボラ）
    "8306",  # 三菱UFJ
    "9432",  # NTT（ディフェンシブ）
    "9433",  # KDDI
    "8267",  # イオン
    "6758",  # ソニーG
]


def _grid_equity_curve(
    close: pd.Series,
    *,
    capital=1_000_000,
    slots=5,
    step_down=0.05,
    take_up=0.05,
    cost=0.0005,
) -> list[float]:
    """simulate_grid と同じ規則で、日次エクイティ(cash+保有時価)の系列を返す。"""
    prices = [float(v) for v in pd.to_numeric(close, errors="coerce").dropna() if v > 0]
    unit = capital / slots
    cash = float(capital)
    positions: list[dict] = []
    last_buy = None
    curve: list[float] = []

    def buy(price):
        nonlocal cash, last_buy
        positions.append({"buy_price": price, "shares": unit / price})
        cash -= unit + unit * cost
        last_buy = price

    if not prices:
        return []
    buy(prices[0])
    curve.append(cash + sum(p["shares"] * prices[0] for p in positions))
    for price in prices[1:]:
        remaining = []
        for pos in positions:
            if price >= pos["buy_price"] * (1 + take_up):
                gross = pos["shares"] * price
                cash += gross - gross * cost
            else:
                remaining.append(pos)
        positions = remaining
        if not positions:
            buy(price)
        elif len(positions) < slots and price <= last_buy * (1 - step_down):
            buy(price)
        curve.append(cash + sum(p["shares"] * price for p in positions))
    return curve


def _bh_equity_curve(
    close: pd.Series, *, capital=1_000_000, cost=0.0005
) -> list[float]:
    prices = [float(v) for v in pd.to_numeric(close, errors="coerce").dropna() if v > 0]
    if not prices:
        return []
    shares = capital / prices[0]
    return [shares * p for p in prices]


def _downsample(seq: list, n: int = 90) -> list:
    if len(seq) <= n:
        return seq
    step = len(seq) / n
    return [seq[min(int(i * step), len(seq) - 1)] for i in range(n)]


def build(codes: list[str], period: str, master_path: str) -> dict:
    master = load_stocks(master_path)
    names = dict(zip(master["コード"].astype(str), master["銘柄名"]))
    markets = dict(zip(master["コード"].astype(str), master["市場・商品区分"]))
    sectors = dict(zip(master["コード"].astype(str), master["33業種区分"]))

    prices, skipped = fetch_prices(codes, period=period, cache_dir="data/prices")
    swing5_all = []
    rows = []
    for code in codes:
        if code not in prices:
            continue
        close = prices[code]["close"]
        dates = prices[code].get("date")
        m = metrics_for_series(close)
        swing5_all.append(m["swing5"])
        grid = simulate_grid(close)
        bh = simulate_buyhold(close)
        g_curve = _grid_equity_curve(close)
        b_curve = _bh_equity_curve(close)
        # 検算: 曲線の末尾と simulate_grid/buyhold の最終残高が一致すること
        assert abs(g_curve[-1] - grid["final_balance"]) < 1.0, (
            f"{code} grid curve mismatch"
        )
        assert abs((b_curve[-1] - 1_000_000 * 0.0005) - bh["final_balance"]) < 1.0, (
            f"{code} bh curve mismatch"
        )
        date_list = (
            [str(d) for d in dates.tolist()]
            if dates is not None
            else list(range(len(close)))
        )
        rows.append(
            {
                "code": code,
                "name": names.get(code, code),
                "market": markets.get(code, ""),
                "sector": sectors.get(code, ""),
                "daily_vol": m["daily_vol_annual"],
                "swing5": m["swing5"],
                "period_return": m["period_return"],
                "grid_final": grid["final_balance"],
                "bh_final": bh["final_balance"],
                "grid_vs_bh": grid["final_balance"] - bh["final_balance"],
                "wins": grid["wins"],
                "losses": grid["losses"],
                "realized_pnl": grid["realized_pnl"],
                "unrealized": grid["unrealized"],
                "grid_max_dd": grid["max_dd"],
                "bh_max_dd": bh["max_dd"],
                "dates": _downsample(date_list),
                "grid_curve": _downsample([round(v) for v in g_curve]),
                "bh_curve": _downsample([round(v) for v in b_curve]),
            }
        )

    median_swing = pd.Series(swing5_all).median() if swing5_all else 0
    for r in rows:
        r["grid_score"] = round(grid_score(r["swing5"], r["period_return"]), 2)
        r["category"] = classify(r["swing5"], r["period_return"], median_swing)
        r["verdict"] = "勝ち" if r["grid_vs_bh"] >= 0 else "負け"

    avg = {}
    if rows:
        for key in [
            "grid_final",
            "bh_final",
            "grid_vs_bh",
            "wins",
            "losses",
            "realized_pnl",
            "unrealized",
            "grid_max_dd",
            "bh_max_dd",
            "period_return",
            "daily_vol",
        ]:
            avg[key] = sum(r[key] for r in rows) / len(rows)
        avg["win_count"] = sum(1 for r in rows if r["grid_vs_bh"] >= 0)
        avg["lose_count"] = sum(1 for r in rows if r["grid_vs_bh"] < 0)

    return {
        "meta": {
            "generated": date.today().isoformat(),
            "period": period,
            "capital": 1_000_000,
            "universe_count": len(rows),
            "skipped": skipped,
            "source": "JPX listed master + yfinance (adjusted close, close-based grid)",
        },
        "average": avg,
        "stocks": rows,
    }


# 記事で触れられた高ボラ/話題銘柄（母集団に必ず含める）
EXTRA_CODES = ["285A", "6920", "5803", "6146", "8267", "7011", "7012"]


def pick_universe(master_path: str, extras: list[str]) -> list[str]:
    """銘柄マスタから TOPIX Core30 + Large70（プライム）を選び、記事銘柄を足す。

    手入力のコード誤りを避けるため、母集団はマスタから機械的に選ぶ。
    """
    master = load_stocks(master_path)
    scale = master["規模区分"].astype(str)
    sel = master[
        scale.isin(["TOPIX Core30", "TOPIX Large70"])
        & master["市場・商品区分"].astype(str).str.contains("プライム", na=False)
    ]
    codes = sel["コード"].astype(str).tolist()
    for c in extras:
        if c not in codes:
            codes.append(c)
    return codes


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="dashboard_data.json")
    ap.add_argument("--period", default="1y")
    ap.add_argument("--data", default="data/listed_stocks.csv")
    ap.add_argument("--codes", default=",".join(DEFAULT_CODES))
    ap.add_argument(
        "--universe",
        action="store_true",
        help="TOPIX Core30+Large70（プライム）＋記事銘柄をマスタから選ぶ",
    )
    args = ap.parse_args()
    if args.universe:
        codes = pick_universe(args.data, EXTRA_CODES)
    else:
        codes = [c.strip() for c in args.codes.split(",") if c.strip()]
    payload = build(codes, args.period, args.data)
    Path(args.out).write_text(
        json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(
        f"wrote {args.out}: {payload['meta']['universe_count']} stocks, period={args.period}"
    )


if __name__ == "__main__":
    main()
