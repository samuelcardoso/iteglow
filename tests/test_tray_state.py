"""Exercise tray operations and boot/resume restoration with simulated HID."""
import os
from contextlib import nullcontext
from unittest.mock import Mock

import pytest

from iteglow import devices, effects, protocol, state, tray_state


PINNED = {
    "keyboard": {"mode": "solid", "color": [26, 95, 180], "brightness": 15},
    "lightbar": {"mode": "static", "color": [41, 170, 64], "brightness": 50},
}


@pytest.fixture
def hardware(tmp_path, monkeypatch):
    store = tmp_path / "system-tray"
    store.mkdir()
    monkeypatch.setattr(tray_state, "STORE", store)
    monkeypatch.setattr(state, "SYSTEM_STATE_PATH", str(tmp_path / "pinned.json"))
    monkeypatch.setenv("HOME", str(tmp_path / "desktop-user"))
    monkeypatch.delenv("XDG_STATE_HOME", raising=False)
    monkeypatch.setattr(os, "geteuid", lambda: 1000)
    state.write(state.SYSTEM_STATE_PATH, PINNED)

    recorder = Mock()
    labels = {led: label for led, _, label in devices.KNOWN}
    monkeypatch.setattr(devices, "HidLed", lambda led: nullcontext(getattr(recorder, labels[led])))
    return recorder


def expected_reports(label, profile):
    reports = effects.build(label, **profile)
    return protocol.lightbar_power_on() + reports if label == "lightbar" else reports


@pytest.mark.parametrize("off_label,on_label", [
    ("keyboard", "lightbar"),
    ("lightbar", "keyboard"),
])
def test_mixed_power_survives_restore_without_desktop_home(hardware, monkeypatch, off_label, on_label):
    tray_state.set_power(off_label, False)
    tray_state.set_power(on_label, True)
    hardware.reset_mock()
    monkeypatch.delenv("HOME")
    monkeypatch.setattr(state, "user_state_path", lambda: pytest.fail("restore read user profile"))

    assert tray_state.restore() == 0
    getattr(hardware, off_label).send.assert_called_once_with(expected_reports(off_label, {"mode": "off"}))
    getattr(hardware, on_label).send.assert_called_once_with(expected_reports(on_label, PINNED[on_label]))


@pytest.mark.parametrize("label", ["keyboard", "lightbar"])
def test_changing_color_while_off_keeps_brightness_until_switched_on(hardware, label):
    tray_state.set_power(label, False)
    hardware.reset_mock()

    color = (124, 62, 231)
    tray_state.set_color(label, color)
    assert hardware.mock_calls == []
    assert tray_state.get_color(label) == color
    expected = {**PINNED[label], "color": list(color)}
    assert state.load(state.user_state_path())[label] == expected

    assert tray_state.restore() == 0
    getattr(hardware, label).send.assert_called_once_with(expected_reports(label, {"mode": "off"}))
    hardware.reset_mock()
    tray_state.set_power(label, True)
    getattr(hardware, label).send.assert_called_once_with(expected_reports(label, expected))


def test_pinned_profile_from_before_tray_installation(hardware):
    assert not (tray_state.STORE / "state.json").exists()
    assert tray_state.restore() == 0
    for label, profile in PINNED.items():
        getattr(hardware, label).send.assert_called_once_with(expected_reports(label, profile))


@pytest.mark.parametrize("brightness", [28, 0])
def test_newer_pin_replaces_cached_profile_on_restore(hardware, brightness):
    tray_state.set_color("keyboard", (75, 62, 10))
    tray_state.set_power("lightbar", False)
    stamp = os.stat(state.SYSTEM_STATE_PATH).st_mtime_ns + 1_000_000_000
    new_profile = {"mode": "rainbow", "brightness": brightness, "speed": 7}
    state.write(state.SYSTEM_STATE_PATH, {**PINNED, "keyboard": new_profile})
    os.utime(state.SYSTEM_STATE_PATH, ns=(stamp, stamp))
    hardware.reset_mock()

    assert tray_state.restore() == 0
    hardware.keyboard.send.assert_called_once_with(expected_reports("keyboard", new_profile))
    hardware.lightbar.send.assert_called_once_with(expected_reports("lightbar", {"mode": "off"}))


