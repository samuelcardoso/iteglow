#!/usr/bin/env bash
# Install the iteglow udev rule so the devices are usable without sudo.
#
# The 60- priority matters: uaccess tags must be set before 73-seat-late.rules
# (where systemd-logind applies the ACL); higher-numbered rules silently no-op.
# Run: sudo bash scripts/install-udev.sh
set -e
HERE="$(cd "$(dirname "$0")/.." && pwd)"
install -m 644 "$HERE/data/60-iteglow.rules" /etc/udev/rules.d/60-iteglow.rules
udevadm control --reload-rules
udevadm trigger --subsystem-match=hidraw
echo "Installed /etc/udev/rules.d/60-iteglow.rules"
echo "If 'iteglow doctor' still shows NO ACCESS, reboot once (internal USB can't be replugged)."
