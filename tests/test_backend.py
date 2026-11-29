import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from x600ctl import backend

SAMPLE = """Getting device modes
DPI Mode       : 6
DPI Resolution : DPI 1 [3 (1000)], DPI 2 [4 (1200)], DPI 3 [5 (1600)],
                 DPI 4 [7 (2400)], DPI 5 [9 (4000)], DPI 6 [1 (500)]
LED Mode       : 5 (Waltz)
LED Speed      : 8
"""


class ParseTests(unittest.TestCase):
    def test_parses_real_output(self):
        config = backend.parse_config(SAMPLE)
        self.assertEqual(config.active_dpi, 6)
        self.assertEqual(config.stages, (3, 4, 5, 7, 9, 1))
        self.assertEqual(config.dpi_values, (1000, 1200, 1600, 2400, 4000, 500))
        self.assertEqual(config.led, 5)
        self.assertEqual(config.speed, 8)

    def test_uses_last_state_block(self):
        changed = (
            SAMPLE.replace("DPI Mode       : 6", "DPI Mode       : 3")
            .replace("LED Mode       : 5 (Waltz)", "LED Mode       : 3 (Rainbow)")
            .replace("LED Speed      : 8", "LED Speed      : 4")
        )
        config = backend.parse_config(SAMPLE + "\nRefreshing device modes\n" + changed)
        self.assertEqual(config.active_dpi, 3)
        self.assertEqual(config.led, 3)
        self.assertEqual(config.speed, 4)

    def test_rejects_incomplete_output(self):
        with self.assertRaises(backend.DeviceError):
            backend.parse_config("m8mouse produced nothing useful")


class CommandTests(unittest.TestCase):
    def test_builds_one_based_arguments(self):
        self.assertEqual(
            backend.build_args(active_dpi=2, led=4, speed=7),
            ["-dpi", "2", "-led", "4", "-speed", "7"],
        )
        self.assertEqual(backend.build_args(active_dpi=6), ["-dpi", "6"])

    def test_rejects_out_of_range_values(self):
        for kwargs in ({"active_dpi": 7}, {"led": 0}, {"speed": 9}, {}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                backend.build_args(**kwargs)


class ErrorTests(unittest.TestCase):
    @patch("x600ctl.backend.find_m8mouse", return_value="m8mouse")
    @patch("x600ctl.backend.is_connected", return_value=True)
    @patch("x600ctl.backend.subprocess.run")
    def test_permission_error_is_classified(self, run, _connected, _tool):
        run.return_value = subprocess.CompletedProcess(
            [], 1, "Error initialising device. May not be connected or no user permission\n", ""
        )
        with self.assertRaises(backend.PermissionDenied):
            backend.read_config()

    @patch("x600ctl.backend.find_m8mouse", return_value="m8mouse")
    @patch("x600ctl.backend.is_connected", return_value=False)
    @patch("x600ctl.backend.subprocess.run")
    def test_missing_device_is_classified(self, run, _connected, _tool):
        run.return_value = subprocess.CompletedProcess(
            [], 1, "Error initialising device. May not be connected or no user permission\n", ""
        )
        with self.assertRaises(backend.DeviceNotFound):
            backend.read_config()


class PresenceTests(unittest.TestCase):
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
