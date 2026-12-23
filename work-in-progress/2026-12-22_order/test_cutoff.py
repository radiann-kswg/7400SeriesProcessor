"""二組監視の信号は受信端の論理値。開放時の電圧・遅れは別検査。"""
from itertools import product
import unittest

from guard import restore
from cutoff import Cutoff, duration, source


class CutoffTest(unittest.TestCase):
    def test_missed_pf(self):
        for fault, misses in (("omit_pf",1), ("bypass",7), ("none",0)):
            total = 0
            for a,b,p in product((0,1), repeat=3):
                t = Cutoff(fault=fault)
                t.grant()
                t.ask()
                t.monitor(a,b,p, stuck=True)
                started = not t.tick()
                if a and b and p:
                    self.assertTrue(started)
                else:
                    total += started
            self.assertEqual(total,misses)

    def test_kill_without_edge_then_reject_retry(self):
        for a,b,p,stuck,edge in product((0,1),repeat=5):
            if a and b and p:
                continue
            t = Cutoff()
            t.grant()
            t.ask()
            self.assertEqual(t.tick(),0)
            t.g.set(TICK=edge,WATCH=1-edge)
            t.monitor(a,b,p,stuck=stuck)
            self.assertEqual((t.g.n["WE_n"],t.g.n["RC_OK"]),(1,0))
            t.monitor(1,1,1)
            t.grant()
            self.assertTrue(t.tick())
            for _ in range(5):
                t.watch()
            self.assertFalse(t.finish())
            self.assertFalse(t.can_run)
            self.assertEqual(restore(t.ram),"verify")
            self.assertFalse(t.release(53,0xA55A,manual=False))
            self.assertTrue(t.release(53,0xA55A,manual=True))

    def test_renewed_loss_between_marks(self):
        t = Cutoff()
        t.grant()
        t.ask()
        t.tick()
        t.monitor(1,1,0,stuck=True)
        t.monitor(1,1,1)
        for _ in range(5):
            t.watch()
        t.finish()
        store = t.store
        def interrupted(i, byte):
            store(i,byte)
            if i==6:
                t.monitor(1,1,0,stuck=True)
                t.monitor(1,1,1)
        t.store = interrupted
        self.assertFalse(t.release(53,0xA55A,manual=True))
        self.assertNotEqual(restore(t.ram),"clean")

    def test_open_and_primary_backup(self):
        for fault in ("normal","open","backup_high","primary_low","timeout"):
            t = Cutoff(fault=fault)
            t.grant()
            t.ask()
            self.assertEqual(t.tick(),0)
            if fault=="timeout":
                t.elapse(4.21)
            elif fault=="normal":
                t.tick()
            else:
                t.monitor(1,1,int(fault!="backup_high"))
            self.assertEqual(t.g.n["WE_n"],1)
            for _ in range(5):
                t.watch()
            self.assertEqual(t.finish(),fault=="normal")
            self.assertEqual(t.can_run,fault=="normal")

    def test_no_release_during_loss(self):
        t = Cutoff()
        t.grant()
        t.ask()
        t.tick()
        t.monitor(1,1,0,stuck=True)
        for _ in range(5):
            t.watch()
        t.finish()
        self.assertFalse(t.release(53,0xA55A,manual=True))

    def test_power_window_and_run_permission(self):
        for window in ((0,1,1),(1,0,1),(1,1,0),(1,1,1)):
            t = Cutoff()
            t.grant()
            t.ask()
            t.monitor(1,1,1,stuck=True,window=window)
            self.assertEqual(t.tick(),int(not all(window)))
            if all(window):
                t.tick()
                for _ in range(5):
                    t.watch()
                self.assertTrue(t.finish())
                self.assertTrue(t.can_run)
                t.monitor(1,1,0,stuck=True)
                self.assertFalse(t.can_run)
                t.monitor(1,1,1)
                self.assertFalse(t.can_run)

    def test_budget(self):
        self.assertGreater(duration(),10)
        self.assertLess(duration(),10.05)
        self.assertIn("Lj vcc jx 7u",source())