@pytest.mark.parametrize("label,other,requested,actual,raw,other_percent", [
    ("keyboard", "lightbar", 25, 26, 13, 50),
    ("lightbar", "keyboard", 25, 25, 25, 30),
    ("keyboard", "lightbar", 1, 2, 1, 50),
])
def test_brightness_preserves_effect_and_other_device(hardware, label, other, requested,
                                                      actual, raw, other_percent):
    effect = {**PINNED[label], "mode": "breathing", "speed": 7, "colors": [[8, 16, 32]]}
    state.write(state.SYSTEM_STATE_PATH, {**PINNED, label: effect})
    tray_state.set_brightness(label, requested)
    assert tray_state.get_brightness(label) == actual
    assert tray_state.get_brightness(other) == other_percent
    assert getattr(hardware, other).mock_calls == []

    expected = {**effect, "brightness": raw}
    assert state.load(state.user_state_path())[label] == expected
    hardware.reset_mock()
    assert tray_state.restore() == 0
    getattr(hardware, label).send.assert_called_once_with(expected_reports(label, expected))
    getattr(hardware, other).send.assert_called_once_with(expected_reports(other, PINNED[other]))


@pytest.mark.parametrize("label,raw", [("keyboard", 21), ("lightbar", 42)])
def test_brightness_while_off_takes_effect_when_switched_on(hardware, label, raw):
    tray_state.set_power(label, False)
    hardware.reset_mock()
    tray_state.set_brightness(label, 42)
    assert tray_state.get_brightness(label) == 42
    assert hardware.mock_calls == []
    assert tray_state.restore() == 0
    getattr(hardware, label).send.assert_called_once_with(expected_reports(label, {"mode": "off"}))

    hardware.reset_mock()
    tray_state.set_power(label, True)
    profile = {**PINNED[label], "brightness": raw}
    getattr(hardware, label).send.assert_called_once_with(expected_reports(label, profile))


@pytest.mark.parametrize("label", ["keyboard", "lightbar"])
def test_zero_brightness_survives_color_change_and_restore(hardware, label):
    tray_state.set_power(label, False)
    hardware.reset_mock()
    tray_state.set_brightness(label, 0)
    tray_state.set_color(label, (101, 73, 2))
    assert tray_state.get_brightness(label) == 0
    assert hardware.mock_calls == []
    assert tray_state.restore() == 0
    getattr(hardware, label).send.assert_called_once_with(expected_reports(label, {"mode": "off"}))

    tray_state.set_power(label, True)
    hardware.reset_mock()
    assert tray_state.restore() == 0
    profile = {**PINNED[label], "color": [101, 73, 2], "brightness": 0}
    getattr(hardware, label).send.assert_called_once_with(expected_reports(label, profile))


@pytest.mark.parametrize("label", ["keyboard", "lightbar"])
def test_relative_brightness_clamps_and_recovers_from_zero(hardware, label):
    tray_state.set_brightness(label, 96)
    tray_state.change_brightness(label, 10)
    assert tray_state.get_brightness(label) == 100
    tray_state.set_brightness(label, 4)
    tray_state.change_brightness(label, -10)
    assert tray_state.get_brightness(label) == 0
    tray_state.change_brightness(label, 10)
    assert tray_state.get_brightness(label) == 10
    assert state.load(tray_state.STORE / "state.json")[label]["enabled"] is True


def test_legacy_unspecified_brightness_matches_hardware_default(hardware):
    state.write(state.SYSTEM_STATE_PATH, {
        "keyboard": {"mode": "solid", "brightness": None},
        "lightbar": {"mode": "static"},
    })
    assert tray_state.get_brightness("keyboard") == 100
    assert tray_state.get_brightness("lightbar") == 100
    assert hardware.mock_calls == []


def test_zero_brightness_from_panel_is_visible_without_replacing_restore_profile(hardware):
    tray_state.set_brightness("lightbar", 68)
    hardware.reset_mock()
    panel = {**PINNED["lightbar"], "brightness": 0}
    state.save("lightbar", panel)

    assert tray_state.get_brightness("lightbar") == 0
    assert hardware.mock_calls == []
    assert tray_state.restore() == 0
    cached = {**PINNED["lightbar"], "brightness": 68}
    hardware.lightbar.send.assert_called_once_with(expected_reports("lightbar", cached))
