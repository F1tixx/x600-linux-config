"""Hardware backend for the HXSJ X600.

Talks to the mouse through the bundled ``tools/x600-io`` helper, which is built
from spmctrl's MIT-licensed HID code. It reads and writes the same 258-byte
configuration buffer that the Windows tool uses, so we can edit DPI stages as
well as the settings the old ``m8mouse`` CLI exposed. Unknown bytes are copied
through untouched and every write is verified by reading the mouse again.

Keeping this layer separate makes it testable without the device attached.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from . import actions

VID = "1bcf"
PID = "08a0"
HID_SYSFS = Path("/sys/bus/hid/devices")
TOOL_NAME = "x600-io"

# Offsets into the 258-byte configuration report, from spmctrl's m8mouse.h/c.
DPI_STAGE_ADDR = 0x06
DPI_STAGE_COUNT = 6
ACTIVE_DPI_ADDR = 0x30
LED_ADDR = 0x32
BRIGHTNESS_ADDR = 0x03
LED_STATUS_BIT = 0x08
BRIGHTNESS_BIT = 0x08

# The two onboard button maps are 9 three-byte entries each, stored in the
# order the firmware uses (which differs from the order the Windows tool shows).
BUTTON_MAP_ADDRS = {"A": 0x40, "B": 0x5B}
BUTTON_COUNT = 9
BUTTON_LABELS = (
    "Left click",
    "Middle click",
    "Right click",
    "Back",
    "Forward",
    "DPI Loop",
    "Extra 1",
    "Extra 2",
    "LED Mode",
)

# 0-based indexes, as stored in the configuration report. The Windows tool
# displays 1200 DPI for the byte value 3, which pins this table down.
DPI_OPTIONS = {
    0: 500,
    1: 800,
    2: 1000,
    3: 1200,
    4: 1600,
    5: 2000,
    6: 2400,
    7: 3200,
    8: 4000,
    9: 4800,
    10: 6400,
    11: 8000,
}

LED_MODES = {
    1: "DPI",
    2: "Multicolour",
    3: "Rainbow",
    4: "Flow",
    5: "Waltz",
    6: "Four Seasons",
    7: "Off",
}
SPEEDS = tuple(range(1, 9))
MIN_REPORT = 0x77
REPORT_SIZE = 258
DEFAULTS_FILE = Path(__file__).with_name("defaults.hex")

PERMISSION_HINT = (
    "Permission denied to the mouse. Reapply the udev ACLs (both nodes):\n"
    "  sudo udevadm trigger --action=add --subsystem-match=usb\n"
    "  sudo udevadm trigger --action=add --subsystem-match=hidraw"
)


class BackendError(Exception):
    """Base class for errors the UI can show safely."""


class ToolMissing(BackendError):
    """x600-io is not built or not on PATH."""


class DeviceNotFound(BackendError):
    """No mouse with VID:PID 1bcf:08a0 is present."""


class PermissionDenied(BackendError):
    """The mouse is present but the current user cannot open its hidraw node."""


class DeviceError(BackendError):
    """Communication, decoding or verification failed."""


@dataclass(frozen=True)
class Config:
    active_dpi: int
    stages: tuple[int, ...]
    led: int
    speed: int
    led_enabled: bool = True
    brightness: str = "all"
    raw: bytes = field(default=b"", compare=False, repr=False)

    @property
    def dpi_values(self) -> tuple[int, ...]:
        return tuple(DPI_OPTIONS.get(value, 0) for value in self.stages)


@dataclass(frozen=True)
class ApplyResult:
    before: Config
    applied: Config
    verified: Config


def find_tool() -> str:
    bundled = Path(__file__).resolve().parent.parent / "tools" / TOOL_NAME
    if bundled.is_file() and os.access(bundled, os.X_OK):
        return str(bundled)
    tool = shutil.which(TOOL_NAME)
    if tool:
        return tool
    raise ToolMissing(
        "x600-io is missing. Build it once with: ./tools/build.sh"
    )


def is_connected() -> bool:
    """Check sysfs for a HID device with the X600's VID/PID."""
    try:
        devices = list(HID_SYSFS.iterdir())
    except OSError:
        return False
    prefix = f"0003:{VID.upper()}:{PID.upper()}."
    for device in devices:
        if not device.name.upper().startswith(prefix):
            continue
        try:
            if any((device / "hidraw").iterdir()):
                return True
        except OSError:
            continue
    return False


