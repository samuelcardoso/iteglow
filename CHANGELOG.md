# Changelog

All notable changes to this project are documented here. The format is based on
[Keep a Changelog](https://keepachangelog.com/) and this project adheres to
[Semantic Versioning](https://semver.org/).

## [Unreleased]

### Planned
- Per-key keyboard colour control (protocol documented in docs/protocol.md).
- Support for the 048d:7000 / 048d:6010 lightbar variants.

## [0.3.2] - 2026-07-06

### Added
- GUI prefills all controls from the user's saved state (the only source
  for colours/palette and for lightbar settings); keyboard readback overrides
  where the device reports ground truth.
- GUI "Pin for boot & resume" button: elevates via polkit (pkexec + shipped
  org.iteglow.pin policy) using the desktop's native password dialog.
- State readback (`GET_REPORT`): firmware version query (`0x80`) on both
  devices, current-effect query (`0x88`) on the keyboard. `doctor` shows
  firmware versions and keyboard state; the GUI keyboard tab initialises from
  the device instead of applying defaults.
- Persistence: `set`/`off`/GUI record the last-applied state per user;
  `iteglow pin` (sudo) pins it system-wide; `iteglow restore [--system]`
  re-applies it. `iteglow-restore.service` runs the restore on boot and
  resume, re-enabling the lightbar controller first (works around
  tuxedo-drivers issue #371, whose `write_on()` lacks a 0x7001 case).
- Keyboard `reactive` mode (0x04). True lightbar power on/off sequences.
- Debian packaging (`debian/`): udev rule, desktop entry and systemd unit
  installed and activated automatically; GUI dependencies via Recommends.

### Fixed
- GUI crash: mode-dropdown signal fired during panel construction before the
  other widgets existed. Signals are now connected only after construction.
- GUI no longer applies a default state to every device on launch.
- udev rule renamed 99- → 60-: `uaccess` tags must be set before
  `73-seat-late.rules` applies the ACL; at 99 the rule silently did nothing.

### Added (initial scaffold, 0.1.0)
- Initial scaffold: pure-stdlib core + CLI, optional GTK4 GUI.
- Lightbar (`048d:7001`) support: static + breathing/wave/marquee/neon/runner
  effects with colour, palette, speed, direction, brightness.
- Keyboard (`048d:600b`) support: solid colour, brightness, and
  breath/wave/rainbow/ripple/marquee/raindrop/aurora/spark effects.
- `iteglow doctor`, `list`, `set`, `off`, `gui` commands.
- udev rule + desktop entry; protocol and hardware docs; protocol unit tests.

