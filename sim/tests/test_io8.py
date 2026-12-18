"""io 基板の 8 番ポート案。コネクタと整定後の動作を検査する。"""
import unittest

from scripts.gen_card import load_card
from sim.ctrl import CtrlCard
from sim.io8 import Io8
from sim.machine import Machine
from sim.netlist import Card
from sim.tests.test_cards import bits, byte
from sim.tests.test_ctrl import drive
from sim.tests.test_rsel import drive as drive_rsel


class TestIo8(unittest.TestCase):
    def test_reg8_connector(self):
        card = load_card("reg8_574")
        names = [f"{prefix}{i}" for prefix in "DQ" for i in range(8)]
        self.assertEqual(card["connector"]["signals"], ["VCC", "GND", "CLK", "OE_n"] + names)
        # TI SCBS191F p.1、N パッケージ。コネクタと Q の並びは逆。
        u1 = next(c for c in card["components"] if c["ref"] == "U1")
        self.assertEqual(u1["part"], "74x574")
        expected = ["OE_n", *names[:8], "GND", "CLK", *reversed(names[8:]), "VCC"]
        self.assertEqual([u1["pins"][str(i)] for i in range(1, 21)], expected)

    def test_select_and_edge(self):
        ctrl = CtrlCard()
        for op in range(16):
            for fn in range(16):
                io = Io8()
                for i, phase in enumerate((0, 1, 2, 3, 0)):
                    pins = drive(ctrl, op, phase, fn=fn)
                    r = io.eval(fn, pins["INRD_n"], pins["OSTB_n"], 0x35, 0xA6)
                    read = (op, fn) == (0xE, 8) and phase != 0
                    written = (op, fn) == (0xD, 8) and i >= 3
                    self.assertEqual(r, 0xA6 if read else None, (op, fn, i))
                    self.assertFalse(r is not None and not pins["IN"])
                    self.assertEqual(io.q, 0x35 if written else None, (op, fn, i))

    def test_input_then_output(self):
        ctrl, rsel, acc = CtrlCard(), Card("rsel"), Card("acc")
        for value in range(256):
            io = Io8()
            # IN 8 → OUT 8 → IN 9 → OUT 0。ほかの入力装置は取り外した構成。
            cpu = Machine([0xE800, 0xD800, 0xE900, 0xD000])
            cpu.in_ports[8] = value
            a = cpu.a = value ^ 255
            acc.eval(dict(bits("R", a, 8), ACK=0))
            acc.eval(dict(bits("R", a, 8), ACK=1))
            for step, word in enumerate(cpu.rom):
                op, fn = word >> 12, word >> 8 & 15
                cpu.step()
                for phase in (0, 1, 2, 3):
                    pins = drive(ctrl, op, phase, fn=fn)
                    r = io.eval(fn, pins["INRD_n"], pins["OSTB_n"], a, value)
                    external = {} if r is None else bits("R", r, 8)
                    bus = rsel.eval({**drive_rsel(0, 0, 0, pins["IN"]), **external})
                    data = bits("R", byte(bus, "R"), 8)
                    acc.eval(dict(data, ACK=pins["ACK"]))
                # T3 終端。ACK↑ と ZCK↑ まで R と ZERO_n が持続する場合を試す。
                pins = drive(ctrl, op, 0, fn=fn, zero_n=bus["ZERO_n"])
                a = byte(acc.eval(dict(data, ACK=pins["ACK"])), "A")
                self.assertEqual((a, pins["Z"]), (cpu.a, cpu.z), (value, step))
                self.assertEqual(io.q, cpu.out[8] if step else None)
            # STOP の T0 でアドレスが変わっても前回の出力を保つ。
            for fn in range(16):
                pins = drive(ctrl, 0xD, 0, fn=fn, run=0)
                self.assertIsNone(io.eval(fn, pins["INRD_n"], pins["OSTB_n"], value ^ 255, 0))
                self.assertEqual(io.q, value)
