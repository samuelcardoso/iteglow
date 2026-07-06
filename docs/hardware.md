# Hardware identification & support

## Identify your machine

```bash
# USB controllers (the important bit)
lsusb | grep -i 048d

# Chassis identity (Tongfang/Uniwill barebones are often generic here)
sudo dmidecode -s system-manufacturer
sudo dmidecode -s system-product-name
cat /sys/devices/virtual/dmi/id/product_sku

# LED nodes created by tuxedo-drivers
ls /sys/class/leds/ | grep -E 'kbd_backlight|lightbar'

# Which hidraw node backs each device
for n in rgb:kbd_backlight rgb:lightbar; do
  echo "$n -> $(ls /sys/class/leds/$n/device/hidraw 2>/dev/null)"
done
```

## Devices iteglow speaks to

| USB id      | Device           | Status in iteglow                    |
|-------------|------------------|--------------------------------------|
| `048d:600b` | keyboard (8291)  | full (brightness, effects, solid)    |
| `048d:7001` | lightbar (8233)  | full (static + 6 effects)            |
| `048d:7000` | lightbar variant | static known; effects use selector `0x21` (not yet wired in) |
| `048d:6010` | lightbar variant | static/effects per kernel driver; not yet wired in |

The keyboard and lightbar are **separate USB-HID devices**. iteglow finds them
via their kernel LED node, so `/dev/hidrawN` numbering does not matter.

## Adding another ITE id

1. Confirm the device exists (`lsusb`) and gets an LED node from tuxedo-drivers.
2. Capture/derive its command bytes. Good sources, in order of effort:
   - the GPL `tuxedo-drivers` source (`ite_8291*.c`) — often already has them;
   - probing: send candidate feature reports via `hidraw` and observe
     (the query-map table in [`protocol.md`](protocol.md) came from a
     two-state diff sweep of all 0x80-0xFF query ids);
   - USB capture of the vendor app (USBPcap/Wireshark on Windows).
3. Add the id to `iteglow/devices.py` (`KNOWN`) and any product-specific bytes
   to `iteglow/protocol.py`, with the byte tables documented in
   [`protocol.md`](protocol.md).
4. Add a unit test in `tests/test_protocol.py` pinning the exact bytes.

## Why a kernel driver is still required

iteglow is a *userspace* tool. It relies on tuxedo-drivers to bind the HID
devices and create the LED nodes; it then sends additional HID reports through
`hidraw`. It does **not** replace the driver.
