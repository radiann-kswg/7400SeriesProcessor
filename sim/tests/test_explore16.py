"""16 bit の評価案。共通命令の違いと、8 bit ずつ演算したときとの一致を調べる。"""
from itertools import product
from pathlib import Path
import unittest

from sim.asm import assemble
from sim.explore16 import Machine16
from sim.machine import Machine


class TestExplore16(unittest.TestCase):
    def test_carry_across_slices(self):
        edges = (0, 1, 15, 16, 255, 256, 4095, 4096, 32767, 32768, 65535)
        for a, b, fn, mode, carry in product(edges, edges, range(16), range(2), range(2)):
            lo, mid = Machine.alu(a & 255, b & 255, fn, mode, carry)
            hi, out = Machine.alu(a >> 8, b >> 8, fn, mode, mid)
            self.assertEqual(Machine16.alu(a, b, fn, mode, carry),
                             (hi << 8 | lo, out), (a, b, fn, mode, carry))

    def test_width(self):
        rom = assemble("LDI 255\nINC\nST 15\nCLR\nLD 15\nOUT 3\nHLT")
        for model, result in [(Machine, (0, 1, 1)), (Machine16, (256, 0, 0))]:
            cpu = model(rom)
            cpu.run()
            self.assertEqual((cpu.a, cpu.c, cpu.z), result)
            self.assertEqual((cpu.ram_read(15), cpu.out[3]), (result[0], 0))

    def test_wrap_input_and_multiply(self):
        cpu = Machine16(assemble("CLR\nNOT\nINC\nST 0\nIN 15\nST 1\nNOT\nORI 15\nMULI 15\nHLT"))
        cpu.run()
        self.assertEqual((cpu.ram_read(0), cpu.ram_read(1)), (0, 255))
        self.assertEqual((cpu.a, cpu.c, cpu.z), (225, 1, 0))

    def test_asymmetric_product(self):
        source = Path(__file__).resolve().parents[1] / "programs/ccp16_mul.asm"
        code = source.read_text(encoding="utf-8")
        for name, value in zip(("XH", "XL", "YH", "YL"), (7, 11, 14, 10)):
            code = code.replace(f".equ {name} 15", f".equ {name} {value}")
        cpu = Machine16(assemble(code))
        cpu.run()
        self.assertEqual((cpu.ram_read(2), cpu.nixie_text()), (123 * 234, "00028782"))
