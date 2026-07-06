"""State persistence round-trip. No hardware needed."""
import json

from iteglow import state


def test_save_and_load_roundtrip(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path))
    params = {"mode": "wave", "color": [0, 255, 204], "colors": None,
              "brightness": 80, "speed": 4, "direction": 1}
    state.save("lightbar", params)
    state.save("keyboard", {"mode": "off"})

    path = state.user_state_path()
    assert path.startswith(str(tmp_path))
    data = state.load(path)
    assert data["lightbar"] == params
    assert data["keyboard"] == {"mode": "off"}
    # file is valid, human-readable JSON
    assert json.loads(open(path).read()) == data


def test_load_missing_or_corrupt(tmp_path):
    assert state.load(str(tmp_path / "nope.json")) == {}
    bad = tmp_path / "bad.json"
    bad.write_text("{not json")
    assert state.load(str(bad)) == {}
