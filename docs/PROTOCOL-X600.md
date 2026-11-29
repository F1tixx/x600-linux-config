# X600 configuration report — verified fields

The mouse exposes a vendor HID collection (usage page `0xff00`, report ID `0x04`)
with an eight-byte feature report. `tools/x600-io` uses spmctrl's handshake and
upload/download routines to read and write a 258-byte configuration buffer
(43 packets × 6 data bytes). All offsets below are into that buffer. Values
were confirmed on real hardware: each field was changed, uploaded, read back,
and cross-checked against `m8mouse` output. The original dump is saved in
`tests/fixtures/baseline.hex` and was restored after every experiment.

| Offset | Meaning | Encoding |
| --- | --- | --- |
| `0x06`–`0x0B` | Six DPI stage values | Raw codes `0x01`–`0x0C` = 500–8000 DPI. No checksum. |
| `0x30`, `0x31` | Active DPI stage and complement | Value = stage − 1 (`0x00`–`0x05`); `0x31` is its bitwise NOT. |
| `0x32`, `0x33` | LED mode/speed and complement | Low nibble = mode `1`–`7`; high nibble = `(8 − speed) << 5`; `0x33` is the bitwise NOT of `0x32`. |

Two 9-entry button maps follow the DPI block: Mode A at `0x40` and Mode B at
`0x5B`, three bytes per entry. The first entry type `0x01` with a mouse-button
bit (`0x01` left, `0x02` right, `0x04` middle, `0x08` back, `0x10` forward)
decodes cleanly; the remaining action types are shown as raw bytes in the GUI
rather than guessed at. They are read-only for now.

Everything else in the report is copied through unchanged. spmctrl documents
`0x2F` as an LED "half mode" toggle, but the device's value there did not match
either documented constant, so it is deliberately left untouched.

## Windows app investigation (not implemented)

The proprietary executable was inspected read-only and run under Wine in an
isolated prefix. Its strings advertise Mode A/B profiles, save/load profile,
button actions, macros with record/import/export and loops, fire/gun modes,
DPI count, LED brightness and several colour settings. Wine enumerated the
mouse but the app could not complete its device handshake, so no additional
byte mapping could be verified. Those features are out of scope until their
report layout is known; guessing would risk corrupting stored button maps or
macros. None of the vendor artwork was extracted or shipped.
