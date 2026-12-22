import unittest

import buck_bench as bench


class LoadTest(unittest.TestCase):
    def test_first_sample_and_remote_drop(self):
        from power import location, window
        v = bench.ptn(19600)
        self.assertAlmostEqual(v, 5.13032, places=5)
        self.assertLess(v * .97, 5)
        self.assertGreater(v * 1.03, 5.25)
        self.assertAlmostEqual(bench.output(v, 1.5, 47, .020, 376, 5), 5.24050, places=5)
        self.assertGreater(bench.output(v, 1.5, 47, .025, 376, 5), 5.25)
        for split, contact, drop in [(False, 10, 9.755), (True, 10, 50.3635), (True, 20, 78.5635)]:
            near, far = location(split, contact)
            self.assertAlmostEqual(near, drop)
            self.assertGreater(far, 70)
            low, high = window(55, near, far)
            self.assertEqual(low > high, split)
            low, high = window(55, near, far, .03)
            self.assertGreater(low, high)

    def test_trim_is_not_bounded_to_logic_range(self):
        # TI SLTS228C p.10 Table 2。開放時は 2.5 V。
        self.assertAlmostEqual(bench.ptn(21000), 4.996, places=3)
        self.assertAlmostEqual(bench.ptn(19500), 5.140439, places=6)
        self.assertGreater(bench.ptn(18000), 5.25)
        self.assertLess(bench.ptn(23000), 5.00)

    def test_step_includes_both_esr_and_charge(self):
        # 5 V、開放から 5 Ω へ。100 µF、ESR 0 なら 500 µs で 1/e。
        from math import e, inf
        self.assertAlmostEqual(bench.output(5, inf, 5, 0, 100, 500), 5 / e)
        self.assertAlmostEqual(bench.output(5, inf, 5, .1, 100, 0), 25 / 5.1)
        self.assertAlmostEqual(bench.output(5, 5, 5, .1, 100, 10), 5)
        self.assertGreater(bench.output(5, 5, 10, .1, 100, 10), 5)

    def test_load_topologies(self):
        loads = {name: (v / lo, v / hi) for name, v, lo, hi, *_ in bench.cases()}
        self.assertAlmostEqual(loads["ptn_pair"][1], 3.427, places=3)
        self.assertAlmostEqual(loads["ptn_bias"][1], 3.536, places=3)
        self.assertAlmostEqual(loads["tsr"][0], .009804, places=6)
        self.assertAlmostEqual(loads["tsr"][1], .060976, places=6)
        self.assertAlmostEqual(loads["tsr_50"][1], .050)
        self.assertIn("Cptn_pair", bench.deck())

    def test_check_rejects_missing_and_incorrect_readings(self):
        with self.assertRaises(ValueError):
            bench.check("done")
        with self.assertRaises(ValueError):
            bench.check("ptn_pair_up1 = 0.1")
