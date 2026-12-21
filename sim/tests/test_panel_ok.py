"""版 A の端子は変更せず、別案の信号を pmem とパネルの間に挿入する。"""
from itertools import product
import unittest

from sim.clock import ClockCard
from sim.loader import Loader
from sim.panel_ok import Permit, RecheckedLoader, receive, transmit
from sim.pmem_card import ProgramCard


class PanelOKTests(unittest.TestCase):
    def setUp(self):
        self.card, self.panel, self.permit = ProgramCard(), Loader(), Permit()
        self.bus = self.card.cycle(rst_n=0)

    def step(self, *, cable=True, run=0, t0_n=0, ce2=1, power_good=1, rst_n=1, **keys):
        # 前区間の ARM と今回の非同期禁止を反映。下降半周期の後、状態を更新する。
        ready = ce2 and power_good and rst_n
        tx = transmit(ready, self.bus["ARM"], t0_n)
        ok = self.permit.falling(tx if cable else None, run)
        pins = self.panel.tick(panel_ok=ok, lbuf_n=self.bus["LBUF_n"], run=run, **keys)
        request = pins.pop("run_sw")
        self.bus = self.card.cycle(**pins, run=run, t0_n=t0_n, rst_n=rst_n,
                                   ce2=ce2, power_good=power_good)
        self.assertFalse(self.bus["loader_drive"] and self.bus["ram_drive"])
        return self.panel.state, self.bus["WE_n"], self.panel.la, request

    def test_gates_and_open_circuit(self):
        for inputs in product((0, 1), repeat=5):
            ready, arm, t0_n, run, cable = inputs
            tx = transmit(ready, arm, t0_n)
            self.assertEqual(tx, inputs[:3] == (1, 1, 0))
            self.assertEqual(receive(tx if cable else None, run), inputs == (1, 1, 0, 0, 1))

    def test_d34_and_manual_step(self):
        clk = ClockCard()
        clk.eval(reset=1)
        for key, expected in [(None, 0), (None, 0), ("WI", 0), (None, 1)]:
            _, we, _, request = self.step(want_run=True, key=key)
            self.assertEqual((request, we), (expected, 1))
            clk.eval(run_sw=request)
            pins = clk.eval(run_sw=request, step=1)
            self.assertEqual((pins["RUN"], pins["T0_n"]), (expected, 0))
        self.assertEqual(self.step(run=1, want_run=True), ("LOCK", 1, 0, 1))
        clk.eval(run_sw=1)
        self.assertEqual(clk.eval(run_sw=1, step=1)["T0_n"], 1)

    def pulse(self):
        self.panel.la, self.panel.ld = 255, 0xA55A
        for state in ("LOCK", "LOCK", "READ", "SELECT", "WRITE"):
            self.assertEqual(self.step(write=state in ("SELECT", "WRITE"))[:2], (state, 1))
        self.assertEqual(self.step(key="WI", write=True), ("PULSE", 0, 255, 0))

    def test_end_write(self):
        for key, address in [(None, 0), ("RI", 255)]:
            self.setUp()
            self.pulse()
            self.assertEqual(self.step(key=key, want_run=True), ("HOLD", 1, 255, 0))
            self.assertEqual(self.step(want_run=True), ("RETURN", 1, address, 0))
            self.assertEqual(self.step(want_run=True), ("READ", 1, address, 1))
            self.assertEqual(self.card.words, [0] * 255 + [0xA55A])

    def test_loss_in_pulse_or_hold_and_no_replay(self):
        for stage, fault in product(("PULSE", "HOLD"),
                                    ("cable", "power_good", "ce2", "rst_n", "t0_n", "run")):
            self.setUp()
            self.pulse()
            if stage == "HOLD":
                self.step()
            self.assertEqual(self.step(**{fault: int(fault in ("run", "t0_n"))}), ("LOCK", 1, 255, 0))
            for _ in range(4):
                self.assertEqual(self.step(key="WI", write=True), ("LOCK", 1, 255, 0))
            self.assertEqual(self.step(), ("READ", 1, 255, 0))

    def test_break_between_samples(self):
        self.pulse()
        self.assertFalse(self.permit.clear_if_lost(None, 0))
        self.assertEqual(self.step(), ("LOCK", 1, 255, 0))
        self.assertEqual(self.step(), ("READ", 1, 255, 0))

    def pending(self):
        self.panel = RecheckedLoader()
        self.panel.la, self.panel.ld = 255, 0xA55A
        for state in ("LOCK", "LOCK", "READ", "SELECT", "WRITE"):
            self.assertEqual(self.step(write=state in ("SELECT", "WRITE"))[0], state)
        self.assertEqual(self.step(key="WI", write=True), ("CHECK", 1, 255, 0))
        self.assertEqual((self.bus["LBUF_n"], self.bus["PWE_n"]), (0, 1))
        self.assertEqual(self.card.words, [0] * 256)

    def test_recheck_commit_then_release(self):
        clk = ClockCard()
        clk.eval(reset=1)
        self.pending()
        for keys, expected in (
            (dict(key="WI", write=True), ("PULSE", 0, 255, 0)),
            (dict(key="WI", want_run=True), ("PULSE", 0, 255, 0)),
            (dict(want_run=True), ("HOLD", 1, 255, 0)),
            (dict(want_run=True), ("RETURN", 1, 0, 0)),
            (dict(want_run=True), ("READ", 1, 0, 1)),
        ):
            result = self.step(**keys)
            self.assertEqual(result, expected)
            request = result[-1]
            clk.eval(run_sw=request)
            pins = clk.eval(run_sw=request, step=1)
            self.assertEqual((pins["RUN"], pins["T0_n"]), (expected[-1], 0))
        clk.eval(run_sw=1)
        self.assertEqual(clk.eval(run_sw=1, step=1)["T0_n"], 1)
        self.assertEqual(self.card.words, [0] * 255 + [0xA55A])

    def test_recheck_cancel_and_no_replay(self):
        for cause in (dict(cable=False), dict(power_good=0), dict(ce2=0), dict(rst_n=0),
                      dict(t0_n=1), dict(run=1), dict(key=None), dict(key="MULTI"),
                      dict(key="RI"), dict(write=False), dict(want_run=True)):
            with self.subTest(cause=cause):
                self.setUp()
                self.pending()
                args = dict(key="WI", write=True)
                args.update(cause)
                state, we, la, request = self.step(**args)
                lost = set(cause) & {"cable", "power_good", "ce2", "rst_n", "t0_n", "run"}
                self.assertEqual(state, "LOCK" if lost else "RETURN")
                self.assertEqual((we, la, request), (1, 255, 0))
                for _ in range(4):
                    self.assertEqual(self.step(key="WI", write=True)[1:], (1, 255, 0))
                self.assertEqual(self.step(), ("READ", 1, 255, 0))
                self.assertEqual(self.card.words, [0] * 256)

    def test_recheck_inputs(self):
        for ok, run, buf, write, want, key in product(
                (0, 1), (0, 1), (0, 1), (0, 1), (0, 1), (None, "WI", "MULTI", "AS", "RI", 7)):
            panel = RecheckedLoader()
            panel.state, panel.previous, panel.la, panel.ld = "CHECK", "WI", 255, 0xA55A
            out = panel.tick(panel_ok=ok, run=run, lbuf_n=buf, write=write, want_run=want, key=key)
            valid = (ok, run, buf, write, want, key) == (1, 0, 0, 1, 0, "WI")
            expected = "LOCK" if not ok or run or buf else ("PULSE" if valid else "RETURN")
            self.assertEqual(panel.state, expected)
            self.assertEqual((out["pwe_n"], out["loe_n"]), (int(not valid),) * 2)
            self.assertEqual((out["la"], out["data"]), (255, 0xA55A))
            self.assertEqual(out["run_sw"], int(run and want))

    def test_two_sample_window(self):
        # WRITE・直前全解放から。1 回目の不成立を 2 回目の新規 WI で取り返せない。
        inputs = list(product((0, 1), repeat=6))
        valid = (1, 0, 0, 1, 0, 1)
        for first, last in product(inputs, repeat=2):
            panel = RecheckedLoader()
            panel.state = "WRITE"
            for i, sample in enumerate((first, last)):
                ok, run, buf, write, want, wi = sample
                pins = panel.tick(panel_ok=ok, run=run, lbuf_n=buf, write=write,
                                  want_run=want, key="WI" if wi else None)
                if i == 0:
                    self.assertEqual(pins["pwe_n"], 1)
            self.assertEqual(pins["pwe_n"] == 0, first == last == valid, (first, last))

    def test_break_at_first_or_final_sample(self):
        # 受端に直前の H が残る 50 ns と、放電済みの次の正縁を区別。
        from math import exp
        for elapsed, expected in ((60050, ("LOCK", 1, 255, 0)), (50, ("PULSE", 0, 255, 0))):
            with self.subTest(ns_since_open=elapsed):
                self.setUp()
                self.pending()
                voltage = .00231 + (5.25 - .00231) * exp(-elapsed / 115.5)
                self.assertTrue(voltage < .5 or voltage > 2.1)
                # 残留 H を接続時と同じ論理値で入力。短い WE_n の成否は扱わない。
                actual = self.step(key="WI", write=True, cable=voltage > 2.1)
                self.assertEqual(actual, expected)
                self.assertEqual(self.bus["PWE_n"], expected[1])
                self.assertEqual(self.step(key="WI", write=True, cable=False), ("LOCK", 1, 255, 0))
                if elapsed == 60050:
                    self.assertEqual(self.card.words[255], 0)

    def test_open_before_wi(self):
        for _ in range(3):
            self.step()
        self.step(write=True)
        self.assertEqual(self.step(write=True)[0], "WRITE")
        self.panel.ld = 0xA55A
        for cable in (False, True, True, True):
            self.assertEqual(self.step(cable=cable, write=True, key="WI"), ("LOCK", 1, 0, 0))
        self.assertEqual(self.card.words, [0] * 256)
