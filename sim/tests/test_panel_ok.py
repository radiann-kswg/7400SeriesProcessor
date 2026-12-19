"""版 A の端子は変更せず、別案の信号を pmem とパネルの間に挿入する。"""
from itertools import product
import unittest

from sim.clock import ClockCard
from sim.loader import Loader
from sim.panel_ok import Permit, receive, transmit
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

    def test_open_before_wi(self):
        for _ in range(3):
            self.step()
        self.step(write=True)
        self.assertEqual(self.step(write=True)[0], "WRITE")
        self.panel.ld = 0xA55A
        for cable in (False, True, True, True):
            self.assertEqual(self.step(cable=cable, write=True, key="WI"), ("LOCK", 1, 0, 0))
        self.assertEqual(self.card.words, [0] * 256)
