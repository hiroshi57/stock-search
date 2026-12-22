from cli import main


def test_cli_backtest_outputs_comparison(capsys):
    rc = main([
        "backtest", "--codes", "6857", "--cache-dir",
        "tests/fixtures/prices_cache", "--csv",
    ])
    out = capsys.readouterr().out
    assert rc == 0 and "grid_final" in out and "AVERAGE" in out
from cli import main


def test_cli_backtest_intraday_outputs_comparison(capsys):
    rc = main([
        "backtest", "--intraday", "--codes", "6857", "--cache-dir",
        "tests/fixtures/prices_cache_ohlc", "--csv",
    ])
    out = capsys.readouterr().out
    assert rc == 0 and "grid_final" in out and "AVERAGE" in out
