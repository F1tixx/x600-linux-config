import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from x600ctl import backend

BASELINE = Path(__file__).parent / "fixtures" / "baseline.hex"
RAW = bytes.fromhex(BASELINE.read_text().strip())


class DecodeTests(unittest.TestCase):
    def test_decodes_real_dump(self):
        config = backend.decode(RAW)
        self.assertEqual(config.active_dpi, 6)
        self.assertEqual(config.stages, (3, 4, 5, 7, 9, 1))
        self.assertEqual(config.dpi_values, (1200, 1600, 2000, 3200, 4800, 800))
        self.assertEqual(config.led, 6)
        self.assertEqual(config.speed, 2)
        self.assertTrue(config.led_enabled)
        self.assertEqual(config.brightness, "all")
        self.assertEqual(config.raw, RAW)

    def test_rejects_bad_active_checksum(self):
        broken = bytearray(RAW)
        broken[backend.ACTIVE_DPI_ADDR + 1] ^= 0x01
        with self.assertRaises(backend.DeviceError):
            backend.decode(bytes(broken))

    def test_rejects_bad_led_checksum(self):
        broken = bytearray(RAW)
        broken[backend.LED_ADDR + 1] ^= 0x01
        with self.assertRaises(backend.DeviceError):
            backend.decode(bytes(broken))

    def test_rejects_short_report(self):
        with self.assertRaises(backend.DeviceError):
            backend.decode(RAW[:10])


class EncodeTests(unittest.TestCase):
    def test_stage_writes_only_touch_stage_bytes(self):
        patched = backend.encode(RAW, stages=(8, 8, 8, 8, 8, 8))
        changed = [i for i in range(len(RAW)) if RAW[i] != patched[i]]
        self.assertEqual(changed, [*range(0x06, 0x0C), 0x2F])
        self.assertEqual(backend.decode(patched).stages, (8,) * 6)

    def test_checksums_are_recomputed(self):
        patched = backend.encode(RAW, stages=(11, 11, 11, 11, 11, 11))
        self.assertEqual(patched[0x2F], (sum(patched[0x00:0x2F]) & 0xFF) ^ 0x5A)
        self.assertEqual(patched[0x76], (sum(patched[0x40:0x76]) & 0xFF) ^ 0x5A)

    def test_led_status_and_brightness(self):
        patched = backend.encode(RAW, led_enabled=False, brightness="half")
        config = backend.decode(patched)
        self.assertFalse(config.led_enabled)
        self.assertEqual(config.brightness, "half")
        self.assertEqual(patched[0x32] & backend.LED_STATUS_BIT, backend.LED_STATUS_BIT)
        self.assertEqual(patched[0x03] & backend.BRIGHTNESS_BIT, 0)

    def test_active_stage_keeps_complement(self):
        patched = backend.encode(RAW, active_dpi=3)
        self.assertEqual(patched[0x30], 0x02)
        self.assertEqual(patched[0x31], 0xFD)
        self.assertEqual(backend.decode(patched).active_dpi, 3)

    def test_led_and_speed_keep_complement(self):
        patched = backend.encode(RAW, led=5, speed=8)
        self.assertEqual(patched[0x32], 0x05 | (8 - 8) << 5)
        self.assertEqual(patched[0x33], 0xFA)
        config = backend.decode(patched)
        self.assertEqual((config.led, config.speed), (5, 8))

    def test_partial_led_write_preserves_other_field(self):
        patched = backend.encode(RAW, speed=1)
        config = backend.decode(patched)
        self.assertEqual(config.led, 6)
        self.assertEqual(config.speed, 1)

    def test_unknown_bytes_are_preserved(self):
        patched = backend.encode(RAW, active_dpi=2, stages=(1, 2, 3, 4, 5, 6), led=7, speed=4)
        known = {0x2F, 0x30, 0x31, *range(0x06, 0x0C), 0x32, 0x33}
        for index in range(len(RAW)):
            if index not in known:
                self.assertEqual(patched[index], RAW[index], f"byte {index:02X} changed")

    def test_rejects_invalid_values(self):
        for kwargs in (
            {"active_dpi": 7},
            {"stages": (1, 2, 3, 4, 5)},
            {"stages": (1, 2, 3, 4, 5, 13)},
            {"led": 0},
            {"speed": 9},
        ):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                backend.encode(RAW, **kwargs)


class ButtonMapTests(unittest.TestCase):
    def test_decodes_both_maps(self):
        maps = backend.decode_buttons(RAW)
        self.assertEqual(maps["A"][:5], (
            "Left click", "Middle click", "Right click", "Back", "Forward"
        ))
        self.assertEqual(maps["B"][:2], ("Left click", "Middle click"))
        self.assertEqual(maps["B"][2], "Calculator")
        self.assertEqual(maps["B"][5:], ("DPI Loop", "DPI +", "DPI -", "AIM"))
        self.assertEqual(len(maps["A"]), len(maps["B"]))

    def test_encodes_a_map_and_fixes_the_checksum(self):
        patched = backend.encode(
            RAW, button_maps={"A": [bytes((0x02, 0x01, 0x06))] * backend.BUTTON_COUNT}
        )
        self.assertEqual(patched[0x40:0x5B], bytes((0x02, 0x01, 0x06)) * backend.BUTTON_COUNT)
        self.assertEqual(patched[0x76], (sum(patched[0x40:0x76]) & 0xFF) ^ 0x5A)
        self.assertTrue(all(name == "Ctrl+C" for name in backend.decode_buttons(patched)["A"]))

    def test_rejects_short_report(self):
        with self.assertRaises(backend.DeviceError):
            backend.decode_buttons(RAW[:0x60])


