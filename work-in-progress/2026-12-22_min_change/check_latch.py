"""pmem の 244 を 2 個とも 573 に差し替え、IR0〜15 を T0 の途中まで保つ案の検査。正本と Codex のファイルは書き換えない。

    python -B check_latch.py             端子・順序・時間・直流・リセット解除
    python -B check_latch.py <新しい場所>  比較用の card.json と回路図も書き出す

Codex の turnaround.py（Q55 の比較図）から U16 を取り、U3・U4 を差し替える。ctrl・clk は Q55 のまま。
見ないもの: 配線の反射、端子の波形、D50 の書込み保護との組み合わせ。
"""
import sys
from itertools import permutations, product
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path[:0] = [str(HERE.parents[1]), str(HERE.parent), str(HERE.parent / "2026-12-22_order"), str(HERE.parent / "2026-12-22_mix_dc")]
import turnaround as q55
import check_dc as dc
from runpy import run_path
from sim.clock import ClockCard

LOW, HIGH = "SN74HCT573N", "SN74ALS573CN"      # D36 で pc U3 の CD74ACT573E とも分ける。IR0〜7 は最大 2.7 mA、IR8〜11 は 17.5 mA
LINK = {LOW: "https://www.ti.com/lit/ds/symlink/sn74hct573.pdf", HIGH: "https://www.ti.com/lit/ds/symlink/sn74als573c.pdf"}
# 4.5 V・50 pF の表。SCLS176G p.5、SDAS048D pp.2–3（頁を目視）
AC = {LOW: dict(d=44, le=44, width=25, setup=13, hold=5), HIGH: dict(d=14, le=20, width=10, setup=10, hold=7)}
A_Y = ((2, 18), (4, 16), (6, 14), (8, 12), (11, 9), (13, 7), (15, 5), (17, 3))   # 74x244 の入力 → 出力


Q55 = q55.build

def build(name):
    c = Q55(name)
    if name != "pmem": return c
    old = {x["ref"]: x for x in q55.original("pmem")["components"]}
    c["components"] = [x for x in c["components"] if x["ref"] not in ("U16", "C21")]
    for i in range(8, 16): del c["nets"][f"HOLD{i}"]
    c.update(card="pmem_trial", title="pmem 573 swap trial")
    for x in c["components"]:
        if x["ref"] not in ("U3", "U4"): continue
        dev, was = (LOW if x["ref"] == "U3" else HIGH), old[x["ref"]]["pins"]
        pins = {"1": "GND", "10": "GND", "11": "IR_OPEN", "20": "VCC"}
        for i, (a, y) in enumerate(A_Y): pins[str(2 + i)], pins[str(19 - i)] = was[str(a)], was[str(y)]
        x.update(part="74x573", device=dev, datasheet=LINK[dev], pins=pins)
    return c


def test_pins():
    """573 の Dn→Qn のつながりが、いまの 244 と同じ PD→IR か。"""
    now, new = q55.devices(q55.original("pmem")), q55.devices(build("pmem"))
    pair = lambda p, t: {(p[str(a)], p[str(y)]) for a, y in t}
    for r in ("U3", "U4"):
        got = pair(new[r]["pins"], [(2 + i, 19 - i) for i in range(8)])
        assert got == pair(now[r]["pins"], A_Y) and len(got) == 8 and all(d[2:] == q[2:] for d, q in got), r
    assert "U16" not in new and len(new) == len(now) + 4       # U15、R12、C19、C20 だけ増える
    print(f"端子: PD→IR の 16 本は今の 244 と同じ。pmem の IC は {sum(r[0]=='U' for r in now)} → {sum(r[0]=='U' for r in new)} 個（Q55 の図は {sum(r[0]=='U' for r in q55.devices(Q55('pmem')))} 個）")


M = run_path(str(HERE.parent / "2026-12-21_pc_stop_order.py"))

