"""CLI parsing. No hardware needed."""
import argparse

import pytest

from iteglow import cli


def test_set_keyboard_without_direction_parses():
    # regression: default "forward" crashed every keyboard set
    args = cli.build_parser().parse_args(["set", "keyboard", "breathing"])
    assert args.direction is None


def test_resolve_direction_per_device():
    assert cli._resolve_direction("lightbar", "forward") == 1
    assert cli._resolve_direction("keyboard", "ttb") == 4
    assert cli._resolve_direction("keyboard", "7") == 7
    with pytest.raises(argparse.ArgumentTypeError):
        cli._resolve_direction("keyboard", "forward")


def test_parse_color():
    assert cli._parse_color("#00ffcc") == (0, 255, 204)
    assert cli._parse_color("255,0,128") == (255, 0, 128)
    with pytest.raises(argparse.ArgumentTypeError):
        cli._parse_color("zzz")
