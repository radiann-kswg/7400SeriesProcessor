"""PS1 と二機種の比較。高圧試験の許可を出さない。"""
import unittest

import boost_review as b


class BoostReview(unittest.TestCase):
    def test_polarity_requires_local_bias(self):
        self.assertEqual([b.switching("MAX1771", x) for x in (0, 1, None)], [True, False, None])
        self.assertEqual([b.switching("NCH6300HV", x) for x in (0, 1, None)], [False, True, False])
        self.assertFalse(b.switching("MAX1771", None, pull_up=True))
        self.assertTrue(b.switching("MAX1771", 0, pull_up=True))  # GND 短絡
        self.assertTrue(b.switching("NCH6300HV", None, pull_up=True))  # 極性の取り違え
        with self.assertRaises(ValueError):
            b.switching("unknown", 0)

    def test_capacitance_and_step(self):
        self.assertGreater(b.C_UF, 130)
        self.assertAlmostEqual(b.C_UF*1.2, 276.396)
        self.assertFalse(b.base.within(5, 12))
        for row in b.limits():
            self.assertGreater(row["step"], .375)
            self.assertGreater(row["r_min"], row["r_max"])
            self.assertGreater(row["r_max"], 22)
        self.assertAlmostEqual(b.limits()[0]["r_min"], 64.60666, places=4)

    def test_retries_do_not_prove_startup(self):
        # 仮想電源。低速の無負荷充電と、起動ごとに完全に放電する再試行の差。
        self.assertTrue(b.ramp(30e-3))
        self.assertFalse(b.ramp(3e-3))
        self.assertFalse(any(b.ramp(3e-3) for _ in range(10)))
