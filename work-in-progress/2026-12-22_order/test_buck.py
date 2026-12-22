"""第2案の部品値を前提に D130 の比較計算を再現する。実測値ではない。"""
import json
from pathlib import Path
import unittest

from power import LEFT, RIGHT, window

LOAD = LEFT + .12 + RIGHT
WATTS = 5.25 * LOAD / .88 + 3.75


def warning_us(vmin):
    # 一定入力電力、C1 は −20%、終端の最大電流で ESR の降下を加算。
    end = vmin + .1 * WATTS / vmin
    return 800 * max(0, 9.38**2 - end**2) / (2 * WATTS)


class BuckTest(unittest.TestCase):
    def test_reference(self):
        path = Path(__file__).resolve().parents[1] / "2026-12-22_power_entry2/card.json"
        values = {c["ref"]: c.get("value", c.get("part"))
                  for c in json.loads(path.read_text(encoding="utf-8"))["components"]}
        for ref, value in {"U1": "OKR-T6", "C1": "1000u 25V", "C2": "22u 25V",
                           "C3": "220u 10V", "C4": "10u 10V", "R6": "29.4k 1%",
                           "R7": "10.2k 1%", "R8": "1M"}.items():
            self.assertEqual(values[ref], value, ref)
        self.assertAlmostEqual(LOAD, 3.44)

    def test_ti_setpoint_does_not_guarantee_the_window(self):
        self.assertAlmostEqual(54900 * 1.25 / (5.141 - 2.5) - 6490, 19494.48, places=2)
        self.assertAlmostEqual(2.5 + 54900 * 1.25 / (19500 + 6490), 5.140439, places=6)
        low, high = window(0, tol=.03)
        self.assertGreater(low, high)

    def test_warning_before_loss_of_regulation(self):
        self.assertAlmostEqual(warning_us(7.25), 501.88, places=2)
        self.assertEqual(warning_us(9.2), 0)  # SD-25A-5
        self.assertEqual(warning_us(9.6), 0)
        self.assertEqual(warning_us(10), 0)