def decode(raw: bytes) -> Config:
    """Decode the fields we support from a raw configuration report."""
    if len(raw) < MIN_REPORT:
        raise DeviceError(f"Configuration report is too short ({len(raw)} bytes).")

    active_value = raw[ACTIVE_DPI_ADDR] & 0x0F
    if (raw[ACTIVE_DPI_ADDR + 1] & 0x0F) != (~active_value & 0x0F):
        raise DeviceError("Active DPI stage failed its checksum check.")
    active = active_value + 1
    if not 1 <= active <= DPI_STAGE_COUNT:
        raise DeviceError(f"Unexpected active DPI stage: {active}")

    stages = tuple(raw[DPI_STAGE_ADDR + i] for i in range(DPI_STAGE_COUNT))
    if any(value not in DPI_OPTIONS for value in stages):
        raise DeviceError("A DPI stage reported an unsupported value.")

    led_byte = raw[LED_ADDR]
    if raw[LED_ADDR + 1] != (~led_byte & 0xFF):
        raise DeviceError("LED settings failed their checksum check.")
    led = led_byte & 0x07
    led_enabled = not (led_byte & LED_STATUS_BIT)
    speed_byte = led_byte & 0xF0
    if speed_byte not in range(0x00, 0xF1, 0x20):
        raise DeviceError("LED speed reported an unsupported value.")
    speed = 8 - (speed_byte >> 5)
    if led not in LED_MODES or speed not in SPEEDS:
        raise DeviceError("LED mode or speed is outside the supported range.")

    brightness = "all" if raw[BRIGHTNESS_ADDR] & BRIGHTNESS_BIT else "half"

    return Config(
        active_dpi=active,
        stages=stages,
        led=led,
        speed=speed,
        led_enabled=led_enabled,
        brightness=brightness,
        raw=bytes(raw),
    )


def fix_checksums(buffer: bytearray) -> None:
    """Recompute the two checksums the firmware validates after every write."""
    buffer[0x2F] = (sum(buffer[0x00:0x2F]) & 0xFF) ^ 0x5A
    buffer[0x76] = (sum(buffer[0x40:0x76]) & 0xFF) ^ 0x5A


def encode(
    base: bytes,
    *,
    active_dpi: int | None = None,
    stages: tuple[int, ...] | list[int] | None = None,
    led: int | None = None,
    speed: int | None = None,
    led_enabled: bool | None = None,
    brightness: str | None = None,
    button_maps: dict[str, list[bytes]] | None = None,
) -> bytes:
    """Patch only the requested fields, preserving every other byte."""
    if len(base) < MIN_REPORT:
        raise DeviceError(f"Configuration report is too short ({len(base)} bytes).")
    result = bytearray(base)

    if active_dpi is not None:
        if not isinstance(active_dpi, int) or not 1 <= active_dpi <= DPI_STAGE_COUNT:
            raise ValueError(f"active_dpi must be between 1 and {DPI_STAGE_COUNT}")
        value = active_dpi - 1
        result[ACTIVE_DPI_ADDR] = (result[ACTIVE_DPI_ADDR] & 0xF0) | value
        result[ACTIVE_DPI_ADDR + 1] = (result[ACTIVE_DPI_ADDR + 1] & 0xF0) | (~value & 0x0F)

    if stages is not None:
        if len(stages) != DPI_STAGE_COUNT:
            raise ValueError(f"stages must contain exactly {DPI_STAGE_COUNT} values")
        for index, value in enumerate(stages):
            if not isinstance(value, int) or value not in DPI_OPTIONS:
                raise ValueError(f"DPI stage {index + 1} has unsupported value {value!r}")
            result[DPI_STAGE_ADDR + index] = value

    if led is not None and (not isinstance(led, int) or led not in LED_MODES):
        raise ValueError("led must be a supported LED mode")
    if speed is not None and (not isinstance(speed, int) or speed not in SPEEDS):
        raise ValueError("speed must be between 1 and 8")
    if led is not None or speed is not None or led_enabled is not None:
        byte = result[LED_ADDR]
        if led is not None:
            byte = (byte & 0xF8) | led
        if speed is not None:
            byte = (byte & 0x0F) | ((8 - speed) << 5)
        if led_enabled is not None:
            byte = (byte & ~LED_STATUS_BIT) | (0 if led_enabled else LED_STATUS_BIT)
        result[LED_ADDR] = byte
        result[LED_ADDR + 1] = ~byte & 0xFF

    if brightness is not None:
        if brightness not in ("all", "half"):
            raise ValueError("brightness must be 'all' or 'half'")
        if brightness == "all":
            result[BRIGHTNESS_ADDR] |= BRIGHTNESS_BIT
        else:
            result[BRIGHTNESS_ADDR] &= ~BRIGHTNESS_BIT & 0xFF

    if button_maps:
        for name, entries in button_maps.items():
            if name not in BUTTON_MAP_ADDRS:
                raise ValueError(f"Unknown button map {name!r}")
            if len(entries) != BUTTON_COUNT:
                raise ValueError(f"Button map {name} must have {BUTTON_COUNT} entries")
            base_addr = BUTTON_MAP_ADDRS[name]
            for index, code in enumerate(entries):
                if len(code) != 3:
                    raise ValueError("Each button action must be three bytes")
                result[base_addr + index * 3: base_addr + index * 3 + 3] = bytes(code)

    fix_checksums(result)
    return bytes(result)


def _classify_error(combined: str, returncode: int) -> None:
    if "Error initialising device" in combined or "device not found or no permission" in combined:
        if is_connected():
            raise PermissionDenied(PERMISSION_HINT)
        raise DeviceNotFound(f"Mouse {VID}:{PID} is not connected.")
    if returncode != 0:
        snippet = combined[-500:] or "no output"
        raise DeviceError(f"x600-io exited with status {returncode}: {snippet}")


