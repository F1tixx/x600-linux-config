# X600 configuration report — verified fields

The mouse exposes a vendor HID collection (usage page `0xff00`, report ID `0x04`)
with an eight-byte feature report. `tools/x600-io` uses spmctrl's handshake and
upload/download routines to read and write a 258-byte configuration buffer
(43 packets × 6 data bytes). All offsets below are into that buffer. Every field
was changed on real hardware, uploaded, read back, and cross-checked against the
names or values the vendor tool displays. The original dump is saved in
`tests/fixtures/baseline.hex` and was restored after every experiment.

## Checksums

The firmware validates two checksums after a write. Both are a byte sum XOR
`0x5A`, and both were confirmed against four independently captured dumps:

```
0x2F = (sum(buffer[0x00:0x2F]) & 0xFF) ^ 0x5A
0x76 = (sum(buffer[0x40:0x76]) & 0xFF) ^ 0x5A
```

`x600ctl` recomputes both before every upload.

## Settings

| Offset | Meaning | Encoding |
| --- | --- | --- |
| `0x06`–`0x0B` | Six DPI stage values | **0-based** code `0x00`–`0x0B` = 500, 800, 1000, 1200, 1600, 2000, 2400, 3200, 4000, 4800, 6400, 8000 DPI. `0x0C` is unused by the vendor UI. Covered by the `0x2F` checksum. |
| `0x30`, `0x31` | Active DPI stage and complement | Low nibble = stage − 1 (`0x00`–`0x05`); low nibble of `0x31` is its bitwise NOT. High nibbles are preserved. |
| `0x32`, `0x33` | LED mode, status and speed | Bits 0–2 = mode `1`–`7` (DPI, Multicolour, Rainbow, Flow, Waltz, Four Seasons, Off); bit `0x08` = status (`1` = lighting disabled); high nibble = `(8 − speed) << 5`. `0x33` is the bitwise NOT of `0x32`. |
| `0x03` bit `0x08` | LED brightness | `1` = All, `0` = Half. Other bits are preserved; the baseline value is `0x38`. Covered by the `0x2F` checksum. |

The previously documented 1-based DPI table was wrong: the vendor tool displays
1200 DPI for byte `0x03`, which makes the code 0-based.

## Button maps

Two 9-entry maps follow the DPI block: Mode A at `0x40` and Mode B at `0x5B`,
three bytes per entry. Both are covered by the `0x76` checksum. The vendor UI
shows seven rows; entries 6 and 7 exist on the device but are hidden.

Actions are three bytes. The first byte selects the family:

| First byte | Meaning | Encoding |
| --- | --- | --- |
| `0x01` | Mouse button | Second byte is the button bit: `0x01` left, `0x02` right, `0x04` middle, `0x08` back, `0x10` forward. Third byte is `0x00`. |
| `0x02` | Keyboard key or key combo | Second byte is a modifier mask (`0x01` Ctrl, `0x02` Shift, `0x04` Alt, `0x08` Win); third byte is the USB HID keyboard usage id. Media and browser keys also use this family with a `0x00` mask and a consumer usage (`0xC0`–`0xD1`). |
| `0x03` | Shell / system action | `03 01 8A` E-Mail, `03 01 92` Calculator, `03 01 94` My Computer. |
| `0x0C` | Macro slot | Second and third bytes are the 0-based slot index (`0x00`–`0x07`). |
| other | Fixed special | `00 00 00` Key Off, `05 00 00` DPI Loop, `07 00 00` DPI +, `08 00 00` DPI −, `09 00 00` LED ON/OFF, `0A 00 00` AIM, `0D 00 00` Gun Key Fn, `0F 00 00` Key Mode Switch, `10 00 00` LED Mode. |

The vendor picker's "Desktop" entry is not a special code: it writes the
`Win+D` combo `02 08 07`.

`x600ctl/actions.py` holds the full action table used by the GUI. Unknown codes
read back and write through unchanged, and the Buttons tab accepts a raw
three-byte code for anything not listed.

## Not implemented

Still undocumented and therefore not written:

- **Fire-key timing** (`Advanced` tab). The vendor edits repeat count, interval
  and "continuously" but the values move around in the report; they were not
  isolated reliably.
- **Macros.** Macro data uses a separate, much larger transport (40960-byte
  profiles) that has not been cracked. Only the eight onboard macro *slots* can
  be assigned to a button, not edited.
- **DPI stage count.** The vendor tool can limit how many stages the DPI button
  cycles through; the byte that stores it was not isolated.
- **Polling rate, lift-off distance and the other vendor-only extras.**

The proprietary executable was inspected read-only and run under Wine in an
isolated prefix; Wine could not complete its device handshake. All byte mappings
above came from writing candidate values to real hardware and reading back what
the vendor tool displayed. None of the vendor artwork was extracted or shipped.
