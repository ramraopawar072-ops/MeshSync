from pathlib import Path
from streamlit.testing.v1 import AppTest


def test_dashboard_controls(tmp_path, monkeypatch):
    script = Path(__file__).resolve().parents[1] / "app/dashboard/ui.py"
    monkeypatch.chdir(tmp_path)
    app = AppTest.from_file(str(script), default_timeout=30).run()
    assert not app.exception

    def click(label):
        next(b for b in app.button if b.label == label).click().run()
        assert not app.exception

    click("Add 1 step")
    assert app.metric[1].value == "10"
    click("Split network")
    assert any("Network disconnected" in w.value for w in app.warning)
    click("Take node offline")
    assert app.metric[0].value == "9 / 10"
    click("Recover node")
    click("Reconnect network")
    click("Synchronize")
    assert any("Fully synchronized" in s.value for s in app.success)
    click("Run guided demo")
    assert app.metric[2].value == "100%"
    assert app.metric[1].value == "85"
    assert any("Fully synchronized" in s.value for s in app.success)
    click("Reset experiment")
    assert app.metric[1].value == "0"
