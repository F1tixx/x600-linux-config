# HXSJ X600 Linux Configuration

A native GUI for configuring the **HXSJ X600** gaming mouse (`1bcf:08a0`) on Fedora/Linux. It replaces the Windows-only utility and talks to the mouse over its HID feature-report protocol using a bundled helper built from [`spmctrl`](https://github.com/jdev082/spmctrl)'s MIT-licensed code. The GUI itself never runs as root.

> The proprietary Windows `X600 Mouse software.exe` is **not** included in this repository (no redistribution permission). It is not needed.

## What it can do

| Setting | Read | Write |
| --- | :---: | :---: |
| Active DPI stage (1–6) | ✅ | ✅ |
| The six stored DPI values (500–8000) | ✅ | ✅ |
| RGB mode (DPI, Multicolour, Rainbow, Flow, Waltz, Four Seasons, Off) | ✅ | ✅ |
| RGB speed (1–8) | ✅ | ✅ |
| Button mapping / macros / fire keys | ❌ | ❌ |

Every write patches only the bytes for the setting you changed, uploads the buffer, then reads the mouse again and refuses to report success unless the requested values came back. Unknown bytes in the configuration are copied through untouched. Nothing is written when the app starts.

The Windows app also advertises button actions, macros, fire/gun modes, LED brightness and a seventh DPI stage. Those are **not** implemented here: their memory layout is not documented and guessing byte offsets could damage the device configuration. See [docs/PROTOCOL-X600.md](docs/PROTOCOL-X600.md) for what was verified.

## Install

Tested on Fedora. You need Python 3 with PySide6, plus a C compiler and hidapi headers:

```bash
sudo dnf install python3-pip gcc pkgconf-pkg-config hidapi-devel libusb1-devel
python3 -m pip install --user PySide6
git clone https://github.com/F1tixx/x600-linux-config.git
cd x600-linux-config
./install.sh
```

`install.sh` builds `tools/x600-io`, asks for `sudo` **once** to install the udev rule, and adds a desktop launcher. Unplug and reconnect the mouse afterwards. Launch it as your normal user:

```bash
./run.sh
```

The window has three tabs:

- **Overview** — an original vector illustration of the mouse with live RGB accents, and a summary of the current settings.
- **DPI stages** — six editable DPI values with bar previews, plus the active-stage selector.
- **Lighting** — mode and speed controls with an animated preview.
- **Buttons** — read-only view of the Mode A / Mode B button actions stored on the mouse. Editing is not enabled yet because the action codes are only partly documented; a wrong byte could leave a button unusable.
- **Restore original settings** (Overview) — asks for confirmation, then restores and verifies the configuration captured from this mouse during setup.

Connection status is polled every two seconds; a refresh happens automatically after a reconnect, but settings are never applied automatically.

## Troubleshooting

**"Permission denied to the mouse" / "device not found or no permission"**

The udev rule must match the `hidraw` child device. The corrected rule uses `ATTRS{}` (parent lookup), not `ATTR{}`:

```udev
SUBSYSTEMS=="usb", ATTRS{idVendor}=="1bcf", ATTRS{idProduct}=="08a0", TAG+="uaccess"
```

Reapply it and reconnect:

```bash
sudo install -m 644 90-m8mouse.rules /etc/udev/rules.d/90-m8mouse.rules
sudo udevadm control --reload-rules
sudo udevadm trigger --action=add --subsystem-match=usb
sudo udevadm trigger --action=add --subsystem-match=hidraw
```

Use `--action=add` (not a plain `trigger`) and trigger both the USB parent and the hidraw child — they get separate `uaccess` ACLs. If the mouse is re-enumerated later, run the two trigger commands again (or rerun `./install.sh`).

**"Mouse disconnected"** — check `lsusb | grep 1bcf:08a0`.

**"x600-io is missing"** — run `./tools/build.sh` from the repository root. The build needs `hidapi-libusb` headers from `hidapi-devel`.

## Tests

```bash
python3 -m unittest discover -s tests -v
```

The tests cover decoding and encoding a real captured configuration dump, checksum handling, verification, error classification and device detection; no hardware is required.

## Credits and license

Hardware protocol and HID code come from [jdev082/spmctrl](https://github.com/jdev082/spmctrl) (MIT), itself a fork of [thekhalifa/m8mouse](https://github.com/thekhalifa/m8mouse). The mouse illustration and previews are original vector drawings in this repository. This GUI is MIT licensed; see [LICENSE](LICENSE).
