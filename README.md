# HXSJ X600 Linux Configuration

A small native GUI for configuring the **HXSJ X600** gaming mouse (`1bcf:08a0`) on Fedora/Linux. It replaces the Windows-only utility by talking to the mouse through the existing open-source [`spmctrl`](https://github.com/jdev082/spmctrl) tool (`m8mouse`). The GUI itself never runs as root.

> The proprietary Windows `X600 Mouse software.exe` is **not** included in this repository (no redistribution permission). It is not needed.

## What it can do

| Setting | Read | Write |
| --- | :---: | :---: |
| Active DPI stage (1–6) | ✅ | ✅ |
| The six stored DPI values (500–8000) | ✅ | ❌ |
| RGB mode (DPI, Multicolour, Rainbow, Flow, Waltz, Four Seasons, Off) | ✅ | ✅ |
| RGB speed (1–8) | ✅ | ✅ |
| Button mapping / macros | ❌ | ❌ |

Per-stage DPI editing is not offered: `spmctrl` has no setter for it, and this project does not invent HID commands. The six stages are displayed read-only. Every write is followed by a fresh read and a verification message. Nothing is written when the app starts.

## Install

Tested on Fedora. You need:

- Python 3 with PySide6 (`python3 -m pip install --user PySide6` if missing)
- `m8mouse` from [spmctrl](https://github.com/jdev082/spmctrl)

Build `m8mouse` once:

```bash
sudo dnf install git cmake gcc make hidapi-devel libusb1-devel
git clone https://github.com/jdev082/spmctrl.git
cmake -S spmctrl -B spmctrl/build -DCMAKE_BUILD_TYPE=Release -DCMAKE_POLICY_VERSION_MINIMUM=3.5
cmake --build spmctrl/build
sudo cmake --install spmctrl/build
```

Then install this GUI:

```bash
git clone https://github.com/F1tixx/x600-linux-config.git
cd x600-linux-config
./install.sh
```

`install.sh` asks for `sudo` **once** to install the udev rule and adds a desktop launcher. Unplug and reconnect the mouse afterwards. The GUI itself runs as your normal user:

```bash
./run.sh
```

The window shows connection status, the six read-only DPI stages, the active stage selector, RGB mode/speed, and `Refresh from mouse`. Apply buttons become enabled once a configuration has been read successfully. Reads take ~1.5 s and writes ~3.2 s, so the UI shows a working state while the mouse is busy.

## Troubleshooting

**"Permission denied to the mouse" / "Error initialising device"**

The udev rule must match the `hidraw` child device. The corrected rule in this repo uses `ATTRS{}` (parent lookup), not `ATTR{}`:

```udev
SUBSYSTEMS=="usb", ATTRS{idVendor}=="1bcf", ATTRS{idProduct}=="08a0", TAG+="uaccess"
```

Reapply it and reconnect:

```bash
sudo install -m 644 90-m8mouse.rules /etc/udev/rules.d/
sudo udevadm control --reload-rules
sudo udevadm trigger --action=add
```

Use `--action=add` (not a plain `trigger`) so logind applies the `uaccess` ACL to the already-plugged USB and hidraw nodes.

**"Mouse disconnected"** — check `lsusb | grep 1bcf:08a0`. The GUI polls USB every 2 seconds and re-enables the Refresh button when the mouse returns; it never auto-applies anything.

**"m8mouse not found"** — complete the spmctrl build steps above. `/usr/local/bin/m8mouse` is also accepted.

## Tests

```bash
python3 -m unittest discover -s tests -v
```

The tests cover parsing real `m8mouse` output, command construction, error classification and device presence detection; no hardware is required.

## Credits and license

Hardware protocol and `m8mouse` come from [jdev082/spmctrl](https://github.com/jdev082/spmctrl) (MIT), itself a fork of [thekhalifa/m8mouse](https://github.com/thekhalifa/m8mouse). This GUI is MIT licensed; see [LICENSE](LICENSE).
