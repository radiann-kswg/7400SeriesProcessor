"""pc の端子を駆動し、命令レベルの PC と突き合わせる。"""
import json
import unittest
from itertools import product
from pathlib import Path

from sim import isa
from sim.asm import assemble
from sim.machine import Machine
from sim.netlist import Card
from sim.structural import Structural
from scripts.gen_card import net_purposes


class TestPc(unittest.TestCase):
    def setUp(self):
        self.card = Card("pc")
        self.assertEqual(self.drive(1, rst=0), 0)

    def drive(self, clk, en=1, ld=1, ir=0, rst=1):
        pins = {f"IR{i}": (ir >> i) & 1 for i in range(8)}
        nets = self.card.eval(dict(pins, PCK=clk, PC_EN=en, PC_LD_n=ld, RST_n=rst))
        return sum(nets[f"PC{i}"] << i for i in range(8))

    def pulse(self, en=1, ld=1, ir=0):
        self.drive(0, en, ld, ir)
        return self.drive(1, en, ld, ir)

    def test_system_interface(self):
        hw = Path(__file__).resolve().parents[2] / "hw"
        card = json.loads((hw / "cards/pc/card.json").read_text(encoding="utf-8"))
        system = json.loads((hw / "system.json").read_text(encoding="utf-8"))
        inside = {b["id"] for b in system["blocks"] if b.get("card") == "pc"}
        inputs, outputs = {}, {}
        for s in system["signals"]:
            if s["scope"] == "カード内":
                continue
            receivers = {t if isinstance(t, str) else t["block"] for t in s["to"]}
            if receivers & inside:
                inputs[s["name"]] = s["from"]
            if inside.intersection(s["from"]):
                outputs[s["name"]] = s["to"]
        self.assertEqual(inputs, {"PCK": ["GLUE"], "PC_EN": ["GLUE"], "PC_LD_n": ["COND"],
                                  "RST_n": ["DEB"], "IR0..7": ["PMB"]})
        self.assertEqual(outputs, {"PC0..7": ["PMA"]})
        signals = [s for s in card["connector"]["signals"] if s not in ("VCC", "GND")]
        self.assertCountEqual(signals, net_purposes({"nets": {**inputs, **outputs}}).keys())

    def test_count_carry_hold_load(self):
        for i in range(256):
            self.assertEqual(self.pulse(0, 0, i), i)
            self.assertEqual(self.pulse(0), i)
            self.assertEqual(self.pulse(), (i + 1) % 256)

    def test_async_clear_and_edges(self):
        for clk in (0, 1):
            self.assertEqual(self.pulse(1, 0, 0xAF), 0xAF)
            self.assertEqual(self.drive(clk, ld=0, ir=0x53), 0xAF)
            self.assertEqual(self.drive(clk, rst=0), 0)
            self.assertEqual(self.drive(1, ld=0, ir=0xFF, rst=0), 0)
            self.assertEqual(self.drive(1), 0)
            self.assertEqual(self.pulse(), 1)

    def step(self, s, m):
        ir = s.rom[s.pc] & 255
        s.cycle()
        m.step()
        pc = self.pulse(s.pc_en, s.pc_ld_n, ir)
        self.assertEqual((pc, s.pc), (m.pc, m.pc))

    def test_control_matrix(self):
        for op, fn, c, z in product(range(16), range(16), range(2), range(2)):
            rom = [0] * 255 + [isa.encode(op, fn, 0x35)]
            s, m = Structural(rom), Machine(rom)
            s.pc = m.pc = self.pulse(1, 0, 255)
            m.c, m.z = c, z
            s.cq, s.zq = 1 - c, 1 - z
            for cpu in (m, s):
                cpu.ram_lo.eval(5, 10, me=0, we=0)
                cpu.ram_hi.eval(5, 5, me=0, we=0)
            with self.subTest(op=op, fn=fn, c=c, z=z):
                self.step(s, m)

    def test_mul_nixie(self):
        source = Path(__file__).resolve().parents[1] / "programs" / "mul_nixie.asm"
        rom = assemble(source.read_text(encoding="utf-8"))
        s, m = Structural(rom), Machine(rom)
        for _ in range(67):
            self.step(s, m)
        self.assertTrue(m.halted)
        self.assertEqual(m.nixie_text(), "00000143")
        self.assertEqual(self.pulse(s.pc_en, s.pc_ld_n), m.pc)
