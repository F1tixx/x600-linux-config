#!/usr/bin/env python3
"""Reversible hardware smoke test for the X600.

Reads the current configuration, writes a backup next to the current directory,
then exercises both write paths:

1. writes the existing button maps back unchanged (checksum 0x76 path),
2. changes the LED speed and verifies it (settings path),

and always restores the original 258-byte report afterwards. Nothing is left
changed unless the restore itself fails, in which case the backup file is the
way back.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from x600ctl import backend


def main() -> int:
    print("Reading configuration...")
    original = backend.read_raw()
    backup = Path.cwd() / "x600-backup.hex"
    backup.write_text(original.hex(), encoding="ascii")
    print(f"Backup: {backup} ({len(original)} bytes)")

    config = backend.decode(original)
    print(
        f"Active stage {config.active_dpi}, stages {config.stages}, "
        f"LED {config.led}, speed {config.speed}, "
        f"enabled={config.led_enabled}, brightness={config.brightness}"
    )

    try:
        maps = {
            name: [
                original[base + index * 3: base + index * 3 + 3]
                for index in range(backend.BUTTON_COUNT)
            ]
            for name, base in backend.BUTTON_MAP_ADDRS.items()
        }
        backend.apply_config(button_maps=maps)
        print("Button map round-trip: OK")

        speed = 1 if config.speed != 1 else 2
        result = backend.apply_config(speed=speed)
        if result.verified.speed != speed:
            raise backend.DeviceError("LED speed did not verify")
        print(f"LED speed write {config.speed} -> {speed}: OK")
    finally:
        backend.write_raw(original)
        restored = backend.read_config()
        if restored.raw != original:
            print("RESTORE MISMATCH: re-plug the mouse and restore x600-backup.hex.")
            return 1
        print("Original configuration restored and verified.")

    print("PASS")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except backend.BackendError as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        raise SystemExit(1)
