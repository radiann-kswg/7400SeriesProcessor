"""D134・D135 の試験。電圧は V、電流は A、時間は µs。"""
import json
import unittest

import boost

import rail_loss as loss


class HoldTest(unittest.TestCase):
    def test_j10_limits(self):
        # 10 mΩ × 1 A、100 µF から 1 A で 3 µs。5.040 V を使い切る境界。
        self.assertAlmostEqual(loss.j10(5.040, 1, 10, 100, 3), 5)
        self.assertLess(loss.j10(5.040, 1, 10, 100, 3.01), 5)
        # 第 2 案で許可し得る平均 5.040 V から仮のリップル片幅を引いた谷。
        self.assertAlmostEqual(loss.j10(5.0125, 3.44, 17, 789.6, 0), 4.95402)
        self.assertAlmostEqual(loss.j10(5.0125, 3.44, 17, 789.6, 10.079), 4.910109, places=6)

    def test_partial_supply_load_ceiling(self):
        self.assertAlmostEqual(loss.j10(5.0125, .409, 17, 376, 10.079), 4.994583, places=6)
        self.assertAlmostEqual(loss.j10(5.0125, .409, 10, 800, 10.079), 5.003257, places=6)
        self.assertLess(loss.j10(5.0125, .600, 10, 800, 10.079), 5)
        self.assertAlmostEqual(loss.max_load(5.0125, 10, 800, 10.079), .553, places=3)
        self.assertEqual(loss.max_load(4.99, 10, 800, 0), 0)
        self.assertEqual(loss.max_load(5.0125, 10, 800, 10.079, extra_drop_v=.013), 0)


class DisplayTest(unittest.TestCase):
    def test_divider_can_enable_too_early(self):
        card = json.loads(boost.ISO.read_bytes())
        boost.check_boundary(card)
        parts = {p["ref"]: p for p in card["components"]}
        self.assertEqual(parts["R51"]["pins"], {"1": "V5S", "2": "OKR"})
        self.assertEqual(parts["R52"]["pins"], {"1": "OKR", "2": "GNDS"})
        self.assertEqual([parts[n]["value"] for n in ("R51", "R52")], ["10k 1%", "12k 1%"])
        self.assertAlmostEqual(loss.threshold(10, 12, 2.495, 2), 4.594167, places=6)
        self.assertLess(loss.threshold(10, 12, 2.495, 2), 4.75)
        self.assertAlmostEqual(loss.threshold(9.9, 12.12, 2.44, 0), 4.433069, places=6)
        self.assertAlmostEqual(loss.threshold(10.1, 11.88, 2.55, 4), 4.758329, places=6)

    def test_recovery_restarts_wait_and_respects_digit_mask(self):
        for mask in range(256):
            samples = [(ok, mask) for ok in (False, True, True, False, True, True, True, True)]
            self.assertEqual(list(loss.display_masks(samples, 3)), [0] * 6 + [mask, mask])
        # 再開後も電圧異常で即時消灯。新しい許可値に戻し、前の値を強制しない。
        samples = [(True, 1), (True, 1), (False, 1), (True, 1), (True, 128)]
        self.assertEqual(list(loss.display_masks(samples, 2)), [0, 1, 0, 0, 128])
        with self.assertRaises(ValueError):
            list(loss.display_masks(samples, 0))
