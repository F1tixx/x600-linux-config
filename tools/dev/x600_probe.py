#!/usr/bin/env python3
"""Raw HID probe for the HXSJ X600 (1bcf:08a0).

This is a development / reverse-engineering harness, not part of the shipped
application. It speaks the same SPCP19X feature-report protocol as spmctrl's
``m8mouse`` code, but through Python's ``hidapi`` bindings, so it works on
Linux *and* Windows. That makes it possible to dump, patch and restore the
mouse's configuration while using the vendor Windows app as an oracle.

Protocol recap (8-byte feature reports, report id 0x04):

* handshake        04 01 ...  ->  04 a6 ... cc
                   04 03 ...  ->  04 aa 0e fd ... cc
* download start   04 04 36 00 02 ... / 04 05 ... / 04 04 00 00 ff ...
* download         04 05 ...        x N, payload in bytes 1..6 of the response
* upload start     04 06 00 00 ff ...
* upload           04 07 <6 bytes>  x N, device echoes bytes 2..7 as 1..6
* hangup           04 08 ... / 04 02 ...
"""

from __future__ import annotations

import argparse
import sys
import time

import hid  # type: ignore

VID = 0x1BCF
PID = 0x08A0
RID = 0x04
PKT = 8
PAYLOAD = PKT - 2  # 6 data bytes per packet
DELAY_S = 0.014
TRANSFER_ROUNDS = 43  # 43 * 6 = 258 bytes, the configuration report

HANDSHAKE = [
    (bytes([RID, 0x01, 0, 0, 0, 0, 0, 0]), bytes([RID, 0xA6, 0, 0, 0, 0, 0, 0xCC])),
    (bytes([RID, 0x03, 0, 0, 0, 0, 0, 0]), bytes([RID, 0xAA, 0x0E, 0xFD, 0, 0, 0, 0xCC])),
]
DOWNLOAD_START = [
    (bytes([RID, 0x04, 0x36, 0x00, 0x02, 0, 0, 0]), bytes([RID, 0xAA, 0x0E, 0xFD, 0, 0, 0, 0xCC])),
    (bytes([RID, 0x05, 0, 0, 0, 0, 0, 0]), bytes([RID, 0xFF, 0xFF, 0, 0, 0, 0, 0xCC])),
    (bytes([RID, 0x04, 0x00, 0x00, 0xFF, 0, 0, 0]), bytes([RID, 0xFF, 0xFF, 0, 0, 0, 0, 0xCC])),
]
DOWNLOAD_OUT = bytes([RID, 0x05, 0, 0, 0, 0, 0, 0])
UPLOAD_START = [(bytes([RID, 0x06, 0x00, 0x00, 0xFF, 0, 0, 0]),
                 bytes([RID, 0xAA, 0x0E, 0xFD, 0, 0, 0, 0xCC]))]
UPLOAD_OUT = bytes([RID, 0x07, 0, 0, 0, 0, 0, 0])
HANGUP = [
    (bytes([RID, 0x08, 0, 0, 0, 0, 0, 0]), bytes([RID, 0xFD, 0xFF, 0xFF, 0, 0, 0, 0xCC])),
    (bytes([RID, 0x02, 0, 0, 0, 0, 0, 0]), bytes([RID, 0xFC, 0, 0, 0x01, 0, 0, 0xCC])),
]

TERM_OK = 0xCC
TERM_END = 0xEE


def hexs(data: bytes) -> str:
    return " ".join(f"{b:02X}" for b in data)


class ProbeError(RuntimeError):
    pass


