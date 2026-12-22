"""正本のゲート接続から、各定常入力と FF の遷移を検査する。"""
import unittest
from itertools import product
from pulse import Gate, build


class PulseTest(unittest.TestCase):
    def test_permission(self):
        for bits in product((0, 1), repeat=8):
            g = Gate(build())
            g.set(INIT_n=0)
            g.set(**dict(zip("INIT_n PWR STOP FIX Z LOG LOE_n PWE_n".split(), bits)))
            g.edge("GRANT")
            self.assertEqual(g.n["TOKEN"], int(all(bits)))
            g.set(PWE_n=0, LOE_n=1, PROBE=1)
            g.set(TRACK=1, FIRE=1)
            g.edge("TICK")
            self.assertEqual(g.n["WE_n"], int(not all(bits)))

    def prepared(self):
        g = Gate(build())
        g.set(INIT_n=0)
        g.set(INIT_n=1, PWR=1, STOP=1, FIX=1, Z=1, LOG=1, LOE_n=1, PWE_n=1)
        g.edge("GRANT")
        g.set(PROBE=1)
        self.assertEqual(g.n["LBUF_n"], 0)
        g.set(PWE_n=0)
        g.set(TRACK=1, FIRE=1)
        return g

    def test_one_pulse(self):
        g = self.prepared()
        for i in range(6):
            g.edge("TICK")
            self.assertEqual((g.n["WE_n"], g.n["USED"]), (int(i != 0), int(i != 0)))
        g.set(TRACK=0, PROBE=0, PWE_n=1)
        g.edge("GRANT")
        self.assertEqual(g.n["TOKEN"], 0)

    def test_no_retry_until_init(self):
        for key in ("FIX", "Z", "LOG", "PWR", "STOP"):
            g = self.prepared()
            g.set(**{key: 0})
            g.set(**{key: 1})
            g.set(TRACK=0, PROBE=0, PWE_n=1, FIRE=0)
            g.edge("GRANT")
            self.assertEqual(g.n["TOKEN"], 0)

    def test_interrupt(self):
        for when, reply in product(range(4), ((0, 0), (0, 1), (1, 1))):
            g = self.prepared()
            for _ in range(when):
                g.edge("TICK")
            g.set(LOE_n=reply[0], PWE_n=reply[1])
            g.set(LOE_n=1, PWE_n=0)
            self.assertEqual(g.n["TOKEN"], 0)
            # 瞬断だけでは開始済みパルスを途中で切らない。
            self.assertEqual(g.n["WE_n"], int(when != 1))
            g.edge("TICK")
            self.assertEqual(g.n["WE_n"], 1)

    def test_power_stop(self):
        for signal, when in product(("PWR", "STOP", "INIT_n", "PROBE"), range(3)):
            g = self.prepared()
            for _ in range(when):
                g.edge("TICK")
            g.set(**{signal: 0})
            g.set(**{signal: 1})
            for _ in range(3):
                g.edge("TICK")
                self.assertEqual((g.n["TOKEN"], g.n["WE_n"]), (0, 1))
