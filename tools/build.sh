#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
gcc ${CFLAGS:--O2 -Wall -Wextra} -Ithird_party/spmctrl \
    -o tools/x600-io \
    tools/x600-io.c third_party/spmctrl/m8mouse.c third_party/spmctrl/log.c \
    $(pkg-config --cflags --libs hidapi-libusb)
echo "built tools/x600-io"
