"""B 入力の J1、黄 LED、RAM から演算までの接続を検査する。"""
import json
import unittest
from itertools import product
from pathlib import Path

from scripts.gen_card import check_card, load_card, net_purposes
from sim import isa
from sim.machine import Machine
from sim.netlist import Card
from sim.tests.test_cards import bits


def byte(nets, prefix):
    return sum(nets[f"{prefix}{i}"] << i for i in range(8))


class TestBsel(unittest.TestCase):
    def test_immediate_ram_and_lamps(self):
        card = Card("bsel")
        parts = {c["ref"]: c for c in load_card("bsel")["components"]}
        for ir, do, select in product(range(256), range(256), range(2)):
            nets = card.eval({**bits("IR", ir, 8), **bits("DO", do, 8), "IR12": select})
            expected = (ir, do)[select]
            self.assertEqual(byte(nets, "B"), expected, (ir, do, select))
            self.assertEqual(byte(nets, "BA"), expected, (ir, do, select))
        rn = parts["RN1"]["pins"]
        self.assertEqual(rn["1"], "GND")
        for i in range(8):
            lamp = parts[f"D{i + 1}"]
            self.assertEqual(lamp["kind"], "LED")
            self.assertEqual(lamp["pins"], {"1": f"BK{i}", "2": f"BA{i}"})
            self.assertEqual(rn[str(i + 2)], f"BK{i}")

    def test_j1_and_system(self):
        hw = Path(__file__).resolve().parents[2] / "hw"
        system = json.loads((hw / "system.json").read_text(encoding="utf-8"))
        card = load_card("bsel")
        _, nets, warnings = check_card(card)
        self.assertEqual(warnings, [])
        inputs, outputs = {}, {}
        for s in system["signals"]:
            for target in s["to"]:
                if target == "BSEL":
                    inputs[s["name"]] = s["from"]
                elif isinstance(target, dict) and target["block"] == "BSEL":
                    inputs[target["label"]] = s["from"]
            if "BSEL" in s["from"]:
                outputs[s["name"]] = s["to"]
        self.assertEqual(inputs, {"IR0..7": ["PMB"], "IR12": ["PMB"], "DO0..7": ["RAMB"]})
        self.assertEqual(outputs, {"B0..7": ["ALU", {"block": "MULH", "label": "B0..3"},
                                             {"block": "MULL", "label": "B0..3"}]})
        j1 = card["connector"]["signals"]
        signals = [s for s in j1 if s not in ("VCC", "GND")]
        self.assertCountEqual(signals, net_purposes({"nets": {**inputs, **outputs}}))
        self.assertEqual((j1.count("VCC"), j1.count("GND")), (2, 9))
        self.assertEqual((j1[0], j1[-1]), ("VCC", "VCC"))
        self.assertEqual(j1[11:14], ["GND", "IR12", "GND"])
        self.assertEqual(j1[22:26], ["DO7", "GND", "GND", "B0"])
        for i in range(8):
            self.assertEqual(len(nets[f"BA{i}"]), 2)
            self.assertEqual(len(nets[f"BK{i}"]), 2)

    def test_store_uses_immediate_even_while_ram_changes(self):
        ram, bsel = Card("ram"), Card("bsel")
        for fn in range(16):
            word = isa.encode(isa.ST, fn, 0x03)
            do = ram.eval({**bits("IR", word, 4), **bits("A", 0x59, 8), "WR_n": 0})
            nets = bsel.eval({**bits("IR", word, 8), "IR12": word >> 12 & 1, **bits("DO", byte(do, "DO"), 8)})
            self.assertEqual((byte(nets, "B"), byte(nets, "BA")), (3, 3))

    def test_ram_to_alu_and_multiply(self):
        ram, bsel, alu, mul = map(Card, ("ram", "bsel", "alu8", "mul"))
        # LOG の F=B と MUL で同じ命令語を命令モデルにも渡す。
        for addr, op in product(range(16), (isa.LOGI, isa.LOGM, isa.MULI, isa.MULM)):
            ir, data, a = 0xA0 + addr, 0x5F - addr, 13
            word = isa.encode(op, isa.F_B if op in (isa.LOGI, isa.LOGM) else 0, ir)
            m = Machine([word])
            m.a = a
            m.ram_write(addr, data)
            m.step()
            pins = {**bits("IR", addr, 4), **bits("A", data, 8)}
            ram.eval(dict(pins, WR_n=0))
            do = ram.eval(dict(pins, WR_n=1))
            b = bsel.eval({**bits("IR", word, 8), "IR12": word >> 12 & 1, **bits("DO", byte(do, "DO"), 8)})
            if op in (isa.LOGI, isa.LOGM):
                out = alu.eval({**bits("A", a, 8), **bits("B", byte(b, "B"), 8),
                                **bits("IR", isa.F_B, 4, 8), "M": 1, "CN_n": 1})
                result = byte(out, "F")
            else:
                out = mul.eval({**bits("A", a, 4), **bits("B", byte(b, "B"), 4)})
                result = byte(out, "P")
            self.assertEqual(result, m.a, (op, addr))
