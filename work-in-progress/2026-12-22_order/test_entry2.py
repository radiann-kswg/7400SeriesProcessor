import unittest

import entry2_review as power


class Entry2(unittest.TestCase):
    def test_trim_span(self):
        self.assertLess(power.trim(3600)[1], 5.141)
        low, high, fault = power.trim(3300)
        self.assertLess(low, 5.141-.003795-.002)
        self.assertGreater(high, 5.141+.003795+.002)
        self.assertGreater(fault, 5.25)

    def test_reference_and_peak(self):
        self.assertLess(power.budget(5.147,10200)["peak"], 0)
        self.assertGreater(min(power.budget(**power.TRIAL).values()), 0)
        self.assertLess(min(power.budget(**power.TRIAL, ripple=.070).values()), 0)
        self.assertLess(min(power.budget(**power.TRIAL, ripple=.110).values()), 0)
        self.assertLess(min(power.budget(**power.TRIAL, ground=.009).values()), 0)

    def test_output_loss(self):
        within = power.budget(**power.TRIAL)["write"]
        self.assertLess(within - 3.44 * 10e-6 / 747e-6, 0)
