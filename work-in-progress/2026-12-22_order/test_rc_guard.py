"""D146・147。両時計停止中は事象の間に tick() も watch() も呼ばない。"""
from itertools import product
import unittest

from guard import restore
from rc_guard import RCGuard, bounds, recharge


def start(**kwargs):
    t = RCGuard(**kwargs)
    t.grant()
    t.ask()
    return t


class RCGuardTest(unittest.TestCase):
    def test_charge_and_reset_limits(self):
        b = bounds()
        self.assertGreater(b["first"], .535+.030)
        self.assertGreater(b["clr_low"], .020)
        self.assertLess(b["we_high"]+5+.5, 10.5)
        self.assertGreater(b["drain"], 32*.8)  # 25.6 µs は短い
        self.assertLess(b["drain"], (40-1)*.8)
        self.assertGreater(bounds(3300)["first"], .045)
        self.assertLess(bounds(3300)["first"], .565)
        self.assertGreater(bounds(6800)["we_high"]+5+.5, 10.5)
        self.assertGreater(recharge(4), 1.2)
        self.assertLess(recharge(31.2), .38)

    def test_closed_loop_no_clock(self):
        for broken in (False,True):
            t = start()
            if broken:
                i, = [i for i, (_, _, out) in enumerate(t.g.gates) if out=="DRIVE"]
                t.g.gates[i] = (any, ["GND","GND"], "DRIVE")
            self.assertEqual(t.tick(),0)
            t.elapse(4.206)
            self.assertEqual(t.g.n["WE_n"],0)
            t.elapse(.001)
            self.assertEqual(t.g.n["WE_n"],int(not broken))
            t.elapse(32)
            self.assertEqual((t.g.n["TRIP_n"],t.g.n["RC_OK"]),(1,int(broken)))
            self.assertEqual(t.g.n["WE_n"],int(not broken))

    def test_short_pulse_does_not_expire(self):
        t = start()
        t.tick()
        t.elapse(.565)
        t.tick()
        t.elapse(32)
        self.assertEqual((t.g.n["WE_n"],t.g.n["RC_OK"]),(1,1))

    def test_lock_disarmed_until_fresh_session(self):
        for init, dwell in product((False, True), (39, 40)):
            t = start(sensor_ok=init, idle_samples=dwell)
            self.assertEqual(t.tick(), int(not init or dwell < 40))
        t = start()
        t.lock(False)
        t.lock(True)
        self.assertEqual(t.tick(), 1)
        self.assertFalse(t.finish())

    def test_both_halt_at_either_level(self):
        for tick, watch, loss in product((0,1), (0,1), ("none","left","right","lock")):
            t = start()
            self.assertEqual(t.tick(), 0)
            t.g.set(TICK=tick, WATCH=watch)  # 固定したレベルのみ。以後は縁なし
            if loss=="lock":
                t.lock(False)
            elif loss!="none":
                t.link(**{loss: False})
            self.assertEqual(t.g.n["WE_n"], 0)
            t.sense(True)
            self.assertEqual((t.g.n["WE_n"],t.g.n["RC_OK"],t.g.n["TOKEN"]), (1,0,0))
            t.sense(False)
            t.lock(True)
            t.link()
            self.assertFalse(t.can_run)
            self.assertEqual(t.tick(), 1)
            for _ in range(41):
                t.watch()
            self.assertFalse(t.finish())
            self.assertEqual(restore(t.ram), "verify")
            self.assertFalse(t.release(52,0xA55A,manual=True))
            self.assertFalse(t.release(53,0xA55B,manual=True))
            self.assertFalse(t.release(53,0xA55A,manual=False))
            self.assertTrue(t.release(53,0xA55A,manual=True))
            self.assertFalse(t.can_run)
            self.assertEqual(t.tick(), 1)

    def test_no_probe_or_automatic_mark_on_expiry(self):
        for when in ("idle","before","after","never"):
            t = start()
            if when=="idle":
                t.sense(True)
            self.assertEqual(t.tick(), int(when=="idle"))
            if when=="before":
                t.sense(True)
            self.assertEqual(t.tick(), 1)
            if when=="after":
                t.sense(True)
            for _ in range(5):
                t.watch()
            self.assertEqual(t.finish(), when=="never")
            self.assertEqual(restore(t.ram), "clean" if when=="never" else "verify")

    def test_new_fault_between_manual_marks(self):
        for pin in ("sensor","lock"):
            t = start()
            t.tick()
            t.sense(True)
            t.sense(False)
            for _ in range(41):
                t.watch()
            self.assertFalse(t.finish())
            store = t.store
            def interrupted(i, byte):
                store(i,byte)
                if i==6:
                    t.sense(True) if pin=="sensor" else t.lock(False)
            t.store = interrupted
            self.assertFalse(t.release(53,0xA55A,manual=True))
            self.assertNotEqual(restore(t.ram), "clean")

    def test_watch_or_power_still_stops_a_failed_rc(self):
        for pin in ("WATCH","STOP","PWR","INIT_n","none"):
            t = start()
            t.tick()
            if pin=="WATCH":
                for _ in range(5):
                    t.watch()
            elif pin!="none":
                t.g.set(**{pin:0})
            self.assertEqual(t.g.n["WE_n"], int(pin!="none"))
            self.assertEqual(restore(t.ram), "verify")
