"""Button action codes for the X600.

Every button action is three bytes. The first byte selects the family:

``0x01`` mouse button, ``byte1`` is the button bit.
``0x02`` keyboard key, ``byte1`` is a modifier mask, ``byte2`` is the USB HID
         usage id. Media and browser keys use the same family.
``0x0C`` macro slot, ``byte1``/``byte2`` select the slot.
Everything else is a fixed "special" action.

The table was recovered by writing candidate codes to the mouse and reading the
action names the vendor tool renders, so it is authoritative for this device.
"""

from __future__ import annotations

MODIFIERS = {0x01: "Ctrl", 0x02: "Shift", 0x04: "Alt", 0x08: "Win"}

MOUSE_BUTTONS = {
    0x01: "Left click",
    0x02: "Right click",
    0x04: "Middle click",
    0x08: "Back",
    0x10: "Forward",
}

SPECIALS = {
    (0x00, 0x00, 0x00): "Key Off",
    (0x05, 0x00, 0x00): "DPI Loop",
    (0x07, 0x00, 0x00): "DPI +",
    (0x08, 0x00, 0x00): "DPI -",
    (0x09, 0x00, 0x00): "LED ON/OFF",
    (0x0A, 0x00, 0x00): "AIM",
    (0x0D, 0x00, 0x00): "Gun Key Fn",
    (0x0F, 0x00, 0x00): "Key Mode Switch",
    (0x10, 0x00, 0x00): "LED Mode",
    (0x03, 0x01, 0x8A): "E-Mail",
    (0x03, 0x01, 0x92): "Calculator",
    (0x03, 0x01, 0x94): "My Computer",
}

# Standard USB HID keyboard/keypad usages. Names follow the vendor tool where
# it has one, otherwise the usual HID name.
KEYS = {
    0x04: "A", 0x05: "B", 0x06: "C", 0x07: "D", 0x08: "E", 0x09: "F",
    0x0A: "G", 0x0B: "H", 0x0C: "I", 0x0D: "J", 0x0E: "K", 0x0F: "L",
    0x10: "M", 0x11: "N", 0x12: "O", 0x13: "P", 0x14: "Q", 0x15: "R",
    0x16: "S", 0x17: "T", 0x18: "U", 0x19: "V", 0x1A: "W", 0x1B: "X",
    0x1C: "Y", 0x1D: "Z",
    0x1E: "1", 0x1F: "2", 0x20: "3", 0x21: "4", 0x22: "5", 0x23: "6",
    0x24: "7", 0x25: "8", 0x26: "9", 0x27: "0",
    0x28: "Enter", 0x29: "Esc", 0x2A: "Backspace", 0x2B: "Tab",
    0x2C: "Space", 0x2D: "-", 0x2E: "=", 0x2F: "[", 0x30: "]", 0x31: "\\",
    0x32: "#", 0x33: ";", 0x34: "'", 0x35: "`", 0x36: ",", 0x37: ".",
    0x38: "/", 0x39: "Caps Lock",
    0x3A: "F1", 0x3B: "F2", 0x3C: "F3", 0x3D: "F4", 0x3E: "F5",
    0x3F: "F6", 0x40: "F7", 0x41: "F8", 0x42: "F9", 0x43: "F10",
    0x44: "F11", 0x45: "F12",
    0x46: "Print Screen", 0x47: "Scroll Lock", 0x48: "Pause",
    0x49: "Insert", 0x4A: "Home", 0x4B: "Page Up", 0x4C: "Delete",
    0x4D: "End", 0x4E: "Page Down",
    0x4F: "Right arrow", 0x50: "Left arrow", 0x51: "Down arrow",
    0x52: "Up arrow", 0x53: "Num Lock",
    0x54: "Numpad /", 0x55: "Numpad *", 0x56: "Numpad -", 0x57: "Numpad +",
    0x58: "Numpad Enter", 0x59: "Numpad 1", 0x5A: "Numpad 2",
    0x5B: "Numpad 3", 0x5C: "Numpad 4", 0x5D: "Numpad 5", 0x5E: "Numpad 6",
    0x5F: "Numpad 7", 0x60: "Numpad 8", 0x61: "Numpad 9", 0x62: "Numpad 0",
    0x63: "Numpad .",
    0x64: "ISO \\", 0x65: "Menu", 0x67: "Numpad =",
    0x68: "F13", 0x69: "F14", 0x6A: "F15", 0x6B: "F16", 0x6C: "F17",
    0x6D: "F18", 0x6E: "F19", 0x6F: "F20", 0x70: "F21", 0x71: "F22",
    0x72: "F23", 0x73: "F24",
    0x74: "Execute", 0x75: "Help", 0x76: "Menu", 0x77: "Select",
    0x78: "Stop", 0x79: "Again", 0x7A: "Undo", 0x7B: "Cut", 0x7C: "Copy",
    0x7D: "Paste", 0x7E: "Find", 0x7F: "Mute", 0x80: "Volume +",
    0x81: "Volume -",
    0x9C: "Clear",
    0xC0: "Media: next track", 0xC1: "Media: previous track",
    0xC2: "Media: stop", 0xC3: "Media: play/pause", 0xC4: "Media: mute",
    0xC5: "Media: volume +", 0xC6: "Media: volume -",
    0xC7: "Launch mail", 0xC8: "Browser: search", 0xC9: "Browser: home",
    0xCA: "Browser: back", 0xCB: "Browser: forward",
    0xCC: "Browser: stop", 0xCD: "Browser: refresh",
    0xCE: "Browser: favourites", 0xD1: "Media select",
    0xE0: "Left Ctrl", 0xE1: "Left Shift", 0xE2: "Left Alt",
    0xE3: "Left Win", 0xE4: "Right Ctrl", 0xE5: "Right Shift",
    0xE6: "Right Alt", 0xE7: "Right Win",
}

