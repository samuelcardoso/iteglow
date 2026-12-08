"""Locate and talk to the ITE RGB hidraw devices.

Devices are found via their kernel LED node or by their exact USB HID ID
when the standard Linux HID driver is in use.
"""
from __future__ import annotations

import fcntl
import os
import time
from pathlib import Path
from typing import Iterable, List, Optional, Tuple

from . import protocol
from .protocol import Report

# (led node, USB vendor:product, friendly label)
KEYBOARD = ("rgb:kbd_backlight", "048d:600b", "keyboard")
LIGHTBAR = ("rgb:lightbar", "048d:7001", "lightbar")
KNOWN = (KEYBOARD, LIGHTBAR)


def _IOC(d: int, t: str, nr: int, size: int) -> int:
    return (d << 30) | (size << 16) | (ord(t) << 8) | nr


def _HIDIOCSFEATURE(length: int) -> int:
    return _IOC(3, "H", 0x06, length)  # _IOC_WRITE | _IOC_READ


def _HIDIOCGFEATURE(length: int) -> int:
    return _IOC(3, "H", 0x07, length)


# GET_REPORT buffer: 1 report-number byte + 8-byte reply block. Offering
# exactly 8 makes the firmware's reply overflow the transfer (EOVERFLOW).
_REPLY_LEN = 9


def hidraw_for_led(led_name: str) -> Optional[str]:
    """Find the LED's hidraw interface, including devices using hid-generic."""
    base = Path("/sys/class/leds") / led_name / "device/hidraw"
    for node in base.glob("hidraw*"):
        return f"/dev/{node.name}"

    for led, usb_id, _label in KNOWN:
        if led != led_name:
            continue
        vendor, product = usb_id.upper().split(":")
        expected = f"HID_ID=0003:0000{vendor}:0000{product}"
        matches = []
        for node in Path("/sys/class/hidraw").glob("hidraw*"):
            try:
                fields = (node / "device/uevent").read_text().splitlines()
            except OSError:
                continue
            if expected in fields:
                matches.append(node)
        if len(matches) == 1:
            return f"/dev/{matches[0].name}"
    return None


class HidLed:
    """An open hidraw handle for one ITE RGB device."""

    def __init__(self, led_name: str):
        path = hidraw_for_led(led_name)
        if path is None:
            raise FileNotFoundError(
                f"No hidraw device for /sys/class/leds/{led_name}. "
                "Is tuxedo-drivers loaded and your hardware supported? "
                "Run `iteglow doctor`."
            )
        self.led_name = led_name
        self.path = path
        self.fd = os.open(path, os.O_RDWR)

    def send(self, reports: Iterable[Report]) -> None:
        for kind, data in reports:
            if kind == "feature":
                fcntl.ioctl(self.fd, _HIDIOCSFEATURE(len(data)), data)
            elif kind == "output":
                os.write(self.fd, data)
            elif kind == "sleep":       # settle delay, milliseconds in data[0]
                time.sleep(data[0] / 1000)
            else:
                raise ValueError(f"unknown report kind {kind!r}")

    def query(self, command: int) -> bytes:
        """Send a query command (``protocol.QUERY_*``) and return the 8-byte
        reply, starting with an echo of the command byte."""
        self.send(protocol.query_report(command))
        buf = bytearray(_REPLY_LEN)     # buf[0] = report number 0 (unnumbered)
        fcntl.ioctl(self.fd, _HIDIOCGFEATURE(_REPLY_LEN), buf)
        return bytes(buf[1:])

    def close(self) -> None:
        try:
            os.close(self.fd)
        except OSError:
            pass

    def __enter__(self) -> "HidLed":
        return self

    def __exit__(self, *exc) -> None:
        self.close()


def available_devices() -> List[Tuple[str, str, str]]:
    """Return the subset of KNOWN devices present on this system."""
    return [(led, usb, label) for led, usb, label in KNOWN if hidraw_for_led(led)]


def led_for_label(label: str) -> str:
    for led, _usb, lbl in KNOWN:
        if lbl == label:
            return led
    raise KeyError(label)
