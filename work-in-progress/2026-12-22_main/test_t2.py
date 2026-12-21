"""T2 の試験コピーを指定。KiCad の Python で実行する。"""
import sys
import unittest
from pathlib import Path

from t2 import inspect, joined, check, seats, approach, compare_xml


class T2Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pads, cls.holes = inspect(folder)

    def test_fit(self):
        check(self.pads, self.holes)
        compare_xml(folder, self.pads)
        self.assertEqual(len(self.pads), 739)
        self.assertEqual(len(self.holes), 5)
        self.assertEqual(sum(a[0] == b[0] == "ACK" for a, b in joined(self.pads)), 2)

    def test_bad_pin(self):
        for pin, net, dx in [(("L", "J20", 57), "PCK", 0), (("B", "JR", 4), "GND", 0),
                             (("R", "J10", 75), "PANEL_OK", 0), (("L", "J22", 2), "VCC", 0),
                             (("B", "JL", 1), "GND", 2.54), (("R", "J20", 1), "VCC", 0)]:
            pads = self.pads.copy()
            _, x, y = pads[pin]
            pads[pin] = (net, x + dx, y)
            with self.subTest(pin=pin), self.assertRaises(ValueError):
                check(pads, self.holes)

    def test_tilt(self):
        trials = approach(self.pads, self.holes)
        self.assertEqual((len(trials), sum(n for n, _ in trials.values())), (53, 2696))
        self.assertGreater(min(d for _, d in trials.values()), 0)
        short = approach(self.pads, self.holes, height=20)
        self.assertLess(min(d for _, d in short.values()), 0)

    def test_shifted_guide(self):
        changed = self.holes.copy()
        changed["B", "H3"] = (288.5, 15.25)
        self.assertLess(min(v for _, v in approach(self.pads, changed).values()), 0)

    def test_keys(self):
        self.assertEqual(seats(self.holes), [(0, 0, 0)])
        key = ("R", "H3")
        changed = self.holes.copy()
        changed.pop(key)
        with self.assertRaises(ValueError):
            check(self.pads, changed)
        self.assertIn((180, 0, 0), seats({}))


if __name__ == "__main__":
    folder = Path(sys.argv.pop(1)).resolve()
    unittest.main()
