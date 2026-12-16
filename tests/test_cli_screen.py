from cli import main


def test_cli_screen_outputs_grid_score(capsys):
    rc = main([
        "screen", "--codes", "6857", "--cache-dir",
        "tests/fixtures/prices_cache", "--csv",
    ])
    captured = capsys.readouterr()
    assert rc == 0
    assert "grid_score" in captured.out
    assert "勝敗の断定ではありません" in captured.err


def test_cli_screen_all_failed_returns_empty_csv(capsys, tmp_path, monkeypatch):
    import stock_search.screen as screen

    monkeypatch.setattr(screen, "fetch_prices", lambda *args, **kwargs: ({}, {"285A": "no data"}))
    rc = main(["screen", "--codes", "285A", "--cache-dir", str(tmp_path), "--csv"])
    captured = capsys.readouterr()
    assert rc == 0
    assert "grid_score" in captured.out
    assert "285A" in captured.err
