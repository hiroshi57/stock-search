from pathlib import Path

from streamlit.testing.v1 import AppTest


def test_app_renders_table():
    app = Path(__file__).parents[1] / "streamlit_app.py"
    at = AppTest.from_file(app).run()
    assert not at.exception
    assert at.dataframe
    assert "グリッド向き分析" in [tab.label for tab in at.tabs]
    assert "バックテスト" in [tab.label for tab in at.tabs]
    assert "約定方式" in [radio.label for radio in at.radio]
