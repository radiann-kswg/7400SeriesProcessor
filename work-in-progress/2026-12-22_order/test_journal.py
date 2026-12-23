"""D107. 断電は 1 回の 1 バイト書込みで任意の値が残るモデル。"""
import unittest
from guard import record, restore
from journal import begin, finish


class JournalTest(unittest.TestCase):
    def setUp(self):
        self.old = record(0, 0, 0xA5)
        self.new = record(53, 0xA55A)
        self.ram = bytearray(self.old)
        self.write = self.ram.__setitem__

    def test_commit(self):
        self.assertTrue(begin(self.ram, self.write, 53, 0xA55A, retained=True))
        self.assertEqual(bytes(self.ram), self.new)
        self.assertFalse(begin(self.ram, self.write, 1, 0, retained=True))
        for n in range(16):
            self.assertFalse(finish(self.ram, self.write, 53, 0xA55A ^ (1 << n),
                                    retained=True, manual=True))
        for args in (dict(), dict(drained=True), dict(retained=True), dict(manual=True)):
            self.assertFalse(finish(self.ram, self.write, 53, 0xA55A, **args))
        self.assertFalse(finish(self.ram, self.write, 54, 0xA55A, retained=True, manual=True))
        self.assertEqual(bytes(self.ram), self.new)
        self.assertTrue(finish(self.ram, self.write, 53, 0xA55A, retained=True, manual=True))
        self.assertEqual(restore(self.ram), "clean")

    def test_cut(self):
        for phase, steps in (("begin", 9), ("finish", 2)):
            for cut in range(steps):
                for damage in range(256):
                    buf = bytearray(self.old if phase == "begin" else self.new)
                    count = 0
                    def store(i, byte):
                        nonlocal count
                        if count == cut:
                            buf[i] = damage
                            raise InterruptedError
                        buf[i] = byte
                        count += 1
                    with self.assertRaises(InterruptedError):
                        if phase == "begin":
                            begin(buf, store, 53, 0xA55A, retained=True)
                        else:
                            finish(buf, store, 53, 0xA55A, retained=True, manual=True)
                    allowed = {"clean": (self.old, record(53, 0xA55A, 0xA5)), "verify": (self.new,)}
                    if restore(buf) in allowed:
                        self.assertIn(bytes(buf), allowed[restore(buf)])
                    self.assertEqual(restore(buf, retained=False), "service")

    def test_readback_error(self):
        for i in range(8):
            def upset(k, b):
                self.ram[k] = b ^ int(k == i)
            self.ram[:] = self.old
            self.assertFalse(begin(self.ram, upset, 53, 0xA55A, retained=True))
        self.ram[:] = self.old
        self.assertFalse(begin(self.ram, self.write, 53, 0xA55A))
        self.assertEqual(bytes(self.ram), self.old)

    def test_unknown_cannot_complete(self):
        self.assertEqual(restore(self.old, retained="X"), "service")
        pins = dict(TOKEN=1, USED=1, WE_n=1, LOE_n=1, PWE_n=1, LBUF_n=1, PROBE=0, TRACK=0, FIRE=0)
        valid = dict(pins=pins, retained=True, drained=True, pulse_ok=True)
        cases = [dict(valid, pins={**pins, name: value})
                 for name in pins for value in ("X", None, "0", 2)]
        cases += [dict(valid, pins={k: v for k, v in pins.items() if k != name}) for name in pins]
        cases += [dict(valid, retained="X"), dict(valid, drained="X"), dict(retained=True, manual="X")]
        for options in cases:
            with self.subTest(options=options):
                self.ram[:] = self.new
                self.assertFalse(finish(self.ram, self.write, 53, 0xA55A, **options))
                self.assertEqual(bytes(self.ram), self.new)
        for a, w in (("X", 0xA55A), (53, "X"), (256, 0), (0, -1), (0, 65536)):
            other = bytearray(self.old)
            self.assertFalse(begin(other, other.__setitem__, a, w, retained=True))
            self.assertEqual(bytes(other), self.old)
            self.assertFalse(finish(self.ram, self.write, a, w, retained=True, manual=True))
            self.assertEqual(bytes(self.ram), self.new)
        self.ram[:] = self.old
        self.assertFalse(begin(self.ram, self.write, 53, 0xA55A, retained="X"))
        self.assertEqual(bytes(self.ram), self.old)

    def test_power_cycle(self):
        from pulse import Gate, build
        # 記録が完成した後は、任意の段での電源断・復帰で自動再始動しない。
        for end in range(7):
            self.ram[:] = self.old
            g = Gate(build())
            g.set(INIT_n=0)
            recorded = begin(self.ram, self.write, 53, 0xA55A, retained=True)
            g.set(INIT_n=1, PWR=1, STOP=1, FIX=1, Z=1, LOG=int(recorded), LOE_n=1, PWE_n=1)
            steps = [lambda: g.edge("GRANT"), lambda: g.set(PROBE=1),
                     lambda: g.set(PWE_n=0), lambda: g.set(TRACK=1, FIRE=1),
                     lambda: g.edge("TICK"), lambda: g.edge("TICK")]
            for step in steps[:end]:
                step()
            g.set(PWR=0, INIT_n=0, LOG=0)
            self.assertEqual(restore(self.ram), "verify")
            g.set(PWR=1, INIT_n=1, LOE_n=1, PWE_n=1)
            for step in steps:
                step()
                self.assertEqual((g.n["WE_n"], g.n["TOKEN"]), (1, 0))
            self.assertFalse(finish(self.ram, self.write, 53, None, retained=True, manual=True))
            self.assertFalse(finish(self.ram, self.write, 53, 0xA55A, retained=True))
            self.assertTrue(finish(self.ram, self.write, 53, 0xA55A, retained=True, manual=True))

    def test_end_to_end(self):
        from pulse import Gate, build
        for case in ("ok", "stale", "drop", "stuck", "early", "no_wait"):
            self.ram[:] = self.old
            g = Gate(build())
            g.set(INIT_n=0)
            log = begin(self.ram, self.write, 53, 0xA55A, retained=True)
            g.set(INIT_n=1, PWR=1, STOP=1, FIX=1, Z=1, LOG=int(log), LOE_n=1, PWE_n=int(case != "stale"))
            g.edge("GRANT")
            g.set(PROBE=1)
            g.set(PWE_n=0)
            g.set(TRACK=1, FIRE=1)
            g.edge("TICK")
            self.assertEqual(g.n["WE_n"], int(case == "stale"))
            started = g.n["WE_n"] == 0
            if case == "drop":
                g.set(PWE_n=1)
                g.set(PWE_n=0)
            g.edge("TICK")
            g.set(FIRE=0)
            if case != "early":
                g.set(TRACK=0)
                g.set(PROBE=0)
                g.set(PWE_n=int(case != "stuck"))
            # 読戻し値が偶然合っていても未完了や異常を消してはならない。
            ok = finish(self.ram, self.write, 53, 0xA55A, retained=True,
                        pins=g.n, pulse_ok=started and g.n['WE_n'] == 1, drained=case != "no_wait")
            self.assertEqual(ok, case == "ok")
            self.assertEqual(restore(self.ram), "clean" if ok else "verify")
