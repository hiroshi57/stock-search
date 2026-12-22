"""Close-based grid and buy-and-hold backtest calculations."""

import pandas as pd

from stock_search.prices import fetch_prices


def _valid_close(close: pd.Series) -> list[float]:
    values = pd.to_numeric(pd.Series(close), errors="coerce").dropna()
    return [float(value) for value in values if value > 0]


def simulate_grid(
    close: pd.Series,
    *,
    capital: float = 1_000_000,
    slots: int = 5,
    step_down: float = 0.05,
    take_up: float = 0.05,
    cost: float = 0.0005,
    stop_loss: float | None = None,
) -> dict:
    prices = _valid_close(close)
    if capital <= 0 or slots <= 0:
        raise ValueError("capital と slots は正の値で指定してください")
    unit = capital / slots
    cash = float(capital)
    open_positions: list[dict[str, float]] = []
    last_buy_price = None
    realized_pnl = 0.0
    wins = losses = 0
    peak = float(capital)
    max_dd = 0.0

    def buy(price: float) -> None:
        nonlocal cash, last_buy_price
        fee = unit * cost
        open_positions.append({"buy_price": price, "shares": unit / price, "buy_fee": fee})
        cash -= unit + fee
        last_buy_price = price

    if prices:
        buy(prices[0])
        equity = cash + sum(item["shares"] * prices[0] for item in open_positions)
        peak = max(peak, equity)
        max_dd = min(max_dd, equity / peak - 1)
        for price in prices[1:]:
            remaining = []
            for position in open_positions:
                take = price >= position["buy_price"] * (1 + take_up)
                stop = stop_loss is not None and price <= position["buy_price"] * (1 - stop_loss)
                if take or stop:
                    gross = position["shares"] * price
                    cash += gross - gross * cost
                    realized_pnl += gross - gross * cost - (unit + position["buy_fee"])
                    if take:
                        wins += 1
                    else:
                        losses += 1
                else:
                    remaining.append(position)
            open_positions = remaining
            if not open_positions:
                buy(price)
            elif len(open_positions) < slots and price <= last_buy_price * (1 - step_down):
                buy(price)
            equity = cash + sum(item["shares"] * price for item in open_positions)
            peak = max(peak, equity)
            max_dd = min(max_dd, equity / peak - 1)

    last_price = prices[-1] if prices else 0.0
    open_value = sum(item["shares"] * last_price for item in open_positions)
    unrealized = sum(item["shares"] * last_price - (unit + item["buy_fee"]) for item in open_positions)
    return {
        "final_balance": cash + open_value,
        "realized_pnl": realized_pnl,
        "unrealized": unrealized,
        "wins": wins,
        "losses": losses,
        "max_dd": max_dd,
        "open_slots": len(open_positions),
    }


def simulate_grid_intraday(
    ohlc: pd.DataFrame,
    *,
    capital: float = 1_000_000,
    slots: int = 5,
    step_down: float = 0.05,
    take_up: float = 0.05,
    cost: float = 0.0005,
    stop_loss: float | None = None,
) -> dict:
    """Simulate daily OHLC touches in the optimistic low-then-high order."""
    if capital <= 0 or slots <= 0:
        raise ValueError("capital と slots は正の値で指定してください")
    required = ["open", "high", "low", "close"]
    if not set(required).issubset(ohlc.columns):
        raise ValueError("OHLC 列 (open/high/low/close) が必要です")
    values = ohlc[required].apply(pd.to_numeric, errors="coerce")
    values = values.dropna()
    values = values[(values > 0).all(axis=1)]
    rows = values.to_dict("records")
    unit = capital / slots
    cash = float(capital)
    positions: list[dict[str, float]] = []
    last_buy_price = None
    realized_pnl = 0.0
    wins = losses = 0
    peak = float(capital)
    max_dd = 0.0

    def buy(price: float) -> None:
        nonlocal cash, last_buy_price
        fee = unit * cost
        positions.append({"buy_price": price, "shares": unit / price, "buy_fee": fee})
        cash -= unit + fee
        last_buy_price = price

    def sell(position: dict[str, float], price: float, *, won: bool) -> None:
        nonlocal cash, realized_pnl, wins, losses
        gross = position["shares"] * price
        cash += gross - gross * cost
        realized_pnl += gross - gross * cost - (unit + position["buy_fee"])
        if won:
            wins += 1
        else:
            losses += 1

    if rows:
        buy(float(rows[0]["close"]))
        first_close = float(rows[0]["close"])
        first_equity = cash + sum(position["shares"] * first_close for position in positions)
        peak = max(peak, first_equity)
        max_dd = min(max_dd, first_equity / peak - 1)
        for row in rows[1:]:
            low, high, close = float(row["low"]), float(row["high"]), float(row["close"])
            while len(positions) < slots:
                level = last_buy_price * (1 - step_down)
                if low > level:
                    break
                buy(level)
            remaining = []
            for position in positions:
                stop = stop_loss is not None and low <= position["buy_price"] * (1 - stop_loss)
                if stop:
                    sell(position, position["buy_price"] * (1 - stop_loss), won=False)
                else:
                    remaining.append(position)
            positions = remaining
            remaining = []
            for position in positions:
                target = position["buy_price"] * (1 + take_up)
                if high >= target:
                    sell(position, target, won=True)
                else:
                    remaining.append(position)
            positions = remaining
            if not positions:
                buy(close)
            equity = cash + sum(position["shares"] * close for position in positions)
            peak = max(peak, equity)
            max_dd = min(max_dd, equity / peak - 1)

    last_price = float(rows[-1]["close"]) if rows else 0.0
    open_value = sum(position["shares"] * last_price for position in positions)
    unrealized = sum(position["shares"] * last_price - (unit + position["buy_fee"]) for position in positions)
    return {
        "final_balance": cash + open_value,
        "realized_pnl": realized_pnl,
        "unrealized": unrealized,
        "wins": wins,
        "losses": losses,
        "max_dd": max_dd,
        "open_slots": len(positions),
    }


