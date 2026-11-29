"""Hardware backend for the HXSJ X600.

Talks to the mouse only through the existing ``m8mouse`` CLI from spmctrl:
https://github.com/jdev082/spmctrl

Keeping this layer separate makes it testable without the device attached.
"""

from __future__ import annotations

import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

VID = "1bcf"
PID = "08a0"
HID_SYSFS = Path("/sys/bus/hid/devices")

# Mirrors the mode tables in spmctrl's m8mouse.c (CLI values are 1-based).
DPI_OPTIONS = {
    1: 500,
    2: 800,
    3: 1000,
    4: 1200,
    5: 1600,
    6: 2000,
    7: 2400,
    8: 3200,
    9: 4000,
    10: 4800,
    11: 6400,
    12: 8000,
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

PERMISSION_HINT = (
    "Permission denied to the mouse. Install the udev rule once, then reconnect it:\n"
    "  sudo install -m 644 90-m8mouse.rules /etc/udev/rules.d/\n"
    "  sudo udevadm control --reload-rules && sudo udevadm trigger"
)


class BackendError(Exception):
    """Base class for errors the UI can show safely."""


class ToolMissing(BackendError):
    """m8mouse is not installed or not on PATH."""


class DeviceNotFound(BackendError):
    """No mouse with VID:PID 1bcf:08a0 is present."""


class PermissionDenied(BackendError):
    """The mouse is present but the current user cannot open its hidraw node."""


class DeviceError(BackendError):
    """Communication or parsing failed."""


@dataclass(frozen=True)
class Config:
    active_dpi: int
    stages: tuple[int, ...]
    led: int
    speed: int

    @property
    def dpi_values(self) -> tuple[int, ...]:
        return tuple(DPI_OPTIONS.get(value, 0) for value in self.stages)


@dataclass(frozen=True)
class ApplyResult:
    before: Config
    applied: Config
    verified: Config


_ACTIVE_DPI_RE = re.compile(r"^\s*DPI Mode\s*:\s*(\d+)\s*$", re.MULTILINE)
_STAGE_RE = re.compile(r"DPI\s+(\d+)\s*\[\s*(\d+)(?:\s*\(\s*\d+\s*\))?\s*\]")
_LED_RE = re.compile(
    r"^\s*LED Mode\s*:\s*(\d+)(?:\s*\([^)]*\))?\s*$", re.MULTILINE
)
_SPEED_RE = re.compile(r"^\s*LED Speed\s*:\s*(\d+)\s*$", re.MULTILINE)


def parse_config(output: str) -> Config:
    """Parse the last state block printed by ``m8mouse``.

    Raises DeviceError if the output does not contain a complete, valid state.
    """
    active = _ACTIVE_DPI_RE.findall(output)
    led = _LED_RE.findall(output)
    speed = _SPEED_RE.findall(output)
    if not active or not led or not speed:
        raise DeviceError("Could not read a complete configuration from m8mouse.")

    stage_matches = _STAGE_RE.findall(output)
    stages: dict[int, int] = {}
    for stage, value in stage_matches:
        stages[int(stage)] = int(value)
    if sorted(stages) != [1, 2, 3, 4, 5, 6]:
        raise DeviceError("Could not read all six DPI stages from m8mouse.")

    config = Config(
        active_dpi=int(active[-1]),
        stages=tuple(stages[i] for i in range(1, 7)),
        led=int(led[-1]),
        speed=int(speed[-1]),
    )
    if not 1 <= config.active_dpi <= 6:
        raise DeviceError(f"Unexpected active DPI stage: {config.active_dpi}")
    if not 1 <= config.led <= len(LED_MODES):
        raise DeviceError(f"Unexpected LED mode: {config.led}")
    if config.speed not in SPEEDS:
        raise DeviceError(f"Unexpected LED speed: {config.speed}")
    if any(value not in DPI_OPTIONS for value in config.stages):
        raise DeviceError("A DPI stage reported an unsupported value.")
    return config


def find_m8mouse() -> str:
    tool = shutil.which("m8mouse")
    if tool:
        return tool
    if Path("/usr/local/bin/m8mouse").is_file():
        return "/usr/local/bin/m8mouse"
    raise ToolMissing(
        "m8mouse not found. Install spmctrl first (see README.md)."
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


def build_args(
    *,
    active_dpi: int | None = None,
    led: int | None = None,
    speed: int | None = None,
) -> list[str]:
    """Build the exact 1-based CLI arguments accepted by m8mouse."""
    for name, value, maximum in (
        ("active_dpi", active_dpi, 6),
        ("led", led, len(LED_MODES)),
        ("speed", speed, len(SPEEDS)),
    ):
        if value is not None and (not isinstance(value, int) or not 1 <= value <= maximum):
            raise ValueError(f"{name} must be between 1 and {maximum}")

    args: list[str] = []
    if active_dpi is not None:
        args += ["-dpi", str(active_dpi)]
    if led is not None:
        args += ["-led", str(led)]
    if speed is not None:
        args += ["-speed", str(speed)]
    if not args:
        raise ValueError("Nothing to apply")
    return args


def _run(args: list[str]) -> str:
    tool = find_m8mouse()
    try:
        process = subprocess.run(
            [tool, *args],
            capture_output=True,
            text=True,
            timeout=25,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise DeviceError("m8mouse timed out; reconnect the mouse and retry.") from exc
    except OSError as exc:
        raise ToolMissing(f"Could not run m8mouse: {exc}") from exc

    combined = f"{process.stdout}\n{process.stderr}".strip()
    if "Error initialising device" in combined:
        if is_connected():
            raise PermissionDenied(PERMISSION_HINT)
        raise DeviceNotFound(f"Mouse {VID}:{PID} is not connected.")
    if process.returncode != 0:
        snippet = combined[-500:] or "no output"
        raise DeviceError(f"m8mouse exited with status {process.returncode}: {snippet}")
    return process.stdout


def read_config() -> Config:
    return parse_config(_run([]))


def apply_config(
    *,
    active_dpi: int | None = None,
    led: int | None = None,
    speed: int | None = None,
) -> ApplyResult:
    """Apply supported settings, then re-read the mouse to verify them."""
    before = read_config()
    applied = parse_config(_run(build_args(active_dpi=active_dpi, led=led, speed=speed)))
    verified = read_config()
    return ApplyResult(before=before, applied=applied, verified=verified)
