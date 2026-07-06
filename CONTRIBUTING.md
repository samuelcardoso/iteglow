# Contributing to iteglow

Thanks for helping! This project is young and protocol contributions for more
ITE devices are especially welcome.

## Dev setup

```bash
python3 -m venv --system-site-packages .venv   # system-site for the GTK GUI
. .venv/bin/activate
pip install -e ".[dev]"
pytest                      # protocol unit tests run without hardware
```

## Layout

```
src/iteglow/
  protocol.py   pure byte-construction (the heart; fully unit-tested)
  devices.py    hidraw discovery + I/O (send + query/readback)
  effects.py    mode tables + the build() dispatch shared by CLI & GUI
  state.py      last-applied-state persistence (user + pinned system state)
  cli.py        argparse CLI (stdlib only)
  gui.py        optional GTK4 front-end
docs/           protocol.md (byte reference incl. query map) + hardware.md
data/           udev rule, desktop entry, systemd unit, polkit policy
debian/         Debian packaging (built by CI on every push/tag)
tests/          byte-level protocol tests, state round-trip, CLI parsing
```

## Guidelines

- **Keep core/CLI dependency-free** (stdlib only). GUI-only deps stay in `gui.py`.
- Any new command bytes must be:
  1. documented in `docs/protocol.md`, and
  2. covered by a test in `tests/test_protocol.py` pinning the exact bytes.
- `protocol.py` functions stay pure (return reports; never open devices).
- Match existing style; run `pytest` before opening a PR.

## Reverse-engineering new effects/devices

See [`docs/hardware.md`](docs/hardware.md). Prefer deriving bytes from the GPL
tuxedo-drivers source or from hidraw probing; if you capture the vendor app's
USB traffic, only the resulting byte sequences (functional facts) belong here —
do not copy GPL code.
