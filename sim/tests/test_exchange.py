"""交換案の入出力と、8 の部品を使う 16 の部分積経路を検査する。"""
import unittest
from itertools import product

from sim.asm import assemble
from sim.exchange import compare8, shift16, mul16
from sim.machine import Machine
from sim.structural import Structural


class TestExchange(unittest.TestCase):
    def test_compare(self):
        for x, y in product(range(256), repeat=2):
            self.assertEqual(compare8(x, y), 1 if x < y else 2 if x == y else 4)

    def test_compare_program(self):
        # 8番と表示を壊さず、比較結果だけを8番へ転送できること。
        source = "LDI {}\nOUT 9\nLDI {}\nOUT 10\nIN 9\nOUT 8\nHLT"
        for x, y, code in [(0, 1, 1), (15, 15, 2), (15, 14, 4), (255, 0, 4)]:
            rom = assemble(source.format(x, y))
            m, s = Machine(rom), Structural(rom)
            for _ in rom:
                for cpu in (m, s):
                    cpu.in_ports[9] = compare8(cpu.out[9], cpu.out[10])
                m.step()
                s.cycle()
                self.assertEqual(m.out, s.out)
            self.assertTrue(m.halted)
            self.assertEqual(m.out, [0]*8 + [code, x, y] + [0]*5)

    def test_shift(self):
        for value, c in product(range(65536), (0, 1)):
            left, high = shift16(value, c, False)
            right, low = shift16(value, c, True)
            self.assertEqual((high, left), divmod(2*value+c, 65536))
            self.assertEqual((right, low), divmod(c*65536+value, 2))

    def test_partial_products(self):
        samples = (0, 1, 0x80, 0xff, 0x100, 0x1234, 0x5678, 0x8000, 0xffff)
        for x, y in product(samples, repeat=2):
            mem = Machine([])
            self.assertEqual(mul16(x, y, mem), x*y)
            for addr in range(16):
                i, j = divmod(addr, 4)
                self.assertEqual(mem.ram_read(addr), ((x >> (4*i)) & 15) * ((y >> (4*j)) & 15))

    def test_broken_readback(self):
        # 00 番地の読出しを壊すと結果も変わる（退避を迂回しない）。
        class Broken(Machine):
            def ram_read(self, addr):
                return super().ram_read(addr) ^ int(addr == 0)

        self.assertEqual(mul16(0x1234, 0x5678, Broken([])), 0x06260061)
