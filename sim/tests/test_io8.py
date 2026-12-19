"""io 基板の 8 番ポート。コネクタと整定後の動作を検査する。"""
import json
import unittest

from scripts.gen_card import ROOT, CardError, check_card, load_card
from sim.ctrl import CtrlCard
from sim.io8 import Io8
from sim.machine import Machine
from sim.netlist import Card
from sim.tests.test_cards import bits, byte
from sim.tests.test_ctrl import drive
from sim.tests.test_rsel import drive as drive_rsel


def hw_json(name):
    return json.loads((ROOT / "hw" / name).read_text(encoding="utf-8"))


class TestIo8(unittest.TestCase):
    def test_slot_counts_and_default_parts(self):
        slots = {s["id"]: s for s in hw_json("slots.json")["slots"]}
        build = {a["slot"]: a for a in hw_json("builds/default.json")["assignments"]}
        parts = {p["ref"]: p for p in load_card("io")["components"]}
        for role, refs in (("IOSEL", ("U2", "U1")), ("INPORT", ("U3",))):
            self.assertEqual(slots[role]["count"], len(refs))
            self.assertEqual(build[role]["card"], "io")
            self.assertEqual(build[role]["parts"], [parts[r]["part"] for r in refs])
            self.assertEqual(build[role]["device"].split(" / "), [parts[r]["device"] for r in refs])

    def test_pass_through_requires_two_distinct_jacks(self):
        for net in ("EXTC5", "IR11"):
            board = load_card("io")
            if net == "EXTC5":
                board["extra_connectors"][0]["signals"].remove(net)
            else:
                board["pass_through"].append(net)
            with self.assertRaises(CardError):
                check_card(board)

    def test_output_enable_pullup(self):
        parts = {c["ref"]: c for c in load_card("io")["components"]}
        r = parts["R9"]
        self.assertEqual(r["pins"], {"1": "VCC", "2": "OE_n"})
        # 20 pF の試験目標、2 V での傾きと閉時のスイッチ電流。
        ohms = float(r["value"].replace("k", "e3"))
        self.assertLessEqual(ohms * 1.05 * 0.020 / (4.75 - 2), 5)
        self.assertLess(5.25 / (ohms * 0.95) + 1e-6, 0.012)

    def test_ribbon_and_sockets(self):
        board = load_card("io")
        self.assertEqual(check_card(board)[2], [])
        j1 = board["connector"]["signals"]
        j2, j3, j4 = [c["signals"] for c in board["extra_connectors"]]
        self.assertEqual(j1, j2)
        self.assertEqual(j1[1::2], ["GND"] * 30)
        fn = [f"IR{i}" for i in range(8, 12)]
        a, r, q = [[f"{b}{i}" for i in range(8)] for b in ("A", "R", "OUT")]
        self.assertEqual(j1[::2], ["VCC"] * 2 + fn + ["INRD_n", "OSTB_n"] + a + r +
                         ["EXTC5", "EXTC6", "EXTC7"] + ["VCC"] * 3)
        plug = load_card("reg8_574")["connector"]["signals"]
        mapping = {"CLK": "OSTB8_n", **{f"D{i}": a[i] for i in range(8)},
                   **{f"Q{i}": q[i] for i in range(8)}}
        self.assertEqual(j3, [mapping.get(s, s) for s in plug])
        self.assertEqual(j4[::2], q)
        self.assertEqual(j4[1::2], ["GND"] * 8)
        pins = {c["ref"]: c["pins"] for c in board["components"]}
        for ref, strobe, enable in (("U1", "INRD_n", "IEN8_n"), ("U2", "OSTB_n", "OSTB8_n")):
            self.assertEqual([pins[ref][str(i)] for i in (1,2,3,6,4,5,15)], fn + [strobe, "GND", enable])
        self.assertEqual([pins["U3"][i] for i in ("1","19")], ["IEN8_n"] * 2)
        names = {v["name"]: k for k, v in hw_json("pinspec/74x244.json")["pins"].items()}
        for i in range(8):
            group, index = i // 4 + 1, i % 4 + 1
            self.assertEqual(pins["U3"][names[f"{group}A{index}"]], f"INSW{i}")
            self.assertEqual(pins["U3"][names[f"{group}Y{index}"]], r[i])

    def test_reg8_connector(self):
        card = load_card("reg8_574")
        names = [f"{prefix}{i}" for prefix in "DQ" for i in range(8)]
        self.assertEqual(card["connector"]["signals"], ["VCC", "GND", "CLK", "OE_n"] + names)
        # TI SCBS191F p.1、N パッケージ。コネクタと Q の並びは逆。
        u1 = next(c for c in card["components"] if c["ref"] == "U1")
        self.assertEqual(u1["part"], "74x574")
        expected = ["OE_n", *names[:8], "GND", "CLK", *reversed(names[8:]), "VCC"]
        self.assertEqual([u1["pins"][str(i)] for i in range(1, 21)], expected)

    def test_j4_release_does_not_clear_latch(self):
        io = Io8()
        io.eval(8, 1, 0, 0x35, 0)
        io.eval(8, 1, 1, 0x35, 0)
        self.assertIsNone(io.output)
        io.eval(0, 1, 1, 0, 0, enable=True)
        self.assertEqual(io.output, 0x35)
        io.eval(0, 1, 1, 0, 0)
        self.assertIsNone(io.output)
        self.assertEqual(io.q, 0x35)

    def test_j4_samples_on_rising_edge(self):
        io = Io8()
        for data in range(256):
            previous = io.q
            io.eval(8, 1, 0, data ^ 255, 0, enable=True)
            self.assertEqual(io.output, previous)
            io.eval(8, 1, 1, data, 0, enable=True)
            self.assertEqual(io.output, data)
            io.eval(9, 1, 1, data ^ 255, 0, enable=True)
            self.assertEqual(io.output, data)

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
