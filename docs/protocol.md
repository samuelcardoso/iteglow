# ITE 8291 / 8233 RGB protocol notes

All commands are **8-byte HID feature reports** sent with `SET_REPORT`
(`HID_REQ_SET_REPORT`, report type *feature*); byte 0 is the report id. The one
exception is keyboard *solid colour*, which additionally streams **65-byte
interrupt OUT reports**.

Two independent USB-HID devices:

| Device   | USB id      | kernel driver  | LED node              |
|----------|-------------|----------------|-----------------------|
| keyboard | `048d:600b` | `ite_8291`     | `rgb:kbd_backlight`   |
| lightbar | `048d:7001` | `ite_8291_lb`  | `rgb:lightbar`        |

Sources: GPL `tuxedo-drivers` (`ite_8291.c`, `ite_8291_lb.c`) for the keyboard
and the static lightbar command; the lightbar *effects* were probed for this
project (the driver only implements static colour for `0x7001`).

## Palette (both devices)

Most multi-colour effects animate through a 7-colour palette:

```
14 00 <index 1..7> RR GG BB 00 00
```

## Lightbar (`048d:7001`)

```
Set colour :  14 00 01 RR GG BB 00 00
Set mode   :  08 22 EE SS BB CC DD 00
              │  │  │  │  │  │  └ direction (chasers): 1 / 2
              │  │  │  │  │  └─── 0x08 for palette effects, 0x01 for static
              │  │  │  │  └────── brightness 0x00–0x64
              │  │  │  └───────── speed 0x01 (fast) … 0x0a (slow)
              │  │  └──────────── effect id (below)
              │  └─────────────── product selector 0x22 (this is 0x21 on 0x7000)
              └────────────────── report id 0x08
```

Effect ids (verified by observation on `0x7001`):

| id   | name        | behaviour                                            |
|------|-------------|------------------------------------------------------|
| 0x01 | static      | single solid colour                                  |
| 0x02 | breathing   | multi-colour fade in/out                             |
| 0x03 | wave        | fixed **rainbow** scrolling along the bar (palette ignored; speed works) |
| 0x04 | marquee     | two dots converge at centre, fill grows, colour flips|
| 0x05 | neon        | field of colourful dots streaming (direction works)  |
| 0x06 | runner      | single colour-changing runner (direction works)      |

Off = static black at brightness 0.

## Keyboard (`048d:600b`, ITE 8291)

```
Brightness only :  09 02 BB 00 00 00 00 00
Set params      :  08 PP MM SS BB 08 HH 00
                   │  │  │  │  │     └ behaviour: direction or key-mode
                   │  │  │  │  └────── brightness 0x00–0x32
                   │  │  │  └───────── speed 0x0a (slow) … 0x01 (fast)
                   │  │  └──────────── anim mode (below)
                   │  └─────────────── power: 0x01 off, 0x02 on
                   └────────────────── report id 0x08
```

Anim modes: `02` breath, `03` wave (behaviour=direction), `04` reactive,
`05` rainbow (no colour set), `06` ripple, `09` marquee, `0a` raindrop,
`0e` aurora, `11` spark, `33` per-key "user mode".

Direction (wave): `01` L→R, `02` R→L, `03` bottom→top, `04` top→bottom.

### Keyboard per-key colour (row protocol, mode 0x33)

The keyboard is a 6-row × 21-column matrix (126 addressable LEDs — matching
the 126 per-key LED nodes tuxedo-drivers creates). Full per-key control, as
implemented by OpenRGB's `ClevoKeyboardController` (same `048d:600b`):

```
1) 08 02 33 00 BB 00 00 00        # params: power on, per-key mode, brightness
2) for each row 0..5:
     16 00 <row> 00 00 00 00 00   # announce row (feature report)
     write 65-byte OUTPUT report  # row data, planar BGR:
       [0][0][B0..B20][G0..G20][R0..R20]
```

