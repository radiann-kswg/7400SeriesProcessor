"""信号レベルのモデル（sim.structural）と命令レベルのエミュレータ（sim.machine）の突き合わせ。"""
from itertools import product
import random
import unittest

from sim import isa
from sim.machine import Machine
from sim.structural import Structural


def random_program(rng: random.Random) -> list[int]:
    rom = []
    for k in range(16):                                   # RAM を全番地初期化してから始める
        rom += [isa.encode(isa.LOGI, isa.F_B, rng.randrange(256)), isa.encode(isa.ST, 0, k)]
    while len(rom) < 256:
        op = rng.randrange(16)
        if op == isa.JP:
            fn = rng.randrange(16) if rng.random() < 0.05 else rng.randrange(8)
        else:
            fn = rng.randrange(16)
        rom.append(isa.encode(op, fn, rng.randrange(256)))
    return rom


class TestStructuralMatchesMachine(unittest.TestCase):
    def test_control_matrix(self):
        """verify_control.wl と同じ OP・FN・C・Z。FF からの折返し、分岐、停止を区別する。"""
        for op, fn, c, z in product(range(16), range(16), range(2), range(2)):
            rom = [0] * 255 + [isa.encode(op, fn, 0x35)]
            inputs = list(range(16))
            m, s = Machine(rom, inputs), Structural(rom, inputs)
            m.pc = s.pc = 0xFF
            m.a = s.a = 0xA6
            m.c, m.z = c, z
            s.cq, s.zq = 1 - c, 1 - z
            for cpu in (m, s):
                cpu.ram_lo.eval(5, 0xA, me=0, we=0)
                cpu.ram_hi.eval(5, 0x5, me=0, we=0)
            m.step()
            s.cycle()
            case = (op, fn, c, z)
            self.assertEqual((m.pc, m.a, m.c, m.z, m.out, m.ram_lo.mem, m.ram_hi.mem),
                             (s.pc, s.a, s.c, s.z, s.out, s.ram_lo.mem, s.ram_hi.mem), case)
            self.assertEqual(m.halted, op == 15 and fn >= 8, case)
            if m.halted:
                s.cycle()  # 実機はクロックを止めず同じ HLT を繰り返す。
                self.assertEqual((s.pc, s.a, s.c, s.z, s.a_ld), (255, 0xA6, c, z, 0), case)

    def test_random_programs(self):
        rng = random.Random(7400)
        ops = set()
        for trial in range(150):
            rom = random_program(rng)
            inp = [rng.randrange(256) for _ in range(16)]
            m, s = Machine(rom, inp), Structural(rom, inp)
            for _ in range(500):
                if m.halted:
                    break
                ops.add(isa.decode(rom[m.pc])[0])
                m.step()
                s.cycle()
                ram_s = (s.ram_lo.mem, s.ram_hi.mem)       # 未書き込みの番地は None のまま比べる
                ram_m = (m.ram_lo.mem, m.ram_hi.mem)
                self.assertEqual((m.pc, m.a, m.c, m.z, m.out, ram_m),
                                 (s.pc, s.a, s.c, s.z, s.out, ram_s), f"試行 {trial} / {m.cycles} 命令目")
        self.assertEqual(ops, set(range(16)), "全 OP を実行していない")


class TestJpCondition(unittest.TestCase):
    """JP の FN（D32）: 8〜F は停止、5〜7 は予約で分岐しない。"""

    def test_jp_reserved_and_halt(self):
        for fn in range(16):
            rom = [isa.encode(isa.JP, fn, 0x10)]
            m = Machine(rom)
            m.step()
            if fn & isa.HALT_BIT:
                self.assertTrue(m.halted, fn)
            elif fn in isa.COND_RESERVED:
                self.assertEqual((m.halted, m.pc), (False, 1), fn)


if __name__ == "__main__":
    unittest.main()
