from pathlib import Path

from stock_search.fetch import clean, read_xls


FIXTURE = Path(__file__).parent / "fixtures" / "sample_data_j.xls"


def test_clean_produces_canonical_columns_and_string_code():
    raw = read_xls(FIXTURE)
    df = clean(raw)
    assert list(df.columns)[:9] == [
        "コード", "銘柄名", "市場・商品区分", "33業種コード", "33業種区分",
        "17業種コード", "17業種区分", "規模コード", "規模区分",
    ]
    assert df["コード"].map(type).eq(str).all()
    assert len(df) == 40
