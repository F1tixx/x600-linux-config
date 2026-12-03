# Changelog

## 0.3.0 — 2026-12-03

- Editable Mode A / Mode B button maps: mouse buttons, key combos,
  media/browser keys, special actions, base macros, plus a raw three-byte
  escape hatch. The left button stays locked because the firmware needs it.
- LED status (on/off) and brightness (All / Half) read and write.
- Full configuration backup and restore from a `.hex` file.
- Both firmware checksums are now recomputed on every write, and every write is
  verified byte-for-byte against the read-back.
- Fixed the DPI table: codes are 0-based, so byte `0x03` is 1200 DPI, not 1000.
- Documented the verified protocol fields and the button action encoding.
- Added a dev-only HID probe (`tools/dev/x600_probe.py`).

## 0.2.2 and earlier

Initial releases: native GUI, DPI stages and active stage, LED modes and speed,
captured-defaults restore, udev rule and build scripts.
