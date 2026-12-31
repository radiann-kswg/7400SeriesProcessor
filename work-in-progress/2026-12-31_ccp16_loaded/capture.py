"""16-A39. Old data vs early replacement, without changing the machine."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"2026-12-23_ccp16_requirements"))
import ctl16 as ctl


def program(op):
    return ctl.isa16.asm(op+" ; HLT")[0]


for op, word, fill in (("RCL", 0x8000, 1), ("RCR", 1, 0x8000)):
    a, b = ctl.pair(program(op+" R0,R0"), r=[word]+[0]*7, c=0)
    ctl.same(a, b, op)
    assert (b.r[0], b.c) == (0, 1)
    # Two races: new carry sampled as fill, or shifted-out bit sampled too late.
    for first in ("C", "299"):
        m = ctl.Machine(program(op+" R0,R0"), None)
        m.r[0], m.c = word, 0
        assert m.phase() and m.phase() and m.cnt == 2 and m.s == word
        if first == "C":
            m.c = (m.s >> 15 if op == "RCL" else m.s & 1)
        assert m.phase()
        if first == "299":
            m.c = (m.s >> 15 if op == "RCL" else m.s & 1)
        assert m.phase()
        print(op, first, m.r[0], m.c)
        assert (m.r[0], m.c) == ((fill, 1) if first == "C" else (0, 0))

for x, y in ((65535,65535), (256,256), (3,7), (32769,2)):
    regs = [x,0,y]+[0]*5
    a, b = ctl.pair(program("MUL"), r=regs)
    ctl.same(a, b, "MUL")
    lo, hi = (x*y)&65535, (x*y)>>16
    assert b.r[:2] == [lo,hi] and x != lo
    for late in (False, True):
        m = ctl.Machine(program("MUL"), None)
        m.r[:] = regs
        for _ in range(67):
            assert m.phase()
        assert m.cnt == 128
        v = m.look(2)
        assert (v["BLE"], v["src"], v["GW_n"], v["WA0"]) == (1,"299",0,1)
        assert m.phase() and m.r[:2] == [x,hi] and m.b == lo
        assert m.cnt == 129
        v = m.look(2)
        assert (v["BLE"], v["src"], v["GW_n"], v["WA0"]) == (0,"670-0",0,0)
        if late:  # LE still open when Q has the next valid driver
            m.b = v["Q"]
        assert m.phase()
        print(x, y, late, m.r[:2])
        assert m.r[:2] == ([x,hi] if late else [lo,hi])