def run(word, order):
    clk, ctrl, pc, pm = ClockCard(), M["CtrlCard"](), M["Card"]("pc"), M["ProgramCard"]()
    pm.words[0], pm.words[7], pm.words[0xA5] = 0xF0A5, word, 0xFF00
    bits, byte, s = M["bits"], M["byte"], dict(addr=0, ir=0, trace=[])
    def settle(v, opened):
        for _ in range(3):                         # 573 が開いている間は PC → SRAM → IR → 制御 → PC を整定させる
            mem = pm.cycle(pc=s["addr"], la=7, run=v["RUN"], t0_n=v["T0_n"], rst_n=v["RST_n"])
            if opened: s["ir"] = mem["ir"]
            st = ctrl.eval(dict({k: v[k] for k in ("RUN", "T0_n", "T2_n", "T3_n", "RST_n")}, **bits("IR", s["ir"] >> 8, 8, 8), COUT_n=1, ZERO_n=1))
            s["addr"] = byte(pc.eval(dict({k: st[k] for k in ("PCK", "PC_LD_n", "PC_EN", "RST_n")}, **bits("IR", s["ir"], 8))), "PC")
            s["trace"].append(tuple(st[k] for k in M["STROBES"]))
            assert st["WR_n"] and st["OSTB_n"] and mem["WE_n"]
    settle(clk.eval(reset=1), True)
    for _ in range(4):
        for step in (0, 1):
            v = clk.eval(step=step, run_sw=1); settle(v, not v["T0_n"])
    last = clk.eval(step=0, run_sw=0); settle(last, False)
    stop = clk.eval(step=1, run_sw=0)
    s["trace"] = s["trace"][-1:]; v, opened = last.copy(), False
    for e in order:
        if e == "OPEN": opened = True
        else: v[e] = stop[e]
        settle(v, opened)
    t = s["trace"]
    return s["addr"], tuple(sum(a[i] < b[i] for a, b in zip(t, t[1:])) for i in range(4)), s["ir"]

def test_order():
    """573 が PCK↑ の後に開くなら、RUN・T0_n・T3_n がどの順でも、飛び先は A5、余分な縁は無し、最後に見えるのはローダの語。"""
    words = sorted({0xF0A5, 0xF055, 0x0000, 0xFF00, 0x2000} | {0xF000 | i for i in range(256)} | {i << 12 | 0x55 for i in range(16)})
    late = [o for o in permutations(("RUN", "T0_n", "T3_n", "OPEN")) if o.index("OPEN") > max(o.index("T3_n"), o.index("T0_n"))]
    early = [o for o in permutations(("RUN", "T0_n", "T3_n", "OPEN")) if o.index("RUN") < o.index("OPEN") < o.index("T3_n")]
    bad = lambda orders: sum(run(w, o) != (0xA5, (1, 0, 0, 0), w) for w in words for o in orders)
    b, e = bad(late), bad(early)
    print(f"順序: 573 が PCK↑ の後に開く {len(words)*len(late)} 件で不一致 {b}。悪い例（PCK↑ より先に開く）は {len(words)*len(early)} 件中 {e} 件を検出")
    assert b == 0 and e > 0


def margins(mem_pf=q55.MEM_PF, phase=2500, skew=20, pd_ready=180):
    """ns。turnaround.margins と同じ仮定（RC・しきい値・配線と到着の差 20）で、573 と pc ⑦ に関わる行だけを計算し直す。"""
    from math import log
    lo, hi = q55.OHM * .99 * mem_pf * .95 / 1000, q55.OHM * 1.01 * (mem_pf * 1.05 + 20) / 1000
    first = lo * log(3.80 / 1.4)                                 # T0_n↓ → 573 が開き始める、最も早い側。ゲートの最短は 0
    last = hi * log((5.26 - .34) / (.5 - .34)) + 3 * 48
    diff = 10.5 - 1                                              # clk U7 AHCT139 の出力どうしの差
    out = {}
    out["pc⑦ PCK↑ 後の IR4〜7（11.4 が要る）"] = first - diff - 5.8 - 11.4 - skew
    out["PC_LD_n（8.7 が要る。同じ命令の上位から作る）"] = first - diff - 5.8 - 8.7 - skew
    for dev, x in AC.items():
        ready = max(last + x["le"], pd_ready + x["d"])
        n = "下位" if dev == LOW else "上位"
        out[f"{n} IR の確定から T1 まで"] = phase - diff - ready - skew
        out[f"{n} LE の幅（{x['width']} が要る）"] = phase - diff - last - x["width"] - skew
        out[f"{n} 閉じる前の PD（{x['setup']} が要る）"] = phase - diff - pd_ready - x["setup"] - skew
        out[f"{n} 閉じた後の PD（{x['hold']} が要る）"] = 3 * phase - diff - (hi * log(3.80 / (3.80 - 2.1)) + 3 * 48) - x["hold"] - skew
    up = out["上位 IR の確定から T1 まで"]
    out["FN を T1 の 45 前に確定"], out["RSEL を T1 までに解放"] = up - 45, up - 44 - 4.5 - 15
    return out

def test_time():
    m, old = margins(), q55.margins()
    for k, v in m.items(): print(f"  {k}: 残り {int(v*10)/10} ns")
    print(f"  Q55 の行で変わらないもの: R の保持 {old['ACK']:.2f}、外部の解放 → IR が動き始める {old['RSEL']:.2f} ns（turnaround.py と同じ）")
    print(f"  いまの io の U3（SN74ALS244CN、解放の最短 1 ns）のままなら R の保持は {old['ACK']-1:.2f} ns")
    assert min(m.values()) > 0 and old["ACK"] - 1 > 0 and margins(mem_pf=0)["pc⑦ PCK↑ 後の IR4〜7（11.4 が要る）"] < 0
    # 1 位相をどこまで縮められるか（D9 の 100 kHz は 1 位相 2500 ns）
    p = 2500
    while min(margins(phase=p - 10).values()) > 0 and min(q55.margins(phase=p - 10).values()) > 0: p -= 10
    print(f"  すべての行が正のままで縮められる 1 位相の下限は約 {p} ns")


