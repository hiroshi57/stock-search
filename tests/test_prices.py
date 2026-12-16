from stock_search.prices import cache_path, fetch_prices, load_cached


def test_cache_path_and_load():
    path = cache_path("6857", "tests/fixtures/prices_cache")
    assert path.name == "6857.csv"
    frame = load_cached("6857", "tests/fixtures/prices_cache")
    assert frame is not None and "close" in frame.columns


def test_fetch_uses_cache_without_network():
    got, skipped = fetch_prices(
        ["6857"], cache_dir="tests/fixtures/prices_cache", force=False
    )
    assert "6857" in got
    assert skipped == {}
