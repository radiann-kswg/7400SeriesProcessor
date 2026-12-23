"""D139。観測点は SRAM の WE_n、処理中記録と正常完了。"""
from itertools import product
import unittest

import guard
from aux_guard import Trial


class DetachTest(unittest.TestCase):
    def test_unknown_link(self):
        for key in ("left","right","powered"):
            t = Trial(**{key: "X"})
            t.link()
            t.grant()
            self.assertFalse(t.logged)
            self.assertFalse(t.can_run)

    def test_lost_even_briefly_before_fire(self):
        t = Trial()
        t.grant()
        t.ask()
        t.link(left=False)
        t.link()
        self.assertEqual(t.tick(), 1)
        self.assertEqual(guard.restore(t.ram), "verify")
        self.assertFalse(t.finish())

    def test_all_breaks_and_reconnect(self):
        for contacts in product((False, True), repeat=3):
            for phase, reconnect in product(range(5), (False, True)):
                with self.subTest(contacts=contacts, phase=phase, reconnect=reconnect):
                    t = Trial()
                    def inject(step):
                        if step == phase:
                            t.link(*contacts)
                            if reconnect:
                                t.link()
                    inject(0)  # 記録前
                    t.grant()
                    inject(1)
                    t.ask()
                    inject(2)
                    starts = all(contacts) or phase >= 3
                    self.assertEqual(t.tick(), int(not starts))
                    inject(3)  # 書込み中。接点だけでは幅を縮めない
                    self.assertEqual(t.g.n["WE_n"], int(not starts))
                    self.assertEqual([t.tick(), t.tick()], [1, 1])
                    inject(4)
                    self.assertEqual(t.finish(), all(contacts))
                    clean = all(contacts) or phase == 0
                    self.assertEqual(guard.restore(t.ram), "clean" if clean else "verify")
                    self.assertEqual(t.can_run, all(contacts))

    def test_voltage_loss_during_pulse(self):
        for window in product((0, 1), repeat=4):
            t = Trial()
            t.grant()
            t.ask()
            self.assertEqual(t.tick(), 0)
            t.supply(*window)
            self.assertEqual(t.g.n["WE_n"], int(not all(window)))
            t.supply(1, 1, 1, 1)
            self.assertEqual(t.tick(), 1)
            self.assertEqual(t.finish(), all(window))

    def test_manual_release_only_after_fresh_match(self):
        t = Trial()
        t.grant()
        self.assertFalse(t.release(53, 0xA55A, manual=True))
        self.assertEqual(guard.restore(t.ram), "verify")
        t.ask()
        self.assertEqual(t.tick(), 0)
        t.link(right=False)
        t.link()
        self.assertFalse(t.release(53, 0xA55A, manual=True))
        t.link(right=False)
        self.assertEqual(t.tick(), 1)
        self.assertFalse(t.finish())
        self.assertFalse(t.release(53, 0xA55A, manual=True))
        t.link()
        for bit in range(24):
            address, word = divmod(0x35A55A ^ (1 << bit), 65536)
            self.assertFalse(t.release(address, word, manual=True))
        self.assertFalse(t.release(53, None, manual=True))
        self.assertFalse(t.release(53, 0xA55A, manual=False))
        for pin in ("TOKEN","SAFE","WE_n","LBUF_n","LOE_n","PWE_n","PROBE","TRACK","FIRE"):
            old = t.g.n[pin]
            for v in ("X", None):
                t.g.n[pin] = v
                self.assertFalse(t.release(53, 0xA55A, manual=True))
                self.assertEqual(guard.restore(t.ram), "verify")
            t.g.n[pin] = old
        self.assertFalse(t.release(53, 0xA55A, manual="X"))
        self.assertTrue(t.release(53, 0xA55A, manual=True))
        self.assertEqual(guard.restore(t.ram), "clean")
        self.assertFalse(t.can_run)  # 別の STOP → RUN 操作が必要

    def test_detach_before_each_record_byte(self):
        for cut in range(12):  # 無効化 1、先行記録 8、完了印 2、正常 1
            t = Trial()
            count = 0
            write = t.store
            def store(i, b):
                nonlocal count
                if count == cut:
                    t.link(powered=False)
                    t.link()
                write(i, b)
                count += 1
            t.store = store
            t.grant()
            t.ask()
            self.assertEqual((t.tick(), t.tick()), (int(cut < 9), 1))
            self.assertEqual(t.finish(), cut == 11)
            self.assertEqual(guard.restore(t.ram), {0: "clean", 9: "verify", 11: "clean"}.get(cut, "service"))
            self.assertEqual(t.can_run, cut == 11)

    def test_second_break_between_manual_mark_bytes(self):
        t = Trial()
        t.grant()
        t.link(left=False)
        t.link()
        write = t.store
        def interrupted(i, b):
            write(i, b)
            if i == 6:
                t.link(right=False)
                t.link()
        t.store = interrupted
        self.assertFalse(t.release(53, 0xA55A, manual=True))
        self.assertEqual(guard.restore(t.ram), "service")

    def test_invalid_request_and_missing_at_start(self):
        for t in (Trial(left=False), Trial(right=False), Trial(powered=False),
                  Trial(window=(0, 1, 1, 1)), Trial(frames=(None, None, None))):
            t.link()
            t.supply(1, 1, 1, 1)
            t.grant()
            t.ask()
            self.assertEqual(t.tick(), 1)
            self.assertFalse(t.finish())
            self.assertFalse(t.can_run)

    def test_late_detection_and_stalled_clock_counterexamples(self):
        # 物理開放済みでも pmem が観測できていない間の TICK↑。
        t = Trial()
        t.grant()
        t.ask()
        self.assertEqual(t.tick(), 0)
        t.link(left=False)
        for _ in range(5):  # TICK が来なければ離脱だけでは終了しない
            t.link(left=False)
            self.assertEqual(t.g.n["WE_n"], 0)
        self.assertEqual(t.tick(), 1)
        self.assertFalse(t.finish())

    def test_wrong_word_and_loader_response(self):
        for bad in (False, True):
            t = Trial()
            t.grant()
            t.ask()
            if bad:
                t.g.set(PWE_n=1)
                t.g.set(PWE_n=0)
            self.assertEqual([t.tick(), t.tick()], [int(bad), 1])
            self.assertFalse(t.finish(word=0xA55B if not bad else 0xA55A))
            self.assertFalse(t.finish())
            self.assertFalse(t.can_run)
            self.assertEqual(guard.restore(t.ram), "verify")
            self.assertTrue(t.release(53, 0xA55A, manual=True))

    def test_loader_exception_does_not_cover_aux(self):
        loader = guard.Guard(cut=3, lag=2, delay=4)
        self.assertEqual(loader.run(), (1, False, True))
        self.assertEqual((loader.permit, loader.start), (0, 4))
        failures = []
        for lead, delay in product(range(5), repeat=2):
            t = Trial()
            t.grant()
            t.ask()
            # 本接点の離脱と TICK は時刻 4。競合時は TICK が先の順序も必要。
            for step in range(9):
                if step == 4 and not t.tick():
                    failures.append((lead, delay))
                if step == 4 - lead + delay:
                    t.link(right=False)
            self.assertEqual(t.tick(), 1)
            self.assertFalse(t.finish())
        self.assertEqual(failures, [(i, j) for i in range(5) for j in range(i, 5)])

    def test_single_open_during_permission(self):
        for pin, length, delay in product(("left", "right"), (1, 2, 3), (1, 2, 3)):
            t = Trial()
            t.grant()
            t.ask()
            t.open_for(pin, length, delay)
            # 伝達に必要な幅未満の開放は観測できない反例。
            self.assertEqual(t.tick(), int(length >= delay))
            self.assertEqual(t.tick(), 1)
            self.assertEqual(t.finish(), length < delay)
