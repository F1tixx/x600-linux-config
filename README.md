# HXSJ X600 Linux configuration — native GUI, no Windows software, no Wine

[![tests](https://github.com/F1tixx/x600-linux-config/actions/workflows/tests.yml/badge.svg)](https://github.com/F1tixx/x600-linux-config/actions/workflows/tests.yml)
[![license: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![platform: Linux](https://img.shields.io/badge/platform-Linux-informational)](#install)
[![USB 1bcf:08a0](https://img.shields.io/badge/USB-1bcf%3A08a0-informational)](#compatibility--also-known-as)
[![latest release](https://img.shields.io/github/v/release/F1tixx/x600-linux-config)](https://github.com/F1tixx/x600-linux-config/releases/latest)
[![downloads](https://img.shields.io/github/downloads/F1tixx/x600-linux-config/total)](https://github.com/F1tixx/x600-linux-config/releases)

A native Linux GUI to configure the **HXSJ X600** gaming mouse — **without the
Windows-only utility, Wine, or any driver**. It talks to the mouse over its HID
feature-report protocol (`1bcf:08a0`) using a bundled helper built from
[`spmctrl`](https://github.com/jdev082/spmctrl)'s MIT-licensed code. Set the DPI
stages, RGB lighting and both button maps, and back up or restore the whole
configuration; every write is read back and verified. The GUI itself never runs as
root.

> The proprietary Windows `X600 Mouse software.exe` is **not** included in this repository (no redistribution permission). It is not needed.

## What it can do

| Setting | Read | Write |
| --- | :---: | :---: |
| Active DPI stage (1–6) | ✅ | ✅ |
| The six stored DPI values (500–8000) | ✅ | ✅ |
| RGB mode (DPI, Multicolour, Rainbow, Flow, Waltz, Four Seasons, Off) | ✅ | ✅ |
| RGB brightness (All / Half) and on/off | ✅ | ✅ |
| RGB speed (1–8) | ✅ | ✅ |
| Button mapping, Mode A and Mode B | ✅ | ✅ |
| Full configuration backup / restore | ✅ | ✅ |
| Macros, fire-key timing, gun modes | ❌ | ❌ |

Every write patches only the bytes for the setting you changed, recomputes the two
firmware checksums, uploads the buffer, then reads the mouse again and refuses to
report success unless the requested values came back. Unknown bytes in the
configuration are copied through untouched. Nothing is written when the app starts.

The Windows app also has a macro editor, fire-key timing and a configurable DPI
stage count. Those are **not** implemented: macro storage uses a separate
transport we have not cracked, the fire-key fields are still undocumented, and
the stage-count byte was not isolated. See
[docs/PROTOCOL-X600.md](docs/PROTOCOL-X600.md) for exactly what was verified.

## Screenshots

**Overview** — the mouse illustration, live RGB accents, current settings and backup/restore.

![Overview tab](docs/img/overview.png)

**DPI stages** — six editable DPI values, bar previews and the active-stage selector.

![DPI stages tab](docs/img/dpi.png)

**Buttons** — editable Mode A / Mode B maps with readable action names.

![Buttons tab](docs/img/buttons.png)

## Compatibility / also known as

- **HXSJ X600** gaming mouse, USB `1bcf:08a0`. `lsusb` labels the same hardware
  *"Sunplus Innovation Technology … Gaming mouse [Philips SPK9304]"*, so it is also
  sold as the **Sunplus / Philips SPK9304**. If `lsusb | grep 1bcf:08a0` matches, this
  tool targets your mouse.
- Tested on Fedora against the hardware above. Other firmware revisions and rebrands of
  the same USB ID are untested.

## Install

Tested on Fedora. You need Python 3 with PySide6, plus a C compiler and hidapi headers:

```bash
sudo dnf install python3-pip gcc pkgconf-pkg-config hidapi-devel libusb1-devel
python3 -m pip install --user PySide6
git clone https://github.com/F1tixx/x600-linux-config.git
cd x600-linux-config
./install.sh
```

Prefer a packaged source tarball? Download `x600-linux-config-0.3.1.tar.gz` from [Releases](https://github.com/F1tixx/x600-linux-config/releases) and unpack it instead of `git clone`.

`install.sh` builds `tools/x600-io`, asks for `sudo` **once** to install the udev rule, and adds a desktop launcher. Unplug and reconnect the mouse afterwards. Launch it as your normal user:

```bash
./run.sh
```

The window has four tabs:

- **Overview** — an original vector illustration of the mouse with live RGB accents, a summary of the current settings, and full-config backup/restore.
- **DPI stages** — six editable DPI values with bar previews, plus the active-stage selector.
- **Lighting** — mode, on/off, brightness and speed with an animated preview.
- **Buttons** — editable Mode A / Mode B button maps. Pick a mouse button, key combo, media/browser key, special action or base macro, or type a raw three-byte code. The left button is locked because the firmware needs it.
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

The tests cover decoding and encoding a real captured configuration dump, checksum handling, verification, error classification and device detection; no hardware is required. For a real-device checklist, see [docs/LINUX-TESTING.md](docs/LINUX-TESTING.md).

## FAQ

**Is there a Linux driver or a Linux version of the HXSJ X600 software?**
There is no kernel driver and none is needed. The mouse is a standard HID device; this
userspace GUI speaks its HID feature-report protocol to change DPI, lighting and
buttons.

**Does it work without the Windows software or Wine?**
Yes. The vendor tool and Wine are neither used nor required.

**Do I need root?**
Only once — to install the udev rule that lets your user open the mouse. The GUI itself
runs as your normal user, never as root.

**Which mouse does it support?**
The HXSJ X600, USB `1bcf:08a0` (also sold as the Sunplus / Philips SPK9304). Check with
`lsusb | grep 1bcf:08a0`.

**Can it brick the mouse?**
No case is known: the configuration is stored separately from the firmware. Back up
first from the Overview tab; restoring the saved 258-byte dump — or the vendor tool —
recovers it.

**Does it support macros, fire-key timing or the DPI stage count?**
No. Those are documented gaps; see [docs/PROTOCOL-X600.md](docs/PROTOCOL-X600.md).

## Disclaimer

Reverse-engineering project for **interoperability**. Not affiliated with HXSJ, Sunplus
or Philips; the vendor software is not distributed here. Writing to the mouse can leave
it in an odd state — keep a backup and the vendor tool as a fallback.

## Credits and license

Hardware protocol and HID code come from [jdev082/spmctrl](https://github.com/jdev082/spmctrl) (MIT), itself a fork of [thekhalifa/m8mouse](https://github.com/thekhalifa/m8mouse). The mouse illustration and previews are original vector drawings in this repository. This GUI is MIT licensed; see [LICENSE](LICENSE).
