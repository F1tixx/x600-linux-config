#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"

if ! python3 -c 'import PySide6' >/dev/null 2>&1; then
    echo "PySide6 is not installed. Installing it for your user..."
    python3 -m pip install --user PySide6
fi

if ! command -v gcc >/dev/null 2>&1 || ! pkg-config --exists hidapi-libusb; then
    echo "Build tools for the bundled HID helper are missing. Install them with:" >&2
    echo "  sudo dnf install gcc make pkgconf-pkg-config hidapi-devel libusb1-devel" >&2
    exit 1
fi
echo "Building the bundled HID helper..."
tools/build.sh

SUDO=""
if [ "$(id -u)" -ne 0 ]; then
    SUDO="sudo"
fi

echo "Installing the udev rule (one-time, needs sudo)..."
$SUDO install -m 644 "$ROOT/90-m8mouse.rules" /etc/udev/rules.d/90-m8mouse.rules
$SUDO udevadm control --reload-rules
# --action=add is needed so logind applies uaccess ACLs to already-plugged devices.
# Trigger both nodes: the USB parent and the hidraw child get separate ACLs.
$SUDO udevadm trigger --action=add --subsystem-match=usb || true
$SUDO udevadm trigger --action=add --subsystem-match=hidraw || true
echo "Udev rule installed. The mouse should now work without sudo."

mkdir -p "$HOME/.local/share/applications"
cat > "$HOME/.local/share/applications/x600-linux-config.desktop" <<EOF
[Desktop Entry]
Name=HXSJ X600 Configuration
Comment=Configure the HXSJ X600 gaming mouse on Linux
Exec=$ROOT/run.sh
Icon=input-mouse
Terminal=false
Type=Application
Categories=Utility;Settings;
EOF

echo "Done. Launch with: $ROOT/run.sh"
