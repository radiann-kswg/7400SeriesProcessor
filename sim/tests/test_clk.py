"""clk の CK4、T0〜T3 と RUN の実配線を外部から観測する。"""
import unittest
from itertools import product

from scripts.gen_card import load_card
from sim.clock import ClockCard
from sim.tests.test_cards import system_signals


class TestClk(unittest.TestCase):
    def test_oscillator_protection_and_open_collectors(self):
        pins = {part["ref"]: part["pins"] for part in load_card("clk")["components"]}
        self.assertEqual((pins["U1"]["6"], pins["U1"]["11"]), ("GND", "VCC"))
        for ref, signal in (("R6", "DIV_I"), ("R8", "AUTO"), ("R17", "PH_R_n"), ("R18", "PH_G_n")):
            self.assertCountEqual(pins[ref].values(), ["VCC", signal])
        self.assertEqual(pins["D1"], {"1": "VCC", "2": "KR", "3": "KG", "4": "NC"})
        for ref, colour in (("R15", "R"), ("R16", "G")):
            self.assertCountEqual(pins[ref].values(), ["K" + colour, f"PH_{colour}_n"])
        for ref, node, pin in (("R19", "STEP_RC", "5"), ("R13", "RST_RC", "1")):
            self.assertCountEqual(pins[ref].values(), [node, pins["U3"][pin]])
            self.assertNotEqual(pins["U3"][pin], node)

    def test_connector(self):
        nets = system_signals()
        csw = nets["CSWIN"]
        self.assertEqual(csw["from"], ["CSW"])
        inputs = {pin for dst in csw["to"] for pin in dst["label"].split(" / ")}
        self.assertEqual(len(inputs), csw["width"])
        self.assertEqual(nets["RESET_SW"]["from"], ["CSW", "PMPWR"])
        self.assertEqual(nets["RESET_SW"]["to"], ["DEB"])
        self.assertEqual(nets["RUN_SW"]["to"], ["PHHOLD"])
        phases = nets["T0_n / T2_n / T3_n"]
        self.assertEqual(phases["from"], ["PHDEC"])
        self.assertCountEqual(phases["to"], ["GLUE", {"block": "PMGUARD", "label": "T0_n"}])
        self.assertEqual(nets["RUN"]["from"], ["RUNSYNC"])
        self.assertEqual(nets["RST_n"]["from"], ["DEB"])
        self.assertCountEqual(load_card("clk")["connector"]["signals"],
                              list(inputs) + ["RESET_SW", "RUN_SW", "RUN", "RST_n"] + phases["name"].split(" / ")
                              + ["VCC"] * 2 + ["GND"] * 10)

    def test_divider_and_auto(self):
        for tap in (2, 16, 64, 256):
            c = ClockCard()
            cfg = dict(manual=0, tap=tap, run_sw=1)
            self.check(c.eval(reset=1, **cfg), 0, 0)
            for count in range(1, 5 * tap + 1):
                n = c.eval(osc=1, step=1, **cfg)
                self.assertEqual(n["CK4"], int((count - 1) % tap < tap // 2))
                n = c.eval(osc=0, **cfg)
                self.assertEqual(n["CK4"], int(count % tap < tap // 2))
                edges = count // tap
                self.check(n, int(edges > 0), max(0, edges - 1) % 4)

    def check(self, n, run, phase):
        q1, q2 = ((0, 0), (1, 0), (1, 1), (0, 1))[phase]
        self.assertEqual((n["RUN"], n["Q1"], n["Q2"]), (run, q1, q2))
        self.assertEqual((n["PH_R_n"], n["PH_G_n"]), (1 - q1, 1 - q2))
        self.assertEqual([n[f"T{i}_n"] for i in (0, 2, 3)], [int(i != phase) for i in (0, 2, 3)])

    def test_stop_resume_and_reset(self):
        for stop_at, sw in product(range(4), range(2)):
            c = ClockCard()
            self.check(c.eval(reset=1, run_sw=1), 0, 0)
            self.check(c.eval(step=1, run_sw=1), 1, 0)
            for phase in range(4):
                request = int(phase < stop_at) or sw
                self.check(c.eval(step=0, run_sw=request), 1, phase)
                n = c.eval(step=1, run_sw=request)
                self.check(n, sw if phase == 3 else 1, (phase + 1) % 4)
                self.assertEqual(c.eval(step=1, run_sw=request), n)
            if not sw:
                c.eval(step=0)
                self.check(c.eval(step=1), 0, 0)
                c.eval(step=0, run_sw=1)
                self.check(c.eval(step=1, run_sw=1), 1, 0)
            for _ in range(stop_at):
                c.eval(step=0, run_sw=1)
                c.eval(step=1, run_sw=1)
            self.check(c.eval(step=1, reset=1, run_sw=1), 0, 0)
