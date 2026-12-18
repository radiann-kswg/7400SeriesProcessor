"""Loader proposal. One tick is a settled panel interval, independent of CPU CK4."""
import unittest

from sim.loader import Loader, Scanner


class LoaderTests(unittest.TestCase):
    def test_scan_and_hold(self):
        s = Scanner()
        for digit in range(16):
            self.assertEqual((s.row, s.col), divmod(digit, 4))
            self.assertIsNone(s.sample(hit=True, stable=False))
            self.assertEqual(s.sample(hit=True, stable=True), digit)
            self.assertIsNone(s.sample(hit=True, stable=True))
            self.assertIsNone(s.sample(hit=False, stable=False))
            self.assertIsNone(s.sample(hit=True, stable=True))
            self.assertIsNone(s.sample(hit=False, stable=True))
        self.assertEqual((s.row, s.col), (0, 0))

    def test_keys_and_address(self):
        loader = Loader()
        loader.tick()
        for d in (1, 3, 10, 5, 15, 15):
            loader.tick(key=d)
            loader.tick(key=d)
            loader.tick()
        self.assertEqual(loader.ld, 0xA5FF)
        loader.tick(key="AS")
        self.assertEqual(loader.la, 255)
        loader.tick()
        for key, expected in (("RI", 0), ("RD", 255)):
            old = loader.la
            loader.tick(key=key)
            loader.tick(key=key)
            self.assertEqual(loader.la, old)
            loader.tick()
            self.assertEqual(loader.la, expected)

    def test_address_count_both_directions(self):
        loader = Loader()
        loader.tick()
        for key, direction in (("RI", 1), ("RD", -1)):
            for i in range(256):
                self.assertEqual(loader.tick(key=key)["la"], (i * direction) % 256)
                self.assertEqual(loader.tick()["la"], ((i + 1) * direction) % 256)

    def test_reject_keys_and_conflicts(self):
        for lock in (dict(run=True), dict(panel_ok=False), dict(want_run=True)):
            loader = Loader()
            loader.tick()
            for key in (1, None, "AS", None, "RI", None, "RD", None, "WI", None):
                self.assertTrue(loader.tick(key=key, **lock)["pwe_n"])
            self.assertEqual((loader.la, loader.ld), (0, 0))
        loader = Loader()
        loader.tick()
        for key in ("RI", "MULTI", "RD", None):
            loader.tick(key=key)
        self.assertEqual(loader.la, 0)


