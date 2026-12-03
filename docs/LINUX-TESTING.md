# Testing on a real Linux machine

This is the checklist for verifying the GUI and the write path on hardware.
The mouse must be plugged in, and you need the repository checked out.

## 1. Build and unit tests

```bash
sudo dnf install python3-pip gcc pkgconf-pkg-config hidapi-devel libusb1-devel
python3 -m pip install --user PySide6
./tools/build.sh
python3 -m unittest discover -s tests -v
```

Expected: `OK` (the sysfs-prefix test only runs on Linux, so nothing is skipped
there). If `PySide6` is missing the GUI cannot start; the tests do not need it.

## 2. udev and permissions

```bash
./install.sh
# unplug and replug the mouse, then:
./run.sh
```

`lsusb | grep 1bcf:08a0` should show the mouse, and the status label should say
"Mouse connected" without running the GUI as root.

## 3. Automated reversible write test

```bash
python3 tools/dev/hardware_check.py
```

It saves `x600-backup.hex` in the current directory, writes the existing button
maps back unchanged, changes the LED speed, verifies both, then restores the
original report. Expected last line: `PASS`. If it prints `RESTORE MISMATCH`,
unplug/replug the mouse and use **Restore from file…** in the GUI with the
backup.

## 4. GUI checklist

- **Overview** — summary matches the Windows tool; backup saves a 258-byte hex
  file; restore asks for confirmation and reloads the values.
- **DPI stages** — each of the six stages shows the expected DPI; changing the
  active stage survives a refresh and a replug.
- **Lighting** — mode, on/off, brightness and speed apply and survive a refresh.
  The "Off" mode disables the LEDs.
- **Buttons** — both maps load with readable names. Change one non-left button,
  apply, refresh, and confirm the new action. Restore the original afterwards.
  The left button must stay locked.
- **Left click** — still clicks after all writes. Do not assign the left button
  in the vendor tool or the firmware shows a modal and needs a restart.

## 5. What to report back

- Fedora version and kernel (`uname -r`).
- `python3 -m unittest discover -s tests -v` output.
- `hardware_check.py` output.
- A copy of the backup dump (remove it first if you do not want to share it).
- Any GUI error text, plus `dmesg | tail -30` after a failure.
