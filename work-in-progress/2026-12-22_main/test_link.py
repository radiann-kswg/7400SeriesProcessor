"""D91 の配置試作。KiCad の Python で T0 コピーのフォルダを指定。"""
import sys
import unittest
from pathlib import Path

from link import read, verify, wrong_pairs

class LinkTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pads = read(folder)

    def test_split(self):
        verify(self.pads)
        l, r = self.pads["L", "J20"], self.pads["R", "J20"]
        self.assertEqual((l[1], r[60], l[53], r[8]), ("ACK", "ACK", "READY(service)", "READY(service)"))
        self.assertNotIn("PCK", l.values())
        self.assertEqual(wrong_pairs(l, r, reverse=True), [])

    def test_faults(self):
        for side, ref, pin, net in [
            ("R", "J20", 60, "IN"), ("L", "J20", 2, ""), ("R", "J20", 8, "READY"),
            ("L", "J20", 59, "GND"), ("R", "J10", 75, "PANEL_OK"), ("L", "J4", 3, "PCK"),
        ]:
            bad = self.pads.copy()
            bad[side, ref] = {**bad[side, ref], pin: net}
            with self.subTest(side=side, ref=ref, pin=pin), self.assertRaises(ValueError):
                verify(bad)

    def test_wrong_cable(self):
        l, r = self.pads["L", "J20"], self.pads["R", "J20"]
        straight = wrong_pairs(l, r)
        self.assertEqual(len(straight), 60)
        self.assertEqual(sum(bool(x and y) and "GND" in (x, y) for _, x, y in straight), 56)
        for side, expected in (("L", []), ("R", [3, 55, 57, 59])):
            wrong = wrong_pairs(self.pads["L", "J11"], self.pads[side, "J20"])
            self.assertEqual([p for p, x, y in wrong if x == "VCC" and y == "GND"], expected)
            self.assertGreater(len(wrong), 0)


if __name__ == "__main__":
    folder = Path(sys.argv.pop(1))
    unittest.main()
