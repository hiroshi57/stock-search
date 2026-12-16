from cli import main


def test_cli_name_search_outputs_code(capsys):
    rc = main(["--data", "tests/fixtures/sample_stocks.csv", "--name", "電", "--csv"])
    out = capsys.readouterr().out
    assert rc == 0
    assert "コード" in out


def test_cli_table_search_outputs_matching_name(capsys):
    rc = main(["--data", "tests/fixtures/sample_stocks.csv", "--code", "1301"])
    out = capsys.readouterr().out
    assert rc == 0
    assert "1301" in out
