import unittest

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

    def test_voltage(self):
        self.assertLess(hv.HIGH,200)
        self.assertLess(hv.CLAMP_MIN,200)
        self.assertGreater(hv.HIGH,183)
        self.assertLess(hv.DISCHARGE_UF,45)
        self.assertGreater(hv.DISCHARGE_UF,44)
