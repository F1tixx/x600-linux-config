import unittest

from x600ctl import actions


class ActionTests(unittest.TestCase):
    def test_decodes_each_action_family(self):
        self.assertEqual(actions.decode_action(0x01, 0x08, 0x00), "Back")
        self.assertEqual(actions.decode_action(0x02, 0x03, 0x06), "Ctrl+Shift+C")
        self.assertEqual(actions.decode_action(0x03, 0x01, 0x92), "Calculator")
        self.assertEqual(actions.decode_action(0x0C, 0x01, 0x01), "AKM")
        self.assertEqual(actions.decode_action(0x0F, 0x00, 0x00), "Key Mode Switch")
        self.assertEqual(actions.decode_action(0xFE, 0x01, 0x02), "Custom FE 01 02")

    def test_table_codes_are_three_byte_and_unique(self):
        table = actions.action_table()
        codes = [code for _label, code in table]
        self.assertTrue(all(len(code) == 3 for code in codes))
        self.assertEqual(len(codes), len(set(codes)))


if __name__ == "__main__":
    unittest.main()
