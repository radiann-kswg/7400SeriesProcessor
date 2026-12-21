"""改訂 D50 の境界試験。時刻は順序を表す単位で、回路遅延ではない。"""
import unittest

from d50 import cycle


class WriteTest(unittest.TestCase):
    def test_early_cut_even_with_late_detection(self):
        for cut in range(4):
            self.assertEqual(cycle(cut, detected=40), (0, False))

    def test_after_permission_only_one_even_with_a_held_request(self):
        for cut in range(4, 8):
            self.assertEqual(cycle(cut, detected=40), (1, False))
        self.assertEqual(cycle(4, detected=5), (0, False))
        self.assertEqual(cycle(4, detected=6), (1, False))

    def test_record_and_release_before_commit(self):
        for key in ("record_ok", "latched", "bus_free", "stop_t0", "supply_ok"):
            self.assertEqual(cycle(**{key: False}), (0, False))

    def test_readback(self):
        self.assertEqual(cycle(), (1, True))
        self.assertEqual(cycle(read_address=0), (1, False))
        self.assertEqual(cycle(read_word=None), (1, False))
        for bit in range(16):
            self.assertEqual(cycle(read_word=0xA55A ^ (1 << bit)), (1, False))
        self.assertEqual(cycle(8, detected=9), (1, False))

    def test_cut_and_detection_sweep(self):
        for cut in range(21):
            for lag in range(21):
                count, advance = cycle(cut, detected=cut + lag)
                self.assertLessEqual(count, 1)
                if count:
                    self.assertGreater(cut, 2)
                    self.assertGreater(cut + lag, 5)
                if advance:
                    self.assertEqual(count, 1)
                    self.assertGreater(cut, 6)


if __name__ == "__main__":
    unittest.main()
