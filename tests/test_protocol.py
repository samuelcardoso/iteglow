"""Byte-level tests for the command construction. No hardware needed."""
from iteglow import effects, protocol


def feat(*b):
    return ("feature", bytes(b))


def test_lightbar_static_exact_bytes():
    reps = protocol.lightbar_static(255, 0, 255, 80)
    assert reps == [
        feat(0x14, 0x00, 0x01, 255, 0, 255, 0, 0),
        feat(0x08, 0x22, 0x01, 0x01, 80, 0x01, 0, 0),
    ]


def test_lightbar_effect_palette_then_mode():
    reps = protocol.lightbar_effect(0x03, effects.RAINBOW, 64, 4, 1)
    assert len(reps) == 8                      # 7 palette + 1 mode
    assert reps[-1] == feat(0x08, 0x22, 0x03, 4, 64, 0x08, 1, 0)
    assert reps[0] == feat(0x14, 0x00, 0x01, 255, 0, 0, 0, 0)


def test_lightbar_brightness_clamped():
    reps = protocol.lightbar_static(0, 0, 0, 999)
    assert reps[1][1][4] == protocol.LB_BRIGHTNESS_MAX


def test_keyboard_brightness():
    assert protocol.keyboard_brightness(50) == [feat(0x09, 0x02, 0x32, 0, 0, 0, 0, 0)]


def test_keyboard_brightness_clamped():
    assert protocol.keyboard_brightness(200)[0][1][2] == protocol.KBD_BRIGHTNESS_MAX


def test_keyboard_effect_mode_bytes():
    reps = protocol.keyboard_effect(0x0E, effects.RAINBOW, 50, 5, 1, use_palette=True)
    assert reps[-1] == feat(0x08, 0x02, 0x0E, 5, 0x32, 0x08, 1, 0)
    assert len(reps) == 8


def test_keyboard_effect_no_palette():
    reps = protocol.keyboard_effect(0x05, effects.RAINBOW, 50, 5, 0, use_palette=False)
    assert len(reps) == 1  # rainbow uses no palette


def test_keyboard_solid_structure_and_pattern():
    reps = protocol.keyboard_solid(10, 20, 30, 40)
    kinds = [k for k, _ in reps]
    assert kinds == ["feature", "feature"] + ["output"] * 8
    assert reps[0][1] == bytes([0x08, 0x02, 0x33, 0x00, 40, 0, 0, 0])
    assert reps[1][1] == bytes([0x12, 0x00, 0x00, 0x08, 0, 0, 0, 0])
    pkt = reps[2][1]
    assert len(pkt) == 65 and pkt[0] == 0
    # pattern [0, R, G, B] repeating from index 1
    assert (pkt[1], pkt[2], pkt[3], pkt[4]) == (0, 10, 20, 30)


def test_lightbar_power_on_bytes():
    # verified on 0x7001 (tuxedo-drivers issue #371)
    assert protocol.lightbar_power_on() == [feat(0x1A, 0, 0x01, 0x04, 0, 0, 0, 0x01)]


def test_lightbar_power_off_sequence():
    reps = protocol.lightbar_power_off()
    kinds = [k for k, _ in reps]
    assert kinds == ["feature", "feature", "sleep", "feature", "feature", "feature", "feature"]
    assert reps[-1] == feat(0x1A, 0, 0, 0, 0, 0, 0, 0x01)


def test_query_report_and_parsers():
    assert protocol.query_report(protocol.QUERY_FW_VERSION) == [feat(0x80, 0, 0, 0, 0, 0, 0, 0)]
    # replies as observed on real hardware (echo byte first)
    assert protocol.parse_fw_version(bytes([0x80, 0x22, 0x03, 0, 0, 0, 0, 0])) == (0x22, 0x03)
    st = protocol.parse_keyboard_state(bytes([0x88, 0x02, 0x33, 0x05, 0x19, 0x08, 0x02, 0]))
    assert st == {"power": 0x02, "mode": 0x33, "speed": 0x05, "brightness": 0x19,
                  "direction": 0x02}


def test_keyboard_reactive_mode():
    reps = effects.build("keyboard", "reactive", speed=3)
    assert reps[-1] == feat(0x08, 0x02, 0x04, 3, 0x32, 0x08, 1, 0)


def test_effects_build_off():
    assert protocol.lightbar_off() == effects.build("lightbar", "off")
    assert protocol.keyboard_off() == effects.build("keyboard", "off")


def test_effects_build_unknown_mode():
    import pytest
    with pytest.raises(ValueError):
        effects.build("lightbar", "nonsense")
