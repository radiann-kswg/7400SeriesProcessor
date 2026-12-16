"""7400sCCP16 案の命令シミュレーション。python -m sim.explore16 <source.asm>"""
from __future__ import annotations

import argparse
from pathlib import Path

from . import isa
from .asm import assemble
from .ic74 import Ic7489, Ic74189, ic74181, ic74182
from .machine import Machine


class Machine16(Machine):
    """命令語・PC・I/O・乗算器を維持し、演算とデータ RAM を 16 bit にした比較用モデル。"""

    def __init__(self, rom: list[int], in_ports: list[int] | None = None) -> None:
        super().__init__(rom, in_ports)
        self.slices = (self.ram_lo, self.ram_hi, Ic7489(), Ic74189())

    @staticmethod
    def alu(a: int, b: int, s: int, m: int, carry_in: int) -> tuple[int, int]:
        cn = 1 - carry_in  # 181 と 182 は桁上げが L 有効
        # X と Y は桁上げ入力と独立。先に下位 3 段から 182 の入力を得る。
        groups = [ic74181(a >> k, b >> k, s, m, cn) for k in (0, 4, 8)]
        cla = ic74182(cn, [v.p for v in groups] + [1], [v.g for v in groups] + [1])
        result = 0
        for k, pin in enumerate((cn, cla.cnx, cla.cny, cla.cnz)):
            offset = 4 * k
            part = ic74181(a >> offset, b >> offset, s, m, pin)
            result |= part.f << offset
        return result, 1 - part.cn4

    def ram_read(self, addr: int) -> int:
        return sum((~chip.eval(addr, 0, me=0, we=1) & 15) << (4 * i)
                   for i, chip in enumerate(self.slices))

    def ram_write(self, addr: int, value: int) -> None:
        for i, chip in enumerate(self.slices):
            chip.eval(addr, (value >> (4 * i)) & 15, me=0, we=0)

    def step(self) -> None:
        if self.halted:
            return
        pc = self.pc
        super().step()
        op, port, _ = isa.decode(self.rom[pc])
        if op == isa.OUT:
            self.out[port] &= 0xFF


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--trace", action="store_true")
    args = parser.parse_args()
    rom = assemble(args.source.read_text(encoding="utf-8"))
    cpu = Machine16(rom)
    if args.trace:
        while not cpu.halted and cpu.cycles < 100_000:
            pc = cpu.pc
            cpu.step()
            print(f"{cpu.cycles:5} pc={pc:02X} ir={rom[pc]:04X} A={cpu.a:04X} C={cpu.c} Z={cpu.z}")
    cpu.run()
    print(f"7400sCCP16 draft  words={len(rom)} cycles={cpu.cycles} A={cpu.a:04X} C={cpu.c} Z={cpu.z}")
    print("OUT:", " ".join(f"{value:02X}" for value in cpu.out[:4]))
    print("NIXIE:", cpu.nixie_text())


if __name__ == "__main__":
    main()