def test_dc():
    dc.NEW.update({HIGH: (.1, 20, 2, .8, [(24, .5)], [(.4, 2.5), (2.6, 2.4)], 27)})
    swaps = {k: v for k, v in dc.CANDIDATES.items() if k.split(".")[0] in dc.CARDS and not k.startswith("pmem.U4")} | {"ctrl.U13": "SN74LS74AN"}
    keep = {k: v for k, v in swaps.items() if not k.startswith("io.")}
    for title, sw in (("型番の候補と一緒", swaps), ("io は今の型番のまま", keep)):
        dc.OVERRIDE = {}; r0, b0, _ = dc.check("", sw, quiet=True)
        dc.OVERRIDE = {n: build(n) for n in ("clk", "ctrl", "pmem")}
        r, b, wait = dc.check("", sw, quiet=True)
        why = lambda rows: {(x[1], x[2], w) for x in rows for w in x[9]}
        ir = [x for x in r if x[2] in ("pmem.U3", "pmem.U4")]
        for ref in ("pmem.U3", "pmem.U4"):
            w = max((x for x in ir if x[2] == ref), key=lambda x: x[4])
            h = max((x for x in ir if x[2] == ref), key=lambda x: x[6])
            print(f"直流（{title}）: {ref} の重い側は {w[1]} の L {w[4]:.3f}/{w[5]:g} mA、{h[1]} の H {h[6]:.3f}/{h[7]:g} mA")
        t0 = next(x for x in r if x[1] == "T0_n")
        print(f"  新しい違反 {len(why(b) - why(b0))} 件。T0_n の L は {t0[4]*1000:.0f} µA。AHCT139 は 50 µA まで VOL 0.1 V（SCLS267M p.4）なので、HCT14 の VT− 0.5 V まで {500-100} mV")
        assert len(ir) == 16 and not why(b) - why(b0) and t0[4] <= .05


def test_reset():
    """自動運転中に RESET を離す瞬間が CK4↑ と重なり、FF ごとに取り込む・取り込まないが分かれても、半端な命令が始まらないか。"""
    def step(q1, q2, run, j, k):
        en = int(not (int(not (q1 == 0 and q2 == 1)) and run))
        d = (0, 0) if en else (1 - q2, q1)
        jj, kk = (j, k) if en else (0, 1)
        r = {(0, 0): 0, (0, 1): run, (1, 0): 1 - run, (1, 1): 1}[jj, kk]
        return d[0], d[1], r
    clk = ClockCard(); clk.eval(reset=1)                         # 式がカードの配線と同じか
    for sw in (0, 1, 1, 1, 0, 1, 0, 0, 1, 0, 0, 0, 0):
        want = step(*clk.q, sw, sw); clk.eval(step=1, run_sw=sw); assert clk.q == want; clk.eval(step=0, run_sw=sw)
    seen = set()
    for took in product((0, 1), repeat=3):
        for j, k in product((0, 1), repeat=2):                   # RUN_SW も同時に動き、J と K_n が別の値を拾う場合を含む
            seen.add(tuple(a if t else 0 for a, t in zip(step(0, 0, 0, j, k), took)))
    print(f"リセット解除: 取り込みの分かれ方 {2**3*4} 通りの行き先は {sorted(seen)}（Q1, Q2, RUN）だけ")
    assert seen == {(0, 0, 0), (0, 0, 1)}
    for run in (0, 1):                                           # 実行中・T3 で J と K_n が割れても、RUN は 0 か 1。位相は必ず T0 へ
        for j, k in product((0, 1), repeat=2): assert step(0, 1, run, j, k)[:2] == (0, 0)
    for q in ((0, 0), (1, 0), (1, 1)):
        for j, k in product((0, 1), repeat=2): assert step(*q, 1, j, k)[2] == 1
    print("  RUN/STOP を CK4↑ と同時に動かしても、命令の途中では RUN が変わらず、境目では位相が必ず T0 に戻る")


if __name__ == "__main__":
    test_pins(); test_order(); test_time(); test_dc(); test_reset()
    if len(sys.argv) == 2:
        q55.build = build                                        # 書き出しは turnaround.py の処理をそのまま使う
        q55.emit(Path(sys.argv[1]).resolve())
