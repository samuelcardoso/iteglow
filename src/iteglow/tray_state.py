"""Per-device settings shared by the tray and the unprivileged restore service."""
import os
from pathlib import Path
import sys
import time

from . import devices, effects, protocol, state
from .cli import _build_from_params


STORE = Path("/var/lib/iteglow-tray")
SOLID = {"keyboard": "solid", "lightbar": "static"}
BRIGHTNESS_MAX = {"keyboard": protocol.KBD_BRIGHTNESS_MAX, "lightbar": protocol.LB_BRIGHTNESS_MAX}


def _pinned():
    try:
        stamp = os.stat(state.SYSTEM_STATE_PATH).st_mtime_ns
    except FileNotFoundError:
        stamp = None
    return state.load(state.SYSTEM_STATE_PATH), stamp


def _configured(label, profile):
    mode = profile.get("mode")
    return mode in effects.MODES_BY_LABEL[label] and mode != "off"


def _active(label, profile):
    return _configured(label, profile) and profile.get("brightness") != 0


def _settings(label, entry, pinned, stamp, panel=None):
    base = pinned.get(label, {})
    # An explicit new pin supersedes the previous colour/effect, while the
    # tray's last on/off choice remains independent for each controller.
    cached = entry.get("profile", {})
    profiles = [panel or {}]
    if entry.get("pin_version") == stamp:
        profiles.append(cached)
    profiles.extend((base, cached))
    for profile in profiles:
        if _configured(label, profile):
            return dict(profile)
    return dict(mode=SOLID[label], color=[0, 255, 255],
                brightness=15 if label == "keyboard" else 30)


def _apply(label, enabled, profile):
    reports = _build_from_params(label, profile) if enabled else effects.build(label, "off")
    if label == "lightbar":
        reports = protocol.lightbar_power_on() + reports
    with devices.HidLed(devices.led_for_label(label)) as device:
        device.send(reports)


def _current_profile(label):
    with state.directory_lock(STORE):
        entry = state.load(STORE / "state.json").get(label, {})
        pinned, stamp = _pinned()
        panel = state.load(state.user_state_path()).get(label, {})
        return _settings(label, entry, pinned, stamp, panel)


def get_color(label):
    return tuple(_current_profile(label).get("color") or (0, 255, 255))


def _percent(label, profile):
    level = profile.get("brightness")
    if level is None:
        return 100  # The controller uses full brightness when the field is absent.
    return max(0, min(100, level * 100 // BRIGHTNESS_MAX[label]))


def get_brightness(label):
    return _percent(label, _current_profile(label))


def _update(label, *, enabled=None, color=None, brightness=None, relative=False):
    path = STORE / "state.json"
    with state.directory_lock(STORE):
        choices = state.load(path)
        entry = choices.get(label, {})
        pinned, stamp = _pinned()
        panel = state.load(state.user_state_path()).get(label, {})
        profile = _settings(label, entry, pinned, stamp, panel)
        power_change = enabled is not None
        if not power_change:
            enabled = entry.get("enabled", _active(label, panel or pinned.get(label, {})))
        if color is not None:
            profile.update(mode=SOLID[label], color=list(color))
        if brightness is not None:
            if relative:
                brightness = max(0, min(100, _percent(label, profile) + brightness))
            profile["brightness"] = (brightness * BRIGHTNESS_MAX[label] + 50) // 100
        choices[label] = {"enabled": enabled, "profile": profile, "pin_version": stamp}
        state.write(str(path), choices)
        if not power_change:
            state.save(label, profile)
        if enabled or power_change:
            _apply(label, enabled, profile)


def set_power(label, enabled):
    _update(label, enabled=enabled)


def set_color(label, rgb):
    if len(rgb) != 3 or any(type(value) is not int or not 0 <= value <= 255 for value in rgb):
        raise ValueError("A cor deve ter três componentes RGB entre 0 e 255.")
    _update(label, color=rgb)


def set_brightness(label, percent):
    if type(percent) is not int or not 0 <= percent <= 100:
        raise ValueError("O brilho deve ser um percentual inteiro entre 0 e 100.")
    _update(label, brightness=percent)


def change_brightness(label, delta):
    if type(delta) is not int:
        raise ValueError("A variação do brilho deve ser um número inteiro.")
    _update(label, brightness=delta, relative=True)


def restore():
    # Resume and boot can expose the two USB controllers at different times.
    # Retry only unfinished devices; re-read preferences after each wait.
    with state.directory_lock(STORE):
        choices = state.load(STORE / "state.json")
        pinned, _ = _pinned()
        pending = [label for label in SOLID if label in choices or label in pinned]
    deadline = time.monotonic() + 5
    errors = {}
    while pending:
        with state.directory_lock(STORE):
            choices = state.load(STORE / "state.json")
            pinned, stamp = _pinned()
            for label in pending.copy():
                entry = choices.get(label, {})
                enabled = entry.get("enabled", _active(label, pinned.get(label, {})))
                profile = _settings(label, entry, pinned, stamp)
                try:
                    _apply(label, enabled, profile)
                except OSError as error:
                    errors[label] = error
                    continue
                print(f"{label}={profile['mode'] if enabled else 'off'}", flush=True)
                pending.remove(label)
        if pending:
            if time.monotonic() >= deadline:
                for label in pending:
                    print(f"{label}: {errors[label]}", file=sys.stderr)
                return 1
            time.sleep(0.25)
    return 0


if __name__ == "__main__":
    raise SystemExit(restore())
