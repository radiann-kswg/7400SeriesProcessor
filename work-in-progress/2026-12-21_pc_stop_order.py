"""pc ⑦ の順序試験。各区間で整定させ、配線の伝播時間やアナログ波形は模擬しない。"""
from itertools import permutations
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sim.clock import ClockCard
from sim.ctrl import CtrlCard
from sim.netlist import Card
from sim.pmem_card import ProgramCard
from sim.tests.test_cards import bits, byte


EDGES = ("RUN", "T0_n", "T3_n")
STROBES = ("PCK", "ACK", "CCK", "ZCK")
WORDS = (0xF0A5, 0xF055, 0x0000, 0xFF00, 0x2000)


def branch_at_stop(loader_word, order, hold):
    clk, ctrl, pc, pm = ClockCard(), CtrlCard(), Card("pc"), ProgramCard()
    pm.words[0] = 0xF0A5  # JP A5
    pm.words[7] = loader_word
    pm.words[0xA5] = 0xFF00
    addr = 0
    trace = []

    def settle(levels):
        nonlocal addr
        mem = pm.cycle(pc=addr, la=7, run=levels["RUN"], t0_n=levels["T0_n"], rst_n=levels["RST_n"])
        inputs = {k: levels[k] for k in ("RUN", "T0_n", "T2_n", "T3_n", "RST_n")}
        state = ctrl.eval(dict(inputs, **bits("IR", mem["ir"] >> 8, 8, 8), COUT_n=1, ZERO_n=1))
        pins = {k: state[k] for k in ("PCK", "PC_LD_n", "PC_EN", "RST_n")}
        addr = byte(pc.eval(dict(pins, **bits("IR", mem["ir"], 8))), "PC")
        if not (state["WR_n"] and state["OSTB_n"] and mem["WE_n"]):
            raise ValueError("読出し中の書込みストローブ")
        trace.append(tuple(state[k] for k in STROBES))
        return mem

    settle(clk.eval(reset=1))
    for _ in range(4):
        for step in (0, 1):
            levels = clk.eval(step=step, run_sw=1)
            settle(levels)
    last = clk.eval(step=0, run_sw=0)
    settle(last)
    stopped = clk.eval(step=1, run_sw=0)

    if tuple(last[k] for k in EDGES) != (1, 1, 0) or tuple(stopped[k] for k in EDGES) != (0, 0, 1):
        raise ValueError("T3 実行から停止 T0 への境界でない")
    # 実際の各ゲート遅延は未指定。到着順ごとに 1 信号ずつ動かして整定させる。
    levels = last.copy()
    trace = trace[-1:]
    for signal in order:
        levels[signal] = stopped[signal]
        # 比較案だけ外向き RUN を保持。clk 内部の RUNSYNC と位相は停止済み。
        source = addr
        mem = settle(dict(levels, RUN=1) if hold else levels)
        if hold and (mem["RUN"], mem["pa"], mem["ir"]) != (1, source, pm.words[source]):
            raise ValueError("STEP 押下中に PC の語を保持できていない")
    released = clk.eval(step=0, run_sw=0)
    if (stopped["CK4"], released["CK4"]) != (1, 0) or any(released[k] != stopped[k] for k in EDGES):
        raise ValueError("STEP 解除で停止 T0 が変化")
    mem = settle(released)
    if (mem["RUN"], mem["T0_n"], mem["pa"], mem["ir"]) != (0, 0, 7, loader_word):
        raise ValueError("STEP 解除後に停止 T0 でローダ指定語へ切り替わらない")
    rising = tuple(sum(a[i] < b[i] for a, b in zip(trace, trace[1:])) for i in range(len(STROBES)))
    return addr, rising


if __name__ == "__main__":
    failures = 0
    for hold in (False, True):
        count = failed = 0
        for word in WORDS:
            for order in permutations(EDGES):
                addr, rising = branch_at_stop(word, order, hold)
                count += 1
                if (addr, rising) != (0xA5, (1, 0, 0, 0)):
                    failed += 1
                    print(f"{word:04X}", " -> ".join(order), f"PC={addr:02X}", dict(zip(STROBES, rising)))
        print("STEP 解除まで外向き RUN を保持（仮定）" if hold else "現行", f"要対策 {failed}/{count}")
        failures += failed
    sys.exit(int(failures != 0))