class Probe:
    def __init__(self, path: bytes | None = None, verbose: bool = False):
        self.verbose = verbose
        self.dev = hid.device()
        self.path = path or self._pick_path()
        self.dev.open_path(self.path)
        self.dev.set_nonblocking(0)
        self._log(f"opened {self.path!r}")

    @staticmethod
    def _pick_path() -> bytes:
        candidates = hid.enumerate(VID, PID)
        if not candidates:
            raise ProbeError(f"no HID device {VID:04x}:{PID:04x} found")
        # The vendor collection is usage page 0xff00 / 0xff01. Prefer those so
        # we never poke the boot-mouse or keyboard interfaces.
        def rank(entry: dict) -> int:
            page = entry.get("usage_page") or 0
            return {0xFF00: 0, 0xFF01: 1}.get(page, 2)

        candidates.sort(key=rank)
        for entry in candidates:
            if rank(entry) < 2:
                return entry["path"]
        raise ProbeError("device present but no vendor-defined HID collection found")

    def close(self) -> None:
        try:
            self.dev.close()
        except Exception:
            pass

    def _log(self, message: str) -> None:
        if self.verbose:
            print(f"# {message}", file=sys.stderr)

    def xfer(self, packet: bytes, expect: bytes | None = None, label: str = "") -> bytes:
        if len(packet) != PKT:
            raise ProbeError(f"packet must be {PKT} bytes, got {len(packet)}")
        sent = self.dev.send_feature_report(packet)
        if sent != PKT:
            raise ProbeError(f"short feature write ({sent} bytes) for {label or hexs(packet)}")
        time.sleep(DELAY_S)
        reply = bytes(self.dev.get_feature_report(RID, PKT))
        if len(reply) != PKT:
            raise ProbeError(f"short feature read ({len(reply)} bytes) for {label}")
        self._log(f"{label}: OUT {hexs(packet)}  IN {hexs(reply)}")
        if expect is not None and reply != expect:
            self._log(f"{label}: reply differs from the textbook answer")
        return reply

    # -- protocol steps -------------------------------------------------
    def handshake(self) -> None:
        for packet, expect in HANDSHAKE:
            self.xfer(packet, expect, "handshake")

    def download(self, rounds: int = TRANSFER_ROUNDS) -> tuple[bytes, bool]:
        """Read ``rounds * 6`` bytes. Returns (memory, terminated_early)."""
        for packet, expect in DOWNLOAD_START:
            self.xfer(packet, expect, "download-start")
        memory = bytearray()
        terminated = False
        for index in range(rounds):
            reply = self.xfer(DOWNLOAD_OUT, None, f"download[{index}]")
            if reply[PKT - 1] == TERM_END:
                terminated = True
                self._log(f"device terminated download after {index} packets")
                break
            memory += reply[1:PAYLOAD + 1]
        return bytes(memory), terminated

    def upload(self, memory: bytes, rounds: int | None = None) -> None:
        if rounds is None:
            rounds = max(TRANSFER_ROUNDS, (len(memory) + PAYLOAD - 1) // PAYLOAD)
        for packet, expect in UPLOAD_START:
            self.xfer(packet, expect, "upload-start")
        padded = memory + bytes(max(0, rounds * PAYLOAD - len(memory)))
        index = 0
        for round_index in range(rounds):
            packet = bytearray(UPLOAD_OUT)
            packet[2:PKT] = padded[index:index + PAYLOAD]
            index += PAYLOAD
            reply = self.xfer(bytes(packet), None, f"upload[{round_index}]")
            if reply[1:PAYLOAD + 1] != bytes(packet[2:PKT]):
                raise ProbeError(f"upload echo mismatch at packet {round_index}: "
                                 f"sent {hexs(bytes(packet[2:PKT]))} got {hexs(reply[1:PKT])}")

    def hangup(self) -> None:
        for packet, expect in HANGUP:
            reply = self.xfer(packet, expect, "hangup")
            if reply[PKT - 1] != TERM_OK:
                self._log("hangup reply was not terminated; asking once more")
                reply = self.xfer(packet, expect, "hangup-again")

    def read_memory(self, rounds: int = TRANSFER_ROUNDS) -> tuple[bytes, bool]:
        self.handshake()
        try:
            return self.download(rounds)
        finally:
            self.hangup()

    def write_memory(self, memory: bytes) -> None:
        self.handshake()
        try:
            self.upload(memory)
        finally:
            self.hangup()


def read_hex_file(path: str) -> bytes:
    text = open(path, "r", encoding="ascii").read()
    text = "".join(ch for ch in text if ch in "0123456789abcdefABCDEF")
    if len(text) % 2:
        raise ProbeError("hex file has an odd number of digits")
    return bytes.fromhex(text)


def cmd_dump(args: argparse.Namespace) -> int:
    probe = Probe(verbose=args.verbose)
    try:
        memory, terminated = probe.read_memory(args.rounds)
    finally:
        probe.close()
    print(memory.hex())
    print(f"# {len(memory)} bytes"
          + (" (device terminated early)" if terminated else ""), file=sys.stderr)
    if args.out:
        with open(args.out, "wb") as handle:
            handle.write(memory)
        print(f"# wrote {args.out}", file=sys.stderr)
    return 0


def cmd_load(args: argparse.Namespace) -> int:
    memory = read_hex_file(args.file)
    probe = Probe(verbose=args.verbose)
    try:
        before, _ = probe.read_memory(args.rounds)
        if len(memory) < len(before):
            memory = memory + before[len(memory):]
        if len(memory) != len(before):
            print(f"# warning: uploading {len(memory)} bytes, device reports {len(before)}",
                  file=sys.stderr)
        probe.write_memory(memory)
        after, _ = probe.read_memory(args.rounds)
    finally:
        probe.close()
    if after != memory[:len(after)]:
        for index, (want, got) in enumerate(zip(memory, after)):
            if want != got:
                print(f"# mismatch at 0x{index:02x}: wrote {want:02X} read {got:02X}",
                      file=sys.stderr)
        print("# verification FAILED", file=sys.stderr)
        return 1
    print(after.hex())
    print(f"# verified {len(after)} bytes", file=sys.stderr)
    return 0


def cmd_patch(args: argparse.Namespace) -> int:
    memory = bytearray(read_hex_file(args.file))
    probe = Probe(verbose=args.verbose)
    try:
        current, _ = probe.read_memory(args.rounds)
        if len(memory) != len(current):
            print(f"# patch file is {len(memory)} bytes, device is {len(current)}",
                  file=sys.stderr)
            return 2
        changed = [(i, current[i], memory[i]) for i in range(len(memory)) if current[i] != memory[i]]
        for index, old, new in changed:
            print(f"# 0x{index:02X}: {old:02X} -> {new:02X}", file=sys.stderr)
        probe.write_memory(bytes(memory))
        after, _ = probe.read_memory(args.rounds)
    finally:
        probe.close()
    if after != bytes(memory):
        print("# verification FAILED", file=sys.stderr)
        return 1
    print(after.hex())
    print(f"# applied {len(changed)} byte change(s)", file=sys.stderr)
    return 0


def cmd_raw(args: argparse.Namespace) -> int:
    if not args.yes:
        print("refusing to send raw packets without --yes", file=sys.stderr)
        return 2
    packet = bytes.fromhex(args.hex)
    probe = Probe(verbose=True)
    try:
        reply = probe.xfer(packet, None, "raw")
    finally:
        probe.close()
    print(reply.hex())
    return 0


def cmd_info(_: argparse.Namespace) -> int:
    for entry in hid.enumerate(VID, PID):
        print(f"{entry.get('path')!r} usage_page=0x{entry.get('usage_page', 0):04x} "
              f"usage=0x{entry.get('usage', 0):04x} interface={entry.get('interface_number')}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-v", "--verbose", action="store_true", help="log every packet")
    sub = parser.add_subparsers(dest="command", required=True)

    dump = sub.add_parser("dump", help="read the configuration buffer")
    dump.add_argument("--rounds", type=int, default=TRANSFER_ROUNDS,
                      help=f"packets to read (default {TRANSFER_ROUNDS} = 258 bytes)")
    dump.add_argument("--out", help="also write the raw bytes to this file")
    dump.set_defaults(func=cmd_dump)

    load = sub.add_parser("load", help="write a hex file and verify it")
    load.add_argument("file")
    load.add_argument("--rounds", type=int, default=TRANSFER_ROUNDS)
    load.set_defaults(func=cmd_load)

    patch = sub.add_parser("patch", help="apply a full-size buffer, showing changed bytes")
    patch.add_argument("file")
    patch.add_argument("--rounds", type=int, default=TRANSFER_ROUNDS)
    patch.set_defaults(func=cmd_patch)

    raw = sub.add_parser("raw", help="send one raw feature report")
    raw.add_argument("hex")
    raw.add_argument("--yes", action="store_true")
    raw.set_defaults(func=cmd_raw)

    info = sub.add_parser("info", help="list HID collections")
    info.set_defaults(func=cmd_info)

    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except ProbeError as exc:
        print(f"x600_probe: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