def _run(args: list[str]) -> str:
    tool = find_tool()
    try:
        process = subprocess.run(
            [tool, *args],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise DeviceError("x600-io timed out; reconnect the mouse and retry.") from exc
    except OSError as exc:
        raise ToolMissing(f"Could not run x600-io: {exc}") from exc

    combined = f"{process.stdout}\n{process.stderr}".strip()
    _classify_error(combined, process.returncode)
    return process.stdout


def read_config() -> Config:
    output = _run(["dump"])
    try:
        hex_line = [line for line in output.splitlines() if line.strip()][-1]
        return decode(bytes.fromhex(hex_line.strip()))
    except (ValueError, IndexError) as exc:
        raise DeviceError("Could not parse the configuration report.") from exc


def decode_buttons(raw: bytes) -> dict[str, tuple[str, ...]]:
    """Decode the Mode A / Mode B button maps from a report."""
    if len(raw) < BUTTON_MAP_ADDRS["B"] + BUTTON_COUNT * 3:
        raise DeviceError("Configuration report is too short for the button maps.")
    maps: dict[str, tuple[str, ...]] = {}
    for name, base in BUTTON_MAP_ADDRS.items():
        entries: list[str] = []
        for index in range(BUTTON_COUNT):
            offset = base + index * 3
            entries.append(actions.decode_action(*raw[offset: offset + 3]))
        maps[name] = tuple(entries)
    return maps


def encode_button(code: str) -> bytes:
    """Parse ``AA BB CC`` into a three-byte action code."""
    parts = code.replace(",", " ").split()
    if len(parts) != 3:
        raise ValueError("An action code needs exactly three hex bytes")
    try:
        return bytes(int(part, 16) for part in parts)
    except ValueError as exc:
        raise ValueError("Action codes must be hex bytes") from exc


def default_config() -> Config:
    """The configuration captured from this mouse when the tool was first run."""
    return decode(bytes.fromhex(DEFAULTS_FILE.read_text().strip()))


def restore_defaults() -> Config:
    """Restore the captured baseline and verify the read-back."""
    raw = bytes.fromhex(DEFAULTS_FILE.read_text().strip())
    verified = _upload(raw)
    _verify_written(raw, verified)
    return verified


def _verify_written(patched: bytes, verified: Config) -> None:
    """Reject a write unless every byte came back exactly as sent."""
    if verified.raw != patched:
        raise DeviceError(
            "The mouse did not report back the requested values. "
            "Refresh to see the current state."
        )


def _upload(raw: bytes) -> Config:
    with tempfile.NamedTemporaryFile("w", suffix=".hex", delete=False) as handle:
        handle.write(raw.hex())
        path = handle.name
    try:
        output = _run(["load", path])
    finally:
        os.unlink(path)
    try:
        hex_line = [line for line in output.splitlines() if line.strip()][-1]
        return decode(bytes.fromhex(hex_line.strip()))
    except (ValueError, IndexError) as exc:
        raise DeviceError("Could not parse the verification report.") from exc


def apply_config(
    *,
    active_dpi: int | None = None,
    stages: tuple[int, ...] | list[int] | None = None,
    led: int | None = None,
    speed: int | None = None,
    led_enabled: bool | None = None,
    brightness: str | None = None,
    button_maps: dict[str, list[bytes]] | None = None,
) -> ApplyResult:
    """Apply supported settings, then re-read the mouse to verify them."""
    if all(value is None for value in (active_dpi, stages, led, speed, led_enabled, brightness, button_maps)):
        raise ValueError("Nothing to apply")

    before = read_config()
    patched = encode(
        before.raw,
        active_dpi=active_dpi,
        stages=stages,
        led=led,
        speed=speed,
        led_enabled=led_enabled,
        brightness=brightness,
        button_maps=button_maps,
    )
    applied = decode(patched)
    verified = _upload(patched)
    _verify_written(patched, verified)
    return ApplyResult(before=before, applied=applied, verified=verified)


def read_raw() -> bytes:
    """Read the full configuration report without decoding it."""
    output = _run(["dump"])
    try:
        hex_line = [line for line in output.splitlines() if line.strip()][-1]
        return bytes.fromhex(hex_line.strip())
    except (ValueError, IndexError) as exc:
        raise DeviceError("Could not parse the configuration report.") from exc


def write_raw(raw: bytes) -> bytes:
    """Write a full configuration report and return the verified read-back."""
    if len(raw) != REPORT_SIZE:
        raise DeviceError(
            f"Configuration reports are {REPORT_SIZE} bytes; this file has {len(raw)}."
        )
    repaired = bytearray(raw)
    fix_checksums(repaired)
    decode(repaired)  # reject a file the mouse would not be able to read back
    verified = _upload(bytes(repaired))
    _verify_written(bytes(repaired), verified)
    return verified.raw