class ProgramInterfaceTests(unittest.TestCase):
    faults = {"ce2": 0, "power_good": 0, "rst_n": 0, "run": 1, "t0_n": 1}

    def setUp(self):
        self.start_panel()

    def start_panel(self):
        from sim.pmem_card import ProgramCard
        self.panel, self.card = Loader(), ProgramCard()
        self.bus = self.card.cycle()

    def step(self, *, run=0, t0_n=0, ce2=1, power_good=1, rst_n=1, **controls):
        # 非同期の禁止を先に反映。許可時は PM-GUARD の整定済み INHIBIT を使う。
        available = ce2 and power_good and rst_n and not (self.bus["INHIBIT"] or t0_n)
        pins = self.panel.tick(run=run, panel_ok=available, lbuf_n=self.bus["LBUF_n"],
                               **controls)
        self.request = pins.pop("run_sw")
        self.bus = self.card.cycle(**pins, run=run, t0_n=t0_n, ce2=ce2,
                                   power_good=power_good, rst_n=rst_n)
        self.assertFalse(self.bus["loader_drive"] and self.bus["ram_drive"])
        return (self.bus["LOE_n"], self.bus["PWE_n"], self.bus["WE_n"],
                self.bus["pa"], self.request)

    def load(self, address, word):
        self.step()
        for key in (address >> 4, address & 15, "AS", word >> 12, word >> 8 & 15,
                    word >> 4 & 15, word & 15):
            self.step(key=key)
            self.step()
        self.step(write=True)
        self.step(write=True)
        self.assertEqual((self.bus["ir"], self.bus["WE_n"]), (word, 1))

    def test_write_release_read_run(self):
        from sim.clock import ClockCard
        clock = ClockCard()
        clock.eval(reset=1)
        self.load(255, 0xA55A)
        self.assertEqual(self.step(write=True, key="WI"), (0, 0, 0, 255, 0))
        for key, expected in [
            ("WI", (0, 0, 0, 255, 0)), (None, (0, 1, 1, 255, 0)),
            (None, (1, 1, 1, 0, 0)), (None, (1, 1, 1, 0, 1))
        ]:
            self.assertEqual(self.step(key=key, want_run=True), expected)
            clock.eval(run_sw=self.request)
            n = clock.eval(step=1, run_sw=self.request)
            self.assertEqual((n["RUN"], n["T0_n"]), (expected[-1], 0))
        self.assertEqual(self.card.words, [0] * 255 + [0xA55A])
        clock.eval(run_sw=1)
        self.assertEqual(clock.eval(step=1, run_sw=1)["T0_n"], 1)

    def test_first_clock_requires_settled_panel(self):
        from sim.clock import ClockCard
        # D34 の反例。解除直後に CK4 が先着すると、接点が RUN でも 6Q はまだ L。
        clock = ClockCard()
        clock.eval(reset=1)
        self.step(rst_n=0, want_run=True)
        clock.eval(run_sw=self.request)
        self.assertEqual(clock.eval(step=1, run_sw=self.request)["RUN"], 0)
        self.step(want_run=True)  # pmem の ARM 復帰
        self.step(want_run=True)  # パネルが READ を確認
        clock.eval(run_sw=self.request)
        self.assertEqual(clock.eval(step=1, run_sw=self.request)["RUN"], 1)

    def test_edges_before_panel_ready_keep_stop(self):
        from sim.clock import ClockCard
        # D34 の直し方によらず守る性質。READ を確かめる前の CK4↑ は何回来ても命令を始めない。
        clock = ClockCard()
        clock.eval(reset=1)
        self.step(rst_n=0, want_run=True)
        for _ in range(8):
            clock.eval(run_sw=self.request)
            n = clock.eval(step=1, run_sw=self.request)
            self.assertEqual((n["RUN"], n["T0_n"]), (0, 0))
        self.step(want_run=True)
        self.step(want_run=True)
        clock.eval(run_sw=self.request)
        n = clock.eval(step=1, run_sw=self.request)
        self.assertEqual((n["RUN"], n["T0_n"]), (1, 0))
        clock.eval(run_sw=self.request)
        self.assertEqual(clock.eval(step=1, run_sw=self.request)["T0_n"], 1)

    def test_conflict_during_wi_retains_address_for_readback(self):
        for conflict in ("MULTI", "AS", "RI", "RD", 0):
            with self.subTest(conflict=conflict):
                self.start_panel()
                self.load(255, 0xA55A)
                self.assertEqual(self.step(write=True, key="WI"), (0, 0, 0, 255, 0))
                # 解放を観測せずに別キーを検出。駆動を保ったまま書込みだけを終える。
                self.assertEqual(self.step(write=True, key=conflict), (0, 1, 1, 255, 0))
                for key in (conflict, "WI", None, "WI"):
                    self.assertEqual(self.step(write=True, key=key), (1, 1, 1, 255, 0))
                self.assertEqual(self.step(key="WI", want_run=True), (1, 1, 1, 255, 0))
                self.assertEqual(self.step(), (1, 1, 1, 255, 0))
                self.assertEqual((self.bus["ir"], self.panel.ld), (0xA55A, 0xA55A))

    def test_loss_of_permission_during_hold_cancels_increment(self):
        for fault, level in self.faults.items():
            with self.subTest(fault=fault):
                self.start_panel()
                self.load(7, 0xF03C)
                self.assertEqual(self.step(write=True, key="WI")[2], 0)
                self.assertEqual(self.step(write=True), (0, 1, 1, 7, 0))
                self.step(**{fault: level})
                for _ in range(3):
                    self.assertEqual(self.step(), (1, 1, 1, 7, 0))

    def test_interruption_does_not_replay_or_advance(self):
        for fault, fault_level in self.faults.items():
            self.load(7, 0xF03C)
            self.assertEqual(self.step(write=True, key="WI")[2], 0)
            self.assertEqual(self.step(write=True, key="WI", **{fault: fault_level})[2], 1)
            for write, key in ((1, "WI"), (0, "WI"), (1, None), (1, "WI"), (0, None)):
                self.assertEqual(self.step(write=write, key=key)[2], 1)
                self.assertEqual(self.panel.la, 7)
            self.assertEqual(self.bus["ir"], 0xF03C)

    def test_no_write_before_bus_grant_and_key_repress(self):
        self.step()
        for _ in range(4):
            self.assertEqual(self.step(write=True, key="WI")[2], 1)
        self.step(write=True)
        self.assertEqual(self.step(write=True, key="WI")[2], 0)
        self.step(write=True)
        self.step(write=True)
        self.assertEqual(self.panel.la, 1)
        self.assertEqual(self.step(write=True, want_run=True)[-1], 0)

    def test_all_handshake_combinations(self):
        from collections import Counter
        from itertools import product

        states = ("LOCK", "READ", "SELECT", "WRITE", "PULSE", "HOLD", "RETURN")
        counts, hazards = Counter(), 0
        for state, key, fresh, run, ok, buf, write, want in product(
                states, (None, "WI", "MULTI"), *[(0, 1)] * 6):
            # 到達しない組も含め、区間の入口で状態を直接与える。
            panel = Loader()
            panel.state = state
            panel.previous = None if fresh else "MULTI"
            pins = panel.tick(key=key, run=run, panel_ok=ok, lbuf_n=buf,
                              write=write, want_run=want)
            stopped = ok and not run
            pulse = stopped and not buf and key == "WI" and (
                state == "PULSE" or (state == "WRITE" and fresh and write and not want))
            self.assertEqual(pins["pwe_n"], int(not pulse))
            self.assertEqual(pins["la"], int(stopped and not buf and state == "HOLD" and fresh))
            self.assertEqual(panel.previous is None, key is None)
            if stopped and not buf and state == "HOLD" and not fresh:
                self.assertEqual(panel.state, "RETURN")
            self.assertLessEqual(pins["run_sw"], pins["loe_n"])
            self.assertLessEqual(pins["loe_n"], pins["pwe_n"])
            if want and pulse:
                hazards += 1
            counts[panel.state] += 1
        # 独立した Wolfram の列挙結果と照合する。
        self.assertEqual([counts[q] for q in states], [1124, 44, 24, 29, 9, 16, 98])
        self.assertEqual(hazards, 4)

    def test_run_loaded_comparison(self):
        from sim.asm import assemble
        from sim.ctrl import CtrlCard
        from sim.exchange import compare8
        from sim.io8 import Io8
        from sim.machine import Machine
        from sim.structural import Structural
        from sim.tests.test_ctrl import drive

        words = assemble("LDI 15\nOUT 9\nLDI 14\nOUT 10\nIN 9\nOUT 8\nHLT")
        for address, word in enumerate(words):
            self.load(address, word)
            self.step(write=True, key="WI")
            self.step(write=True)
            self.step()
            self.step()
        self.assertEqual(self.step(want_run=True)[-1], 1)

        # 命令モデルには元の語、信号モデルには PC から読み戻した語だけを渡す。
        ref, cpu = Machine(words), Structural([0] * 256)
        ctrl, port = CtrlCard(), Io8()
        for _ in words:
            self.assertEqual(cpu.pc, ref.pc)
            ir = self.card.cycle(run=1, pc=cpu.pc)["ir"]
            self.assertEqual(ir, words[ref.pc])
            cpu.rom[cpu.pc] = ir
            op, fn = ir >> 12, ir >> 8 & 15
            for phase in (0, 1, 2, 3, 0):
                pins = drive(ctrl, op, phase, fn=fn)
                port.eval(fn, pins["INRD_n"], pins["OSTB_n"], cpu.a, 0)
            ref.in_ports[9] = 4  # 15 > 14
            cpu.in_ports[9] = compare8(cpu.out[9], cpu.out[10])
            ref.step()
            cpu.cycle()
            self.assertEqual((cpu.a, cpu.out), (ref.a, ref.out))
        self.assertTrue(ref.halted)
        self.assertEqual((port.q, cpu.out[8], cpu.out[:4]), (4, 4, [0] * 4))

    def test_manual_write_readback(self):
        for address in range(256):
            word = (address << 8) | (255 - address)
            self.load(address, word)
            self.step(write=True, key="WI")
            self.step(write=True)
            self.step()
            self.step()
            self.step(key="RD")
            self.assertEqual(self.step()[3], address)
            self.assertEqual(self.bus["ir"], word)
            self.assertEqual(self.bus["word_led"], word)