def simulate_buyhold(
    close: pd.Series, *, capital: float = 1_000_000, cost: float = 0.0005
) -> dict:
    prices = _valid_close(close)
    if capital <= 0:
        raise ValueError("capital は正の値で指定してください")
    if not prices:
        return {"final_balance": float(capital), "max_dd": 0.0}
    shares = capital / prices[0]
    fee = capital * cost
    equity = [shares * price for price in prices]
    peak = float(capital)
    max_dd = 0.0
    for value in equity:
        peak = max(peak, value)
        max_dd = min(max_dd, value / peak - 1)
    return {"final_balance": equity[-1] - fee, "max_dd": max_dd}


BACKTEST_COLUMNS = [
    "code", "name", "grid_final", "bh_final", "wins", "losses",
    "realized_pnl", "unrealized", "grid_max_dd", "bh_max_dd", "grid_vs_bh",
]


def backtest_run(
    df_master: pd.DataFrame,
    *,
    codes: list[str] | None = None,
    period: str = "1y",
    limit: int = 50,
    cache_dir: str = "data/prices",
    force: bool = False,
    intraday: bool = False,
    **params,
) -> pd.DataFrame:
    from stock_search.search import search

    market = params.pop("market", None)
    sector33 = params.pop("sector33", None)
    sector17 = params.pop("sector17", None)
    scale = params.pop("scale", None)
    if codes is None:
        selected = search(
            df_master,
            market=market,
            sector33=sector33,
            sector17=sector17,
            scale=scale,
            limit=limit,
        )
        requested = selected["コード"].astype(str).tolist() if "コード" in selected else []
        names = dict(zip(selected.get("コード", []), selected.get("銘柄名", [])))
    else:
        requested = [str(code).strip() for code in codes if str(code).strip()][:limit]
        names = {}
        if not df_master.empty and "コード" in df_master and "銘柄名" in df_master:
            names = dict(zip(df_master["コード"].astype(str), df_master["銘柄名"]))
    prices, skipped = fetch_prices(
        requested, period=period, cache_dir=cache_dir, force=force, need_ohlc=intraday
    )
    rows = []
    for code in requested:
        if code not in prices:
            continue
        frame = prices[code]
        if "close" not in frame:
            skipped[code] = "close 列がありません"
            continue
        if intraday and not {"open", "high", "low", "close"}.issubset(frame.columns):
            skipped[code] = "OHLC 列が不足しています"
            continue
        grid = simulate_grid_intraday(frame, **params) if intraday else simulate_grid(frame["close"], **params)
        bh = simulate_buyhold(frame["close"], capital=params.get("capital", 1_000_000), cost=params.get("cost", 0.0005))
        rows.append({
            "code": str(code), "name": names.get(code, ""),
            "grid_final": grid["final_balance"], "bh_final": bh["final_balance"],
            "wins": grid["wins"], "losses": grid["losses"],
            "realized_pnl": grid["realized_pnl"], "unrealized": grid["unrealized"],
            "grid_max_dd": grid["max_dd"], "bh_max_dd": bh["max_dd"],
            "grid_vs_bh": grid["final_balance"] - bh["final_balance"],
        })
    result = pd.DataFrame(rows, columns=BACKTEST_COLUMNS)
    if rows:
        average = {column: ("AVERAGE" if column == "code" else "" if column == "name" else result[column].mean()) for column in BACKTEST_COLUMNS}
        result = pd.concat([result, pd.DataFrame([average])], ignore_index=True)
    result.attrs["skipped"] = skipped
    return result
