"""cpu_stop.mjs へ渡す入力と期待値。命令モデル（sim/machine.py）と構造モデル（sim/structural.py）が一致した値だけを JSON で標準出力に書く。"""
import json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent; ROOT = HERE.parents[1]
sys.dont_write_bytecode = True
sys.path[:0] = [str(ROOT), str(HERE)]
import check_latch
from sim.asm import assemble
from sim.machine import Machine
from sim.structural import Structural

# すべての分岐条件の成立・不成立と、IN・OUT・ST。最後は HLT
BRANCH = """
        IN 2
        ST 1
        OUT 5
        JZ bad
        JNZ a
bad:    HLT
a:      LDI 0
        JNZ bad
        JZ b
        HLT
b:      LDI 200
        ADDI 100
        JNC bad
        JC c
        HLT
c:      OUT 3
        LDI 1
        ADDI 1
        JC bad
        JNC d
        HLT
d:      IN 2
        OUT 0
        JMP e
        HLT
e:      LD 1
        OUT 15
        HLT
"""
LIMIT = 256
PORT = 0xA6

def ram(m): return [None if x is None else x | y << 4 for x, y in zip(m.ram_lo.mem, m.ram_hi.mem)]
def snap(m, valid): return dict(pc=m.pc, a=m.a, c=m.c, z=m.z, ram=ram(m), out=m.out.copy(), valid=valid)

def follow(rom, start=None, steps=LIMIT):
    """start（省くと電源投入）から steps 命令ぶん、または HLT までの境目の状態。"""
    ports = [255] * 16; ports[2] = PORT
    m, s = Machine(rom, ports), Structural(rom, ports)
    if start:
        for x in (m, s):
            x.pc, x.a, x.out = start["pc"], start["a"], start["out"].copy()
            for i, v in enumerate(start["ram"]):
                if v is not None: x.ram_lo.mem[i], x.ram_hi.mem[i] = v & 15, v >> 4
        m.c, m.z, s.cq, s.zq = start["c"], start["z"], 1 - start["c"], 1 - start["z"]   # FF は反転を持つ
    valid = start["valid"] if start else 0; states = [snap(m, valid)]
    while not m.halted and len(states) <= steps:
        op = rom[m.pc] >> 12; m.step(); s.cycle(); valid |= int(op < 8 or op in (10, 11, 14))
        assert snap(m, valid) == snap(s, valid), (m.pc, "命令モデルと構造モデルの不一致")
        states.append(snap(m, valid))
    assert m.halted or start, "停止しない"
    return states

def zero(s): return dict(s, pc=0, c=0, z=0, valid=0)

def resets(rom, states):
    """前の続きから先頭へ戻して実行し、命令 i の位相 p で RESET、そこから先頭の 2 命令。T2 の終わりの縁までに ST・OUT は書き終わる。"""
    out, cur = [], states[-1]
    for i in range(len(states) - 1):
        for p in range(4):
            path = follow(rom, zero(cur), i + 1); a, b = path[i], path[i + 1]
            after = zero(dict(a, ram=b["ram"], out=b["out"]) if p >= 2 else a)
            out.append(dict(at=i, phase=p, path=path, states=follow(rom, after, 2))); cur = out[-1]["states"][-1]
    return out

if __name__ == "__main__":
    pmem = {x["ref"]: x for x in check_latch.build("pmem")["components"]}
    pc = json.loads((ROOT / "hw/cards/pc/card.json").read_text(encoding="utf-8"))
    runs = []
    for name, text in (("branch", BRANCH), ("mul", (ROOT / "sim/programs/mul_nixie.asm").read_text(encoding="utf-8"))):
        rom = assemble(text); states = follow(rom)
        jumps = {(rom[a["pc"]] >> 8 & 15, b["pc"] != a["pc"] + 1) for a, b in zip(states, states[1:]) if rom[a["pc"]] >> 12 == 15}
        runs.append(dict(name=name, rom=rom, states=states, resets=resets(rom, states) if name == "branch" else []))
        if name == "branch": assert {(0, True), *((f, t) for f in (1, 2, 3, 4) for t in (False, True))} <= jumps, jumps
    print(json.dumps(dict(port=PORT, runs=runs, latch=[pmem[r] for r in ("U3", "U4")], pc=[x for x in pc["components"] if x.get("part")])))