class DefaultsTests(unittest.TestCase):
    def test_defaults_match_baseline(self):
        self.assertEqual(backend.default_config(), backend.decode(RAW))

    @patch("x600ctl.backend._upload")
    def test_restore_defaults_verifies(self, upload):
        upload.return_value = backend.decode(RAW)
        self.assertEqual(backend.restore_defaults(), backend.decode(RAW))

    @patch("x600ctl.backend._upload")
    def test_restore_defaults_rejects_mismatch(self, upload):
        upload.return_value = backend.decode(backend.encode(RAW, active_dpi=1))
        with self.assertRaises(backend.DeviceError):
            backend.restore_defaults()


class ApplyTests(unittest.TestCase):
    @patch("x600ctl.backend._upload")
    @patch("x600ctl.backend.read_config")
    def test_apply_verifies_and_returns(self, read, upload):
        before = backend.decode(RAW)
        read.return_value = before
        upload.return_value = backend.decode(backend.encode(RAW, stages=(8,) * 6))
        result = backend.apply_config(stages=(8,) * 6)
        self.assertEqual(result.verified.stages, (8,) * 6)
        self.assertEqual(result.before.stages, (3, 4, 5, 7, 9, 1))

    @patch("x600ctl.backend._upload")
    @patch("x600ctl.backend.read_config")
    def test_apply_rejects_unverified_write(self, read, upload):
        read.return_value = backend.decode(RAW)
        upload.return_value = backend.decode(RAW)
        with self.assertRaises(backend.DeviceError):
            backend.apply_config(stages=(8,) * 6)

    @patch("x600ctl.backend._upload")
    @patch("x600ctl.backend.read_config")
    def test_apply_verifies_button_map_bytes(self, read, upload):
        read.return_value = backend.decode(RAW)
        code = bytes((0x02, 0x01, 0x06))
        upload.return_value = backend.decode(
            backend.encode(RAW, button_maps={"A": [code] * backend.BUTTON_COUNT})
        )
        result = backend.apply_config(button_maps={"A": [code] * backend.BUTTON_COUNT})
        self.assertEqual(
            backend.decode_buttons(result.verified.raw)["A"], ("Ctrl+C",) * backend.BUTTON_COUNT
        )

    @patch("x600ctl.backend._upload")
    @patch("x600ctl.backend.read_config")
    def test_apply_rejects_unverified_button_map(self, read, upload):
        read.return_value = backend.decode(RAW)
        upload.return_value = backend.decode(RAW)
        with self.assertRaises(backend.DeviceError):
            backend.apply_config(
                button_maps={"A": [bytes((0x02, 0x01, 0x06))] * backend.BUTTON_COUNT}
            )

    def test_apply_rejects_empty_request(self):
        with self.assertRaises(ValueError):
            backend.apply_config()


class RawWriteTests(unittest.TestCase):
    @patch("x600ctl.backend._upload")
    def test_rejects_a_wrong_length_file_before_writing(self, upload):
        with self.assertRaises(backend.DeviceError):
            backend.write_raw(RAW[:-1])
        upload.assert_not_called()

    @patch("x600ctl.backend._upload")
    def test_rejects_an_undecodable_file_before_writing(self, upload):
        broken = bytearray(RAW)
        broken[backend.DPI_STAGE_ADDR] = 0x0C
        with self.assertRaises(backend.DeviceError):
            backend.write_raw(bytes(broken))
        upload.assert_not_called()


class ErrorTests(unittest.TestCase):
    @patch("x600ctl.backend.is_connected", return_value=True)
    def test_permission_error_is_classified(self, _connected):
        with self.assertRaises(backend.PermissionDenied):
            backend._classify_error("x600-io: device not found or no permission", 1)

    @patch("x600ctl.backend.is_connected", return_value=False)
    def test_missing_device_is_classified(self, _connected):
        with self.assertRaises(backend.DeviceNotFound):
            backend._classify_error("x600-io: device not found or no permission", 1)

    def test_other_failure_is_device_error(self):
        with self.assertRaises(backend.DeviceError):
            backend._classify_error("x600-io: could not upload configuration", 1)


class PresenceTests(unittest.TestCase):
    @unittest.skipIf(sys.platform == "win32", "sysfs device names are not valid Windows paths")
    def test_detects_mouse_by_sysfs_prefix(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            mouse = root / "0003:1BCF:08A0.0007"
            (mouse / "hidraw").mkdir(parents=True)
            (mouse / "hidraw" / "hidraw0").touch()
            other = root / "0003:258A:0016.0003"
            (other / "hidraw").mkdir(parents=True)
            (other / "hidraw" / "hidraw3").touch()
            with patch.object(backend, "HID_SYSFS", root):
                self.assertTrue(backend.is_connected())

    def test_absent_mouse(self):
        with tempfile.TemporaryDirectory() as tmp:
            with patch.object(backend, "HID_SYSFS", Path(tmp)):
                self.assertFalse(backend.is_connected())


if __name__ == "__main__":
    unittest.main()
