"""D50・D107 の試作。Python 3.10 以上で test_guard.py を実行。"""
import unittest
from guard import Guard, record, restore, request, valid, receipt, rotated, receive


class Check(unittest.TestCase):
    def test_reply(self):
        for lo in (0, 1):
            for pw in (0, 1):
                ok = (lo, pw) == (1, 0)
                self.assertEqual(receipt(lo, pw), ok)
                self.assertEqual(Guard(reply=(lo, pw)).run(), (int(ok), ok, not ok))

    def test_transfer(self):
        raw = 0x35A55A
        other = raw ^ 0xFFFFFF
        for bad in (None, -1, 0x1000000, raw):
            self.assertEqual(Guard(frames=(raw, bad, rotated(raw))).run(), (0, False, True))
        for i in range(24):
            mask = 1 << i
            for pair in ((raw ^ mask, other), (raw, other ^ mask)):
                trial = Guard(frames=(*pair, rotated(raw)))
                self.assertEqual(trial.run(), (0, False, True))
                self.assertIsNone(trial.expected)
            for value in (0, mask):
                pair = tuple((x & ~mask) | value for x in (raw, other))
                self.assertEqual(Guard(frames=(*pair, rotated(raw))).run(), (0, False, True))

    def test_transfer_positions(self):
        for raw in (0, 1, 0x35A55A, 0x800000, 0xFFFFFF):
            frames = raw, raw ^ 0xFFFFFF, rotated(raw)
            self.assertEqual(receive(*frames), divmod(raw, 65536))
            for i in range(24):
                bit = 1 << i
                for periods in range(1, 8):
                    damaged = tuple(v ^ bit if periods & (1 << j) else v
                                    for j, v in enumerate(frames))
                    if periods == 3 or periods == 7:
                        # 先頭 2 回だけの補数照合はこの誤りを見逃す。
                        self.assertEqual(damaged[0] ^ damaged[1], 0xFFFFFF)
                    self.assertEqual(Guard(frames=damaged).run(), (0, False, True))

    def test_wrong_origin(self):
        # 送信元で既に誤った値を固定すると、そのまま照合を通る。
        for i in range(24):
            raw = 0x35A55A ^ (1 << i)
            addr, word = divmod(raw, 65536)
            case = Guard(address=addr, word=word, frames=(raw, raw ^ 0xFFFFFF, rotated(raw)))
            self.assertEqual(case.run(), (1, True, False))
            self.assertNotEqual(case.expected, record(0x35, 0xA55A))

    def test_status(self):
        self.assertEqual(len({request(i) for i in range(256)}), 256)
        for i in range(256):
            for bit in range(16):
                self.assertFalse(valid(request(i) ^ (1 << bit)))

    def test_power_loss(self):
        data = record(0x35, 0xA55A)
        for n in range(len(data)):
            self.assertNotEqual(restore(data[:n]+bytes(len(data)-n)), "clean")
        self.assertEqual(restore(data), "verify")
        self.assertEqual(restore(data, retained=False), "service")
        for bit in range(len(data)*8):
            damaged = bytearray(data)
            damaged[bit//8] ^= 1 << (bit%8)
            self.assertEqual(restore(damaged), "service")

    def test_interrupted_update(self):
        old = bytearray(record(0, 0, 0xA5))
        new = record(0x35, 0xA55A)
        self.assertEqual(restore(old), "clean")
        old[6] = 0
        for i, v in enumerate(new):
            self.assertEqual(restore(old), "service")
            old[i] = v
        self.assertEqual(restore(old), "verify")
        old[6] = 0xA5
        self.assertEqual(restore(old), "service")
        old[7] = 0x5A
        self.assertEqual(restore(old), "clean")

    def test_momentary_open(self):
        for lag in range(1, 5):
            good = Guard(lag=lag)
            good.run()
            for cut in range(good.start, good.end + 1):
                trial = Guard(lag=lag, cut=cut, reconnect=cut+1, delay=60)
                self.assertEqual(trial.run(), (1, False, True))

    def test_readback(self):
        self.assertEqual(Guard().run(), (1, True, False))
        for i in range(16):
            self.assertEqual(Guard(word=0xA55A ^ (1 << i)).run(), (1, False, True))
        self.assertEqual(Guard(address=1).run(), (1, False, True))

    def test_permanent_open(self):
        for lag in range(1,5):
            for cut in range(0,48):
                for detect in (0,1,2,8,60):
                    g = Guard(lag=lag, cut=cut, delay=detect)
                    starts, advance, fault = g.run()
                    self.assertLessEqual(starts, 1)
                    if starts:
                        self.assertLess(g.permit, cut)
                        self.assertLess(g.start, cut+detect)
                    if cut <= g.end:
                        self.assertTrue(fault)
                        self.assertFalse(advance)

    def test_bad_start(self):
        for key in ("stop", "power", "released", "log_ok", "isolated", "idle_ack"):
            self.assertEqual(Guard(**{key:False}).run(), (0, False, True))
        self.assertEqual(Guard(lag=20).run(), (0, False, True))


if __name__ == "__main__":
    unittest.main()
