"""16-A39/A53/A56. Use existing controls without changing the clock."""
import sys
from itertools import product
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "2026-12-24_ccp16_drive"))
import drive16 as drive
import ctl16 as ctl

isa = ctl.isa16


class Trace(ctl.Machine):
    def __init__(self, code):
        super().__init__(code)
        self.writes = []

    def phase(self):
        v = self.look(2)
        if not v["GW_n"]:
            assert v["RWR_n"] and not v["WE"] and v["own"] == ["rsel"]*2
            assert not (v["SMR"] or v["SML"] or v["SHM"])
            assert v["OVR"] and v["M"] == v["MH"]
            s = 8 + 2*v["U0_n"] + v["U0"]
            if self.cnt == 3:
                assert v["src"] == "299" and v["BLE"] and not v["SELX"]
                assert v["M"] and s == 10 and v["R"] == self.s == v["ea"]
                assert not (v["Z3_n"] or v["CEN"] or v["XEN"])
            elif self.cnt == 128:
                assert v["src"] == "299" and v["BLE"] and v["SELX"] and v["WA0"]
                assert not v["M"] and s == 9 and v["XEN"] and v["ea"] == self.x
                assert v["R"] == (self.a + self.x) & 65535
            else:
                assert self.cnt == 129 and v["M"] and s == 10
                assert not (v["BLE"] or v["SELX"] or v["WA0"])
                assert v["src"] == "670-0" and v["R"] == self.b == self.s
            self.writes.append((self.cnt, v["R"]))
        return super().phase()


def run(word, regs, carry, phases):
    code = {0: word, 1: 0x9F00}
    a, b = isa.CPU(code), Trace(code)
    for machine in (a, b):
        machine.r[:] = regs
        machine.c = carry
        machine.run(80)
    ctl.same(a, b, hex(word))
    assert [p for p, _ in b.writes] == phases


for a, b, cn in product(range(16), range(16), range(2)):
    assert isa.ic74181(a, b, 10, 1, cn).f == b

regs = [0, 1, 0x8000, 0x7fff, 0xaaaa, 0x5555, 0xffff, 0x8001]
shifts = [fn for g, fn, n in isa.OPS.values() if g == "SHF"]
assert len(shifts) == 7
for fn, d, src, carry in product(shifts, range(8), range(8), range(2)):
    run(isa.enc(4, fn, 0, d, 0, src), regs, carry, [3])
for x, y in product(regs, repeat=2):
    run(0xE302, [x, 0, y]+regs[3:], 0, [128, 129])
print("181: 512, SHF: 896, MUL: 64")

# Inspect R on opposite sides of CAP with the phase counter held fixed.
m = ctl.Machine({0: 0xE302, 1: 0x9F00})
m.r[0] = m.r[2] = 65535
for _ in range(67):
    assert m.phase()
assert m.cnt == 128
v = m.look(2)
assert v["XEN"] and v["R"] == 0xfffe
m.x = v["R"]
assert m.look(3)["R"] == 0xe1df
print("MUL before/after X capture: FFFE / E1DF")

rows, inputs = drive.table(show=False)
for n in "GW_n WG0_n WG1_n WA0 SB_n BLE SHCK XCK SELX SL0 SH0".split():
    _, limit, local, remote, _ = rows[n]
    print(n, [round(x-y-z, 3) for x,y,z in zip(limit, local, remote)])
drive.spread(inputs)

ck, _, reg, sel, _, alu, out, z = [row[3] for row in ctl.req16.s8.DELAY]
frame = 5000*(1-ctl.req16.WIRE)
full = ck + reg + 2*sel + 2*alu + out
parallel = full - alu
held = ck + sel + out
assert [frame-v for v in (full, parallel, held+2*alu, held+alu)] == [0, 1000, 1200, 2200]
print("SHF Z reserve at CAP, conservative / parallel:", 1.25*frame-full-z, 1.25*frame-parallel-z)
