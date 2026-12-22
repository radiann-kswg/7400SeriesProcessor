"""D120 の比較回路を D50 のゲート模型とつなぐ。"""
from itertools import product
import unittest

import pulse
import write_window as window


class WriteWindow(unittest.TestCase):
    def test_interface(self):
        base, new = window.original(), window.build()
        self.assertEqual(new["connector"], base["connector"])
        self.assertEqual(new["extra_connectors"][1]["signals"],
                         base["extra_connectors"][1]["signals"] + ["WRITE_PWR"])
        self.assertEqual(window.parts(new)["U5"]["pins"]["12"], "PWR")

    def test_thresholds(self):
        lo, hi = window.bounds(window.build())
        self.assertLess(5, min(lo))
        self.assertLess(max(lo), min(hi))
        self.assertLess(max(hi), 5.25)
        # 通常範囲全体で書けるとは限らない。
        span = min(hi) - max(lo) - .010
        self.assertAlmostEqual(span, .02389, places=5)
        self.assertLess(span, .055)
        self.assertLess(span, .032 * 5.130)

    def test_d50(self):
        card = window.build()
        for pwr, lower, upper, settled in product((0, 1), repeat=4):
            g = pulse.Gate(pulse.build())
            g.set(INIT_n=0)
            good = window.enable(card, pwr, lower, upper, settled)
            g.set(INIT_n=1, PWR=good, STOP=1, FIX=1, Z=1, LOG=1, LOE_n=1, PWE_n=1)
            g.edge("GRANT")
            g.set(PROBE=1, LOE_n=1, PWE_n=0, TRACK=1, FIRE=1)
            g.edge("TICK")
            self.assertEqual(g.n["WE_n"], 1 - (pwr & lower & upper & settled))
            g.set(PWR=0)
            self.assertEqual(g.n["WE_n"], 1)
            g.set(PWR=1)
            g.edge("TICK")
            self.assertEqual(g.n["WE_n"], 1)


if __name__ == "__main__":
    unittest.main()
