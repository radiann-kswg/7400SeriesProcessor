"""16-D18 boundary test. No edits to the two original models."""
import sys
from itertools import product
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "2026-12-23_ccp16_requirements"))
import isa16
import ctl16


class Guarded(ctl16.Machine):
    def look(self, q):
        v = super().look(q)
        if not v["T1_n"] and v["x"] and v["NOPROG"]:
            v.update(STOP=1, AE0_n=0)
        return v


def program(last):
    code = isa16.asm("JMP 0x3FFF; OUT R0,0; HLT")[0]
    code[0x3FFF] = last
    return code


if __name__ == "__main__":
    misses = []
    for phase, x, region in product(("T0", "T1", "data"), range(2), range(4)):
        addr = region << 14
        limit = 0x4000 if phase == "T0" or (phase == "T1" and x) else 0x8000
        old = (phase == "T0" and region != 0) or bool(region & 2)
        if old != (addr >= limit):
            misses.append((phase, x, region))
        assert (old or bool(phase == "T1" and x and region)) == (addr >= limit)
    assert misses == [("T1", 1, 1)]
    print("24 read cases, original misses:", misses)
    jump = isa16.asm("JMP 2")[0][0]
    assert jump == 0x9080
    for data in (2, 3, 0x4000):
        code = program(jump)
        a, b = ctl16.pair(code, {0x4000: data})
        ctl16.same(a, b, data)
        assert (a.why, a.where) == (("番地", 0x4000) if data == 0x4000 else ("HLT", 3))
        assert a.ports == ({0: 0x55} if data == 2 else {})
        c = Guarded(code, {0x4000: data}).run(100)
        assert (c.why, c.where, c.ports) == ("番地", 0x3FFF, {})
        print(hex(data), a.why, a.ports, "guard", c.why, hex(c.where))
    # A spare T1 is not an extension fetch. A legal second word can be at 3FFF.
    for code in (program(0x9F00),
                 {0: jump, 1: 0x1FFF, 2: 0x9F00, 0x1FFF: jump, 0x2000: 2},
                 {0: jump, 1: 0x3FFE, 2: 0x9F00, 0x3FFE: jump, 0x3FFF: 2},
                 isa16.asm("LD R0,[0x4000]; HLT")[0],
                 isa16.asm("JMP 0x4000")[0]):
        a, b = ctl16.pair(code, {0x4000: 0x1234})
        c = Guarded(code, {0x4000: 0x1234}).run(100)
        ctl16.same(a, c, code)
        assert a.why == ("番地" if code[1] == 0x4000 and code[0] == jump else "HLT")
    print("five controls OK")
