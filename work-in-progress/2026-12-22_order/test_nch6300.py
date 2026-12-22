import json
import unittest

import boost
import nch6300 as hv


class Candidate(unittest.TestCase):
    def test_supply(self):
        self.assertTrue(hv.within(3.7,15))
        self.assertFalse(hv.within(9,12))
        self.assertFalse(hv.within(3.7,15,peak=16))
        self.assertFalse(hv.enabled(None))
        self.assertFalse(hv.enabled(0))
        self.assertTrue(hv.enabled(1))

    def test_load(self):
        full, reduced = hv.models()
        self.assertLess(reduced["W"],full["W"])
        self.assertLess(full["W"],2.4)
        self.assertLess(full["mA"],.75*125)
        self.assertGreater(hv.models(.50)[0]["mA"],.75*125)
        self.assertAlmostEqual(reduced["mean"],.15014,places=4)
        self.assertGreater(reduced["dp"],.5)
        self.assertGreater(reduced["required_ctr"],.17)

    def test_secondary_regulator_power(self):
        # 旧模型の 5 V 負荷に監視用の分圧電流を加える。自己消費を二重に足さない。
        parts = {c["ref"]: c for c in json.loads(boost.ISO.read_bytes())["components"]}
        self.assertEqual([parts[f"R{i}"]["value"] for i in (51, 52)], ["10k 1%", "12k 1%"])
        full, _ = hv.models()
        load = full["logic_A"] + 5.25 / (22000 * .99)
        self.assertAlmostEqual(load * 1000, 60.973, places=3)
        linear_input = hv.MAX12 * (load + .0085)
        self.assertAlmostEqual(linear_input - 4.75 * load, .55989, places=5)
        buck_input = 5.25 * load / .75  # 降圧効率も仮に 75%
        self.assertAlmostEqual(buck_input - 5.25 * load, .10670, places=5)
        boost_input = full["mA"] / 1000 * hv.MIN12
        self.assertAlmostEqual(boost_input + linear_input, 1.779, places=3)
        self.assertAlmostEqual(boost_input + buck_input, 1.356, places=3)

    def test_tsr_half_amp_margin_before_wiring(self):
        self.assertTrue(hv.within(6.5, 32))
        # 10〜35 ℃。リップル全幅を片側に加算。負荷変動の規格は 50 mA 以上。
        deviation = 5 * (.03 + .004 + .006 + 15 * .00015) + .030
        margin = .250 - deviation
        self.assertAlmostEqual(margin * 1000, 8.75)
        self.assertLess(margin, 5 * .02)  # 規定の 50% ステップの許容変動

    def test_voltage(self):
        self.assertLess(hv.HIGH,200)
        self.assertLess(hv.CLAMP_MIN,200)
        self.assertGreater(hv.HIGH,183)
        self.assertLess(hv.DISCHARGE_UF,45)
        self.assertGreater(hv.DISCHARGE_UF,44)