# Combos that people actually bind. Everything else can be typed as a raw code.
COMBOS = [
    (0x01, 0x04), (0x01, 0x06), (0x01, 0x16), (0x01, 0x1A), (0x01, 0x1D),
    (0x01, 0x15), (0x01, 0x12), (0x01, 0x0B), (0x01, 0x29),
    (0x02, 0x2B), (0x02, 0x2C), (0x02, 0x28),
    (0x04, 0x2B), (0x04, 0x3D), (0x04, 0x1B),
    (0x08, 0x07), (0x08, 0x08), (0x08, 0x0F), (0x08, 0x15),
    (0x03, 0x29), (0x03, 0x15),
    (0x05, 0x29),
]

# Onboard base macros, as named by the vendor picker. There are more slots in
# the firmware, but these are the ones whose codes were confirmed.
BASE_MACROS = {
    (0x01, 0x01): "AKM",
    (0x02, 0x02): "M16",
    (0x04, 0x04): "UMP9",
    (0x05, 0x05): "SCAR-L",
    (0x06, 0x06): "5.56mm Fire",
    (0x06, 0x07): "5.56mm Fire (alt)",
    (0x08, 0x08): "7.62mm Fire",
}


def modifier_name(mask: int) -> str:
    return "+".join(name for bit, name in MODIFIERS.items() if mask & bit)


def decode_action(action: int, value: int, extra: int) -> str:
    """Turn a three-byte action into a human readable name."""
    if action == 0x01 and extra == 0x00 and value in MOUSE_BUTTONS:
        return MOUSE_BUTTONS[value]
    if action == 0x02 and value & ~0x0F == 0:
        key = KEYS.get(extra, f"key 0x{extra:02X}")
        prefix = modifier_name(value)
        return f"{prefix}+{key}" if prefix else key
    if action == 0x0C:
        return BASE_MACROS.get((value, extra), f"Macro slot {value + 1}")
    named = SPECIALS.get((action, value, extra))
    if named:
        return named
    return f"Custom {action:02X} {value:02X} {extra:02X}"


def action_table() -> list[tuple[str, bytes]]:
    """Every action the GUI offers, as (label, three bytes)."""
    items: list[tuple[str, bytes]] = []
    for bit, name in MOUSE_BUTTONS.items():
        items.append((f"Mouse: {name}", bytes((0x01, bit, 0x00))))
    for code, name in SPECIALS.items():
        items.append((f"Special: {name}", bytes(code)))
    for mask, key in COMBOS:
        name = "Desktop (Win+D)" if (mask, key) == (0x08, 0x07) else decode_action(0x02, mask, key)
        items.append((f"Key: {name}", bytes((0x02, mask, key))))
    for usage, name in KEYS.items():
        if 0xE0 <= usage <= 0xE7:
            continue
        items.append((f"Key: {name}", bytes((0x02, 0x00, usage))))
    for (value, extra), name in BASE_MACROS.items():
        items.append((f"Macro: {name}", bytes((0x0C, value, extra))))
    return items
