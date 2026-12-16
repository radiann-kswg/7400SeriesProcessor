"""pc の端子を駆動し、命令レベルの PC と突き合わせる。"""
import json
import unittest
from itertools import product
from pathlib import Path

from sim import isa
from sim.asm import assemble
from sim.explore16 import Machine16
from sim.machine import Machine
from sim.netlist import Card
from sim.pmem import ProgramMemory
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

    def test_branch_then_stop_and_resume(self):
        for run, write, wi in product(range(2), repeat=3):
            probe = ProgramMemory([0xFF00, 0xAAAA])
            state = probe.bus(0, 1, run=run, write=write, wi=wi, data=0x5555)
            driving = not run and write
            self.assertEqual(state, (1 - run, 0xFF00 if run else 0x5555 if write else 0xAAAA,
                                     int(not driving), int(not (driving and wi))))
            self.assertEqual(probe.words[:2], [0xFF00, 0x5555 if driving and wi else 0xAAAA])

        # T3 の直前まで RUN=1。停止中のローダには飛び先とは異なる命令を置く。
        rom = [isa.encode(isa.JP, 0, 0xA5)] + [0] * 255
        rom[0xA5] = isa.encode(isa.JP, 15, 0)
        pm = ProgramMemory(rom)
        s = Structural(rom)
        pa, ir, loe, pwe = pm.bus(0, 7, run=1, write=1, wi=1, data=0xFFFF)
        self.assertEqual((pa, ir, loe, pwe), (0, 0xF0A5, 1, 1))
        self.assertEqual(pm.bus(0, 7, run=1).ir, 0xF0A5)
        s.cycle()
        pc = self.pulse(s.pc_en, s.pc_ld_n, ir & 255)
        self.assertEqual(pc, 0xA5)
        for write, wi, value, expected in [(1, 0, 0x1111, 0x1111), (0, 0, 0, 0),
                                           (1, 1, 0xF03C, 0xF03C), (0, 0, 0, 0xF03C)]:
            pa, ir, loe, pwe = pm.bus(pc, 7, run=0, write=write, wi=wi, data=value)
            self.assertEqual((pa, ir, loe, pwe), (7, expected, 1 - write, 1 - write * wi))
            self.assertEqual(self.drive(1, ld=0, ir=ir & 255), pc)
        self.assertEqual(pm.bus(pc, 7, run=1), (0xA5, 0xFF00, 1, 1))
        s.cycle()
        self.assertEqual(self.pulse(s.pc_en, s.pc_ld_n), pc)

    def test_program_bus_both_widths(self):
        for model, name, steps, text in [
            (Machine, "mul_nixie", 67, "00000143"),
            (Machine16, "mul_nixie", 67, "00000143"),
            (Machine16, "ccp16_mul", 204, "00065025"),
        ]:
            source = Path(__file__).resolve().parents[1] / "programs" / (name + ".asm")
            rom = assemble(source.read_text(encoding="utf-8"))
            cpu, s, pm = model(rom), Structural(rom), ProgramMemory([])
            for addr, word in enumerate(rom):
                pm.bus(0, addr, run=0, write=1, wi=1, data=word)
            pc = self.drive(1, rst=0)
            for i in range(steps):
                bus = pm.bus(pc, 255, run=1)
                self.assertEqual((bus.pa, bus.ir), (cpu.pc, rom[cpu.pc]), i)
                # 8 bit 版の制御回路だけを借り、演算結果の C・Z は各機の命令モデルから与える。
                s.cq, s.zq = 1 - cpu.c, 1 - cpu.z
                s.cycle()
                cpu.step()
                pc = self.pulse(s.pc_en, s.pc_ld_n, bus.ir & 255)
                self.assertEqual((pc, s.pc), (cpu.pc, cpu.pc), i)
            self.assertEqual((cpu.halted, cpu.cycles, cpu.nixie_text()), (True, steps, text))
