"""演算結果・積・外部入力の受け渡し。R と ZERO_n は整定後に観測する。"""
import unittest
from itertools import product

from scripts.gen_card import load_card, net_purposes
from sim import isa
from sim.clock import ClockCard
from sim.machine import Machine
from sim.netlist import Card
from sim.tests.test_cards import bits, byte, system_signals


def drive(f, p, mul, read):
    return {**bits("F", f, 8), **bits("P", p, 8), "SEL_MUL": mul, "IN": read}


class TestRsel(unittest.TestCase):
    def test_connector_and_lamps(self):
        nets = system_signals()
        card = load_card("rsel")
        connector = card["connector"]["signals"]
        expected = {"F0..7": (["ALU"], ["RSEL"]), "P0..7": (["MULH", "MULL"], ["RSEL"]),
                    "R0..7": (["RSEL", "INPORT"], ["ACC", "ZDET"]), "ZERO_n": (["ZDET"], ["FLAGS"]),
                    "IN": (["GLUE"], ["RSEL"]), "SEL_MUL": (["GLUE"], ["RSEL"])}
        for key, ends in expected.items():
            self.assertEqual((nets[key]["from"], nets[key]["to"]), ends)
        self.assertCountEqual(connector, list(net_purposes({"nets": expected})) + ["VCC"] * 2 + ["GND"] * 11)
        pins = {p["ref"]: p["pins"] for p in card["components"]}
        for i in range(8):
            self.assertEqual(pins[f"D{i+1}"], {"1": f"RK{i}", "2": f"RA{i}"})
            for name, prefix in (("RN1", "R"), ("RN2", "RA"), ("RN3", "RK")):
                self.assertEqual(pins[name]["1"], "VCC")
                self.assertEqual(pins[name][str(i + 2)], prefix + str(i))

    def test_result_at_t3(self):
        # CTRL は仕様式。演算・バス・位相・ACC はカードから評価する。
        bsel, alu, mul, rsel, acc = map(Card, ("bsel", "alu8", "mul", "rsel", "acc"))
        clk = ClockCard()
        for op, fn, c, z in product(range(16), range(16), range(2), range(2)):
            a, imm, data = 0x9D, 0x0B, 0x23
            word = isa.encode(op, fn, imm)
            m = Machine([word], [17 * i for i in range(16)])
            m.a, m.c, m.z = a, c, z
            m.ram_write(imm, data)
            m.step()
            b = byte(bsel.eval({**bits("IR", imm, 8), **bits("DO", data, 8),
                                "IR12": word >> 12 & 1}), "B")
            cn = (1, 1, 0, 1 - c, 0, 1, 1, 1)[op >> 1]
            f = alu.eval({**bits("A", a, 8), **bits("B", b, 8), **bits("IR", fn, 4, 8),
                          "M": int(op < 2), "CN_n": cn})
            p = mul.eval({**bits("A", a, 4), **bits("B", b, 4)})
            inputs = drive(byte(f, "F"), byte(p, "P"), int(op in (isa.MULI, isa.MULM)), int(op == isa.IN))
            acc.eval(dict(bits("R", a, 8), ACK=0))
            acc.eval(dict(bits("R", a, 8), ACK=1))
            clk.eval(reset=1)
            clk.eval(run_sw=1, step=1)
            a_ld = op not in (isa.TSTI, isa.TSTM, isa.ST, isa.OUT, isa.JP)
            z_ld = op not in (isa.ST, isa.OUT, isa.JP)
            for phase in range(4):
                n = clk.eval(run_sw=1)
                ext = bits("R", 17 * fn, 8) if op == isa.IN and n["T0_n"] else {}
                bus = rsel.eval({**inputs, **ext})
                pins = bits("R", byte(bus, "R"), 8)
                # ACK = NAND(T3, A_LD)。立上りでは切替直前のバスを取り込む。
                before = acc.eval(dict(pins, ACK=int(n["T3_n"] or not a_ld)))
                self.assertEqual(byte(before, "A"), a)
                after = clk.eval(run_sw=1, step=1)
                result = acc.eval(dict(pins, ACK=int(after["T3_n"] or not a_ld)))
                if z_ld and not n["T3_n"] and after["T3_n"]:
                    z = 1 - bus["ZERO_n"]
                self.assertEqual(byte(result, "A"), a if phase < 3 else m.a, (op, fn, c, phase))
            self.assertEqual(z, m.z, (op, fn, c))

    def test_two_sources_and_zero(self):
        rsel = Card("rsel")
        for f, p, select in product(range(256), range(256), range(2)):
            nets = rsel.eval(drive(f, p, select, 0))
            expected = p if select else f
            self.assertEqual(byte(nets, "R"), expected)
            self.assertEqual(nets["ZERO_n"], int(expected != 0))
            self.assertEqual(byte(nets, "RK"), expected)

    def test_input_port_and_turnaround(self):
        rsel, acc = Card("rsel"), Card("acc")
        for value in [None, *range(256)]:
            cpu = Machine([isa.encode(isa.IN, 0, 0)], [value] if value is not None else None)
            cpu.step()
            free = drive(0x00, 0x55, 0, 1)
            for i, phase in enumerate((0, 1, 2, 3, 0)):
                external = bits("R", value, 8) if phase and value is not None else {}
                nets = rsel.eval({**free, **external})
                expected = cpu.a if phase else 255
                self.assertEqual([nets[f"R{i}"] for i in range(8)], list(bits("R", expected, 8).values()))
                self.assertEqual(nets["ZERO_n"], 1 - cpu.z if phase else 1)
                pins = bits("R", byte(nets, "R"), 8)
                a = acc.eval(dict(pins, ACK=int(phase != 3)))
                if phase == 3:
                    self.assertEqual(byte(acc.eval(dict(pins, ACK=1)), "A"), cpu.a)
                if i == 4:
                    self.assertEqual(byte(a, "A"), cpu.a)
        with self.assertRaisesRegex(ValueError, "競合"):
            rsel.eval({**drive(0, 0, 0, 0), "R0": 0})
