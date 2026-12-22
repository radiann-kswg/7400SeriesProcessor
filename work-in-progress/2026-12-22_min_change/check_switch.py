"""pmem の 573 案に、ローダの要求（LOE_n・PWE_n）とバスの受け渡しを重ねる。D89 の「最後の STEP を離す前の要求」と、READ へ戻してから RUN を受けるまでの待ち。

    python -B check_switch.py        （数秒）

カードの配線は sim/ のモデル、573 は check_latch.py と同じ置き方。時間は pmem の DESIGN.md 6.2 と turnaround.py の値。
見ないもの: PD が浮いている間の IR の波形、接点の跳ね、要求そのものの準安定。
"""
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from itertools import permutations
from math import log
import check_latch as cl
from check_latch import ClockCard, M, q55

OLD, LOADER = 0xF0A5, 0x3C5A            # 最後の命令は JMP A5。ローダの語

def run(order, req, armed, early=False):
    """T3 で止める寸前から STEP を押して停止の T0 へ。order は RUN・T0_n・T3_n・OPEN（573 が開く）・REQ（要求が来る）の順。"""
    clk, ctrl, pc, pm = ClockCard(), M["CtrlCard"](), M["Card"]("pc"), M["ProgramCard"]()
    pm.words[0], pm.words[7] = OLD, 0x1234
    bits, byte, s = M["bits"], M["byte"], dict(addr=0, ir=0, trace=[], we=0)
    idle, ask = dict(loe_n=1, pwe_n=1), dict(loe_n=0, pwe_n=0 if req == "WRITE" else 1)
    now = dict(ask if not armed else idle)              # armed = 0: 電源投入から要求が出たまま（ARM が立たない）
    def settle(v, opened):
        for _ in range(3):
            m = pm.cycle(pc=s["addr"], la=7, run=v["RUN"], t0_n=v["T0_n"], rst_n=v["RST_n"], data=LOADER, **now)
            if opened: s["ir"] = m["ir"]
            st = ctrl.eval(dict({k: v[k] for k in ("RUN", "T0_n", "T2_n", "T3_n", "RST_n")}, **bits("IR", s["ir"] >> 8, 8, 8), COUT_n=1, ZERO_n=1))
            s["addr"] = byte(pc.eval(dict({k: st[k] for k in ("PCK", "PC_LD_n", "PC_EN", "RST_n")}, **bits("IR", s["ir"], 8))), "PC")
            s["trace"].append(tuple(st[k] for k in M["STROBES"])); s["we"] |= not m["WE_n"]; assert st["WR_n"] and st["OSTB_n"]
            assert not (m["loader_drive"] and (v["RUN"] or v["T0_n"]))    # 実行中と T1〜T3 はローダに渡さない
    settle(clk.eval(reset=1), True); s["we"] = 0
    for _ in range(4):
        for step in (0, 1): v = clk.eval(step=step, run_sw=1); settle(v, not v["T0_n"])
    last = clk.eval(step=0, run_sw=0); settle(last, False); stop = clk.eval(step=1, run_sw=0)
    s["trace"] = s["trace"][-1:]; v, opened = last.copy(), False
    for e in order:
        if e == "OPEN": opened = True
        elif e == "REQ": now.update(ask)
        else: v[e] = stop[e]
        settle(v, opened)
    t = s["trace"]; edges = tuple(sum(a[i] < b[i] for a, b in zip(t, t[1:])) for i in range(4))
    return s["addr"] == 0xA5 and edges == (1, 0, 0, 0), s["ir"], pm.words[7], s["we"]

E5 = ("RUN", "T0_n", "T3_n", "OPEN", "REQ")
late = [o for o in permutations(E5) if o.index("OPEN") > max(o.index("T3_n"), o.index("T0_n"))]
early = [o for o in permutations(E5) if o.index("REQ") < o.index("OPEN") < o.index("T3_n") and o.index("RUN") < o.index("OPEN") > o.index("T0_n")]

def logic(a): return a[1:], run(*a)

def time_():
    # ns。C17・C18 は 4.7 kΩ ±5%・1 nF ±10%（DESIGN.md 6.2）。ゲートは U12 30、U14 35、U11 41、SRAM tOE 30、tAA 55、PM-A 40、RUNSYNC 9.2
    rc = 5428.5 * log(3.84 / (3.84 - 2.1)); skew, diff, phase = 20, 9.5, 2500
    use = max(44 + 8.7, 14 + 44 + 4.5 + 15)              # PD の確定 → T1 までに要る分（下位と PC、上位と RSEL の解放）
    from_lbuf, from_loe = rc + 41 + 30, 2 * 30 + 35 + 41 + rc + 41 + 30
    w = lambda t: t + use + skew + diff - phase
    print(f"READ へ戻す: LBUF_n↑ から PD の確定まで最長 {from_lbuf:.0f}、LOE_n↑ から {from_loe:.0f} ns（ローダ自身の遅れは別）")
    print(f"  RUN を取り込む CK4↑ より前に要る待ち: LBUF_n↑ から {w(from_lbuf):.0f}、LOE_n↑ から {w(from_loe):.0f} ns。1 位相 {phase} ns を必ずはさめば残り {phase - w(from_loe):.0f} ns")
    print(f"  READ のまま RUN↑: 番地の切替から T1 まで残り {phase - diff - skew - 9.2 - 40 - 55 - use:.0f} ns")
    lo = q55.OHM * .99 * q55.MEM_PF * .95 / 1000 * log(3.80 / 1.4); hi = q55.OHM * 1.01 * (q55.MEM_PF * 1.05 + 20) / 1000 * log((5.26 - .34) / (.5 - .34)) + 3 * 48
    print(f"  573 が開くのは T0_n↓ の {lo:.0f}〜{hi:.0f} ns 後。T0 の間に開いている幅は {phase - diff - hi:.0f} ns 以上")
    assert 0 < w(from_loe) < phase

if __name__ == "__main__":
    jobs = [(o, r, a) for o in late for r in ("READ_REQ", "WRITE") for a in (0, 1)]
    with ProcessPoolExecutor(4) as ex:
        res = list(ex.map(logic, jobs, chunksize=4)); bad = list(ex.map(logic, [(o, "READ_REQ", 1) for o in early], chunksize=4))
    for r in ("READ_REQ", "WRITE"):
        for a in (0, 1):
            x = [y for k, y in res if k == (r, a)]
            print(f"{r} ARM={a}: {len(x)} 通り、飛び先か縁の誤り {sum(not y[0] for y in x)}、最後の IR {dict(Counter(hex(y[1]) for y in x))}、WE_n が L になった {sum(bool(y[3]) for y in x)}、LA の番地の語 {dict(Counter(hex(y[2]) for y in x))}")
    print(f"悪い例（573 が PCK↑ より先に開く）: {len(bad)} 通り中 {sum(not y[0] for _, y in bad)} を検出")
    time_()
    assert all(y[0] and y[1] == LOADER for _, y in res) and all(not y[0] for _, y in bad)
