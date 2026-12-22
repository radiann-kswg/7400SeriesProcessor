"""D140〜145。取引と SRAM 端子を観測し、許可済みでも AUX には例外を作らない。"""
import unittest
from itertools import product
from aux_guard import Trial
from guard import restore
from deadline import Watched, late_starts


def ready(cls=Watched):
    t = cls()
    t.grant()
    t.ask()
    return t


class DeadlineTest(unittest.TestCase):
    def test_terminal_delay(self):
        for lead, lag, launch in product(range(9), range(5), range(4)):
            self.assertEqual(bool(late_starts(lead, lag, launch)), lead <= lag+launch)
        self.assertTrue(late_starts(4, 3, 1))  # TICK は先、端子は離脱と同時
        self.assertFalse(late_starts(8, 4, 3))

    def test_original_stuck(self):
        t = ready(Trial)
        t.tick()
        t.link(right=False)
        self.assertEqual(t.g.n["WE_n"], 0)
        self.assertFalse(t.finish())

    def test_loss_and_halted_tick(self):
        for pin, when in product(("left", "right", "powered"), range(7)):
            t = ready()
            for i in range(7):
                if i == when:
                    t.link(**{pin: False})
                    t.link()
                if i == 0:
                    self.assertEqual(t.tick(), int(when == 0))
                else:
                    t.watch()
                self.assertEqual(t.g.n["WE_n"], int(not when or i >= 5))
            self.assertEqual(t.g.n["LATE"], int(when != 0))
            self.assertEqual([t.tick() for _ in range(3)], [1]*3)
            self.assertFalse(t.finish())
            self.assertFalse(t.can_run)
            self.assertEqual(restore(t.ram), "verify")

    def test_finish_or_timeout(self):
        for n in range(7):
            t = ready()
            self.assertEqual(t.tick(), 0)
            for _ in range(n):
                t.watch()
            self.assertEqual(t.tick(), 1)
            # 3 回捕捉した時点で異常はまだ伝搬中。完了印を先に書かない。
            self.assertFalse(t.finish())
            for _ in range(5):
                t.watch()
            self.assertEqual(t.g.n["LATE"], int(n >= 3))
            self.assertEqual(t.finish(), n < 3)
            if n >= 3:
                self.assertFalse(t.release(53, 0xA55A, manual=False))
                self.assertFalse(t.release(53, 0xA55B, manual=True))
                self.assertTrue(t.release(53, 0xA55A, manual=True))
                self.assertEqual(t.g.n["LATE"], 1)
                self.assertFalse(t.can_run)

    def test_normal_clock_keeps_running(self):
        t = ready()
        self.assertEqual(t.tick(), 0)
        t.watch()
        for _ in range(6):
            self.assertEqual(t.tick(), 1)
            t.watch()
        self.assertTrue(t.finish())
        self.assertTrue(t.can_run)

    def test_watch_also_stopped(self):
        t = ready()
        t.tick()
        t.link(right=False)
        self.assertEqual(t.g.n["WE_n"], 0)
        self.assertFalse(t.finish())

    def test_cut_has_priority(self):
        for sig in ("PWR", "STOP", "INIT_n"):
            t = ready()
            t.tick()
            t.g.set(**{sig: 0})
            self.assertEqual(t.g.n["WE_n"], 1)
            t.g.set(**{sig: 1})
            for _ in range(6):
                t.watch()
            self.assertEqual(t.tick(), 1)
            self.assertFalse(t.finish())
            self.assertEqual(restore(t.ram), "verify")