Note the two distinct framebuffer paths: the `12 00 00 08` announce streams 8
interleaved `[0,R,G,B]` packets (whole-keyboard fill, used for solid colour),
while the `16 00 <row>` announce takes one planar-BGR row at a time (per-key).

Firmware version also appears in the USB descriptor: `bcdDevice` encodes it
(0x2203 = 34.03), readable from sysfs without opening the device — matches
the `0x80` query.

Keyboard off can be done via power state: ``08 01 00 00 00 00 00 00``
(power byte 0x01 = off, consistent with the 0x88 readback's power field).

### Keyboard solid colour ("user mode" 0x33)

```
1) 08 02 33 00 BB 00 00 00        # control params (power on, user mode, brightness)
2) 12 00 00 08 00 00 00 00        # announce 8 data packets
3) write 8 × 65-byte OUTPUT reports
```

Each 65-byte packet: byte 0 = 0 (report id), then bytes 1..64 repeat the pattern
`[0, R, G, B]` (i.e. `(i+2)%4==0 → R`, `(i+1)%4==0 → G`, `i%4==0 → B`).

## State readback (GET_REPORT)

Both firmwares answer HID `GET_REPORT`. Send a query command as a feature
report, then read the reply — via `hidraw` the read buffer must be **9 bytes**
(report-number byte + 8-byte reply; offering exactly 8 fails with `EOVERFLOW`).
The reply echoes the command byte first.

Queries follow the pattern **`0x80 | write-command`** (`0x88` reads the `0x08`
effect block, `0x94` relates to the `0x14` palette). The full 0x80–0xFF range
was swept in two device states on real hardware (keyboard 600b fw 34.3,
lightbar 7001 fw 49.5); replies that changed with state are marked *tracks*:

| query | keyboard (600b)                                  | lightbar (7001)               |
|-------|--------------------------------------------------|-------------------------------|
| 0x80  | fw version `80 MM mm 00…` (34.3)                 | fw version (49.5)             |
| 0x87  | constant `ff 00 ff ff ff ff ff`                  | —                             |
| 0x88  | **tracks**: `88 PP MM SS BB 08 DD 00` — power, mode, speed, brightness, direction | recognised, always zeros — **no effect readback** |
| 0x92  | constant `00 00 08…` (user-mode chunk config)    | —                             |
| 0x94  | **tracks**: `94 00 <slot> RR GG BB` — but only the **last-written** palette slot; slot-select arguments are ignored (write-pointer echo, not random access) | constant `00 ff ff ff` (factory slot 0, never tracks) |
| 0xa1  | —                                                | constant status `01 00 03 01 00 08 00` |
| 0xa2  | recognised, empty                                | constant `01 00…`             |
| 0xaa  | constant `12 34 56 78 90 fa fa` (firmware test pattern) | —                       |

Consequences: keyboard effect parameters (including direction) are fully
readable; the 7-colour palette and per-key framebuffer are **not** (only the
last-written slot echoes back). The lightbar reports nothing but its firmware
version — persistent state must be tracked host-side.

The status block `01 00 03 01 00 08 00` also appears as the reply to
malformed writes (e.g. `14 80 03` → `14` + block), so it is a generic
firmware ack/status rather than device state.

## Lightbar power on/off

The controller must be re-enabled after suspend (it loses state, and the
kernel driver's `write_on()` has no `0x7001` case — tuxedo-drivers issue #371,
where these sequences were verified):

```
Power on  :  1a 00 01 04 00 00 00 01
Power off :  (static black @ 0) ; ~50 ms ;
             12 00 03 00 00 00 00 00
             08 05 00 00 00 00 00 00
             08 01 00 00 00 00 00 00
             1a 00 00 00 00 00 00 01
```

## Brightness / speed ranges

- Keyboard brightness: `0x00`–`0x32` (50). Lightbar brightness: `0x00`–`0x64` (100).
- Speed: `0x01` fastest … `0x0a` slowest (both).
