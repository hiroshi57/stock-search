from pathlib import Path

import pytest

from stock_search.search import load_stocks, search


FIXTURE = Path(__file__).parent / "fixtures" / "sample_stocks.csv"
DF = load_stocks(FIXTURE)


def test_search_by_name_substring():
    assert search(DF, name="電")["銘柄名"].str.contains("電", na=False).all()


def test_search_code_prefix_keeps_alnum_string():
    assert "130A" in set(search(DF, code="130")["コード"])


def test_search_and_combines_market_and_sector():
    result = search(DF, market="プライム", sector33="電気機器")
    assert result["市場・商品区分"].str.contains("プライム", na=False).all()
    assert result["33業種区分"].str.contains("電気機器", na=False).all()


def test_no_match_returns_empty_not_error():
    assert len(search(DF, name="該当なし銘柄XYZ")) == 0


def test_no_args_returns_all_or_limit():
    assert len(search(DF)) == len(DF)
    assert len(search(DF, limit=3)) == 3


def test_load_missing_csv_hints_refresh():
    with pytest.raises(FileNotFoundError, match="refresh"):
        load_stocks(FIXTURE.parent / "does_not_exist.csv")


def test_filter_by_sector17_and_scale():
    row = DF.iloc[0]
    assert len(search(DF, sector17=str(row["17業種区分"]))) > 0
    assert len(search(DF, scale=str(row["規模区分"]))) > 0
