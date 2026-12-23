"""IR を開く時刻を作る回路（pmem）の比較案。審査待ちで、正本と Codex のファイルは書き換えない。

    python -B check_open.py             端子・時間・動きの順・直流
    python -B check_open.py <新しい場所>  比較用の card.json と回路図も書き出す

74x221 の前半が T0_n↓（とリセットの解除）から測り、終わりで U13 の空いている FF を立てて 573 を開く。後半が T0_n↑ で FF を倒して閉じる。
見ないもの: 配線の反射、端子の波形、D50 の書込み保護との組み合わせ、221 の小さい C でのパルス幅の実測。
"""
import itertools
import sys
from math import log
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parent / "2026-12-22_min_change"))
import check_latch as c
import check_d157 as d157
q55, dc = c.q55, c.dc

R, C = 2000, 330                                    # 1 %、C0G 5 %。前半と後半で同じ値
LOW, HIGH, MONO = "SN74ABT573AN", "SN74F573N", "CD74HCT221E"
URL = {LOW: "sn74abt573a", HIGH: "sn74f573", MONO: "cd74hct221"}
LE_Q = {LOW: 7.2, HIGH: 13}                         # SCBS190F p.5、SDFS011A p.3（4.5〜5.5 V、50 pF）
TRIG, SET, CLR = 63, 44, 53                         # HCT221 の起動の最遅（125 ℃ の欄）、HCT74 の CLK→Q と CLR→Q（74 の欄は 35 と 44。余裕を見て大きく置く）。最速は 0 とみなす
K = (.602, .798)                                    # tW/RC。資料が保証する 0.1 µF・10 kΩ の −40〜85 ℃（SCHS166F p.6）
REST = 100                                          # 小さい C で足される時間の代表値 ns: 2 kΩ で 28 pF 140 ns、1000 pF 1.5 µs


def build(name):
    x = c.build(name)
    if name != "pmem": return x
    x["components"] = [p for p in x["components"] if p["ref"] not in ("R12", "C19")]
    for n in ("TURN_RC", "T0_POS", "T0_BUF"): del x["nets"][n]
    part = q55.devices(x)
    for ref, dev in (("U3", LOW), ("U4", HIGH)): part[ref].update(device=dev, datasheet=q55.TI + URL[dev] + ".pdf")
    x["nets"].update(IR_SET="open delay, rises to open", IR_CLR_n="close pulse", OPEN_CX="open timing", OPEN_RC="open timing", SHUT_CX="close timing", SHUT_RC="close timing")
    nets = "T0_n RST_n VCC IR_SET NC SHUT_CX SHUT_RC GND GND T0_n VCC IR_CLR_n NC OPEN_CX OPEN_RC VCC".split()
    part["U15"].update(part="74x221", device=MONO, datasheet=q55.TI + URL[MONO] + ".pdf",
                       role="IR を開く時刻と閉じる時刻", pins={str(i): n for i, n in enumerate(nets, 1)}, nc={"5": "unused", "13": "unused"})
    part["U13"]["pins"].update({"9": "IR_OPEN", "10": "VCC", "11": "IR_SET", "12": "VCC", "13": "IR_CLR_n"})
    part["U13"].get("nc", {}).pop("9", None)
    for ref, kind, value, a, b in (("R12", "R", f"{R} 1%", "VCC", "OPEN_RC"), ("R13", "R", f"{R} 1%", "VCC", "SHUT_RC"),
                                   ("C19", "C", f"{C}p 5%", "OPEN_RC", "OPEN_CX"), ("C21", "C", f"{C}p 5%", "SHUT_RC", "SHUT_CX")):
        x["components"].append(dict(ref=ref, kind=kind, value=value, role="IR open timing", pins={"1": a, "2": b}))
    return x


def width(r=R, cap=C, rest=(0, 2)):
    """221 のパルス幅の最短と最長 ns。小さい C で足される時間は、無いときから代表値の 2 倍まで。"""
    return (K[0] * r * .99 * cap * .95 / 1000 + rest[0] * REST * r / 2000, K[1] * r * 1.01 * cap * 1.05 / 1000 + rest[1] * REST * r / 2000)


def window():
    """幅に許される範囲。下は IN の終わり（ctrl の C15 150 pF）、上は枠の PCK→IR 1,000 ns。"""
    base = q55.margins(mem_pf=300)
    opened = q55.OHM * .99 * 300 * .95 / 1000 * log(3.80 / 1.4)
    return opened - base["RSEL"], d157.FETCH - max(LE_Q.values()) - d157.DIFF - d157.SKEW - TRIG - SET


def test_pins():
    new, ref, now = (q55.devices(x) for x in (build("pmem"), c.build("pmem"), q55.original("pmem")))
    assert all(new[u]["pins"] == ref[u]["pins"] for u in ("U3", "U4"))       # 573 直結案（端子の検査済み）と同じ 16 組
    assert all(new["U13"]["pins"][str(i)] == now["U13"]["pins"][str(i)] for i in range(1, 8))
    n = lambda x: sum(r[0] == "U" for r in x)
    print(f"端子: U3・U4 は 573 直結案と同じ。pmem の IC は {n(now)} → {n(new)} 個、増える部品 {sorted(set(new) - set(now))}")
    assert n(new) == n(now) + 1


def test_time():
    (lo, hi), (a, b) = width(), window()
    print(f"幅: {lo:.0f}〜{hi:.0f} ns（代表 {.7 * R * C / 1000 + REST:.0f}）。許される範囲 {a:.1f}〜{b:.1f} ns。残り {lo - a:.0f} と {b - hi:.0f} ns")
    assert a < lo and hi < b
    last = TRIG + hi + SET                                                       # T0_n↓ から IR_OPEN↑
    ready = last + max(LE_Q.values())
    print(f"PCK→IR {ready + d157.DIFF + d157.SKEW:.0f} / {d157.FETCH} ns、IN の始まりに R が空くまで {d157.PCK + ready + d157.DIFF + d157.SKEW + d157.FREE:.0f} / {d157.T0} ns")
    print(f"IN の終わり: 外部の解放から IR が動くまで残り {lo - a:.0f} ns。pc ⑦ は PCK から IR4〜7 まで {lo - 9.5 - 5.8 - 11.4 - 20:.0f} ns 残る")
    shut = TRIG + CLR
    print(f"閉じる: T0_n↑ から最遅 {shut} ns。PD が変わる T3 の終わりまで {3 * d157.T0 - d157.DIFF - shut - d157.SKEW:.0f} ns 残る")
    phase = 10
    while phase - d157.DIFF - ready - max(45, 63.5) - d157.SKEW < 0: phase += 10
    print(f"この回路だけで見た 1 位相の下限は約 {phase} ns（D9 は {d157.T0}）")
    for r, cap in ((R, 100), (R, 1000)):
        x, y = width(r, cap)
        assert x < a or y > b, (r, cap)
    return lo, hi, a


class Sim:
    """card.json の端子から U15・U13 の後半・573 の LE だけを動かす。時刻は ns。"""
    def __init__(self, card, w1, w2, trig, dq, q0):
        p = q55.devices(card)
        self.m, self.f, self.le = p["U15"]["pins"], p["U13"]["pins"], p["U3"]["pins"]["11"]
        assert p["U4"]["pins"]["11"] == self.le == self.f["9"]
        self.w, self.trig, self.dq, self.q0 = (w1, w2), trig, dq, q0

    def pulses(self, half, wave):
        a, b, r = ((1, 2, 3), (9, 10, 11))[half]
        fire = lambda t: (not val(wave, self.m[str(a)], t)) and val(wave, self.m[str(b)], t) and val(wave, self.m[str(r)], t)
        out, busy, was = [], -1e9, fire(0)
        for t in sorted({t for w in wave.values() for t, _ in w if t > 0}):
            now = fire(t)
            if now and not was and t >= busy:
                busy = t + self.trig + self.w[half]; out.append((t + self.trig, busy))
            was = now
        return out

    def run(self, wave):
        wave = dict(wave)
        for half, (qn, q) in enumerate((("4", "13"), ("12", "5"))):
            p = self.pulses(half, wave)
            for pin, idle in ((qn, 1), (q, 0)): wave[self.m[pin]] = [(0, idle)] + [(t, v) for s, e in p for t, v in ((s, 1 - idle), (e, idle))]
        clk, clr, data = self.f["11"], self.f["13"], self.f["12"]
        q, out, prev = self.q0, [(0, self.q0)], val(wave, clk, 0)
        for t in sorted({t for n in (clk, clr) for t, _ in wave.get(n, [])}):
            now = val(wave, clk, t)
            new = 0 if not val(wave, clr, t) else val(wave, data, t) if now and not prev else q
            prev = now
            if new != q: q = new; out.append((t + self.dq, q))
        return out


def val(wave, net, t):
    if net in ("VCC", "GND"): return int(net == "VCC")
    return [v for s, v in wave[net] if s <= t][-1]


def scenarios(p=2500):
    """T0_n と RST_n の波形。位相は CK4 の縁で進み、リセットは縁と関係なく T0 に戻す。"""
    def make(cycles, reset=None, first=p):
        ev, rst = [(0, 1), (first, 0)], [(0, 1)]                                 # T3 の途中から始める
        if reset:
            on, off = reset; rst += [(on, 0), (off, 1)]
        start = [first]
        while start:
            s = start.pop()
            for i in range(cycles):
                for k, v in ((p, 1), (4 * p, 0)):
                    at = s + i * 4 * p + k
                    if reset and s < reset[1] and at >= reset[0]: break
                    ev.append((at, v))
                else: continue
                break
            if reset and s < reset[1]:
                if ev[-1][1]: ev.append((reset[0] + 1, 0))
                start.append((int(reset[1] // p) + 1) * p)                       # 解除後、次の CK4↑ から T0 を 1 位相やり直す
        return {"T0_n": ev, "RST_n": rst}
    yield "投入してそのまま停止", {"T0_n": [(0, 0)], "RST_n": [(0, 0), (5000, 1)]}
    yield "投入して自動で走る", {"T0_n": [(0, 0)] + [(5000 + 3 * p + t, v) for i in range(3) for t, v in ((4 * p * i, 1), (4 * p * i + 3 * p, 0))], "RST_n": [(0, 0), (5000, 1)]}
    yield "3 命令走って停止", make(3)
    for on in range(p + p // 2, 9 * p, 90):
        for hold in (1000, 1e6): yield f"{on} で {hold:.0f} ns のリセット", make(2, reset=(on, on + hold))


def faults(card, w, early):
    """LE が早く開く・閉じない・開かないを数える。"""
    bad = {"早い": 0, "閉じない": 0, "開かない": 0}; n = 0
    for w1, w2, trig, dq, q0 in itertools.product(w, w, (0, TRIG), (0, CLR), (0, 1)):
        sim = Sim(card, w1, w2, trig, dq, q0)
        for name, wave in scenarios():
            n += 1
            le = {"LE": sim.run(wave)}
            t0, rs = wave["T0_n"], wave["RST_n"]
            low = lambda t: not val(wave, "RST_n", t)
            for (t, v), nxt in zip(t0, t0[1:] + [(1e12, None)]):
                if v and t and nxt[0] - t > 500:                                    # T1〜T3: 閉じていて、次の T0 の初めまで開かない
                    if val(le, "LE", min(t + TRIG + CLR + 1, nxt[0])): bad["閉じない"] += 1
                    if not low(nxt[0]) and any(val(le, "LE", nxt[0] + k) for k in (0, early / 2, early - 1)): bad["早い"] += 1
                if not v:                                                        # T0: 期限までに開き、終わりまで開いたまま
                    start = max([t] + [s for s, x in rs if x and s > t and s < nxt[0]])
                    due = start + TRIG + max(w) + SET + CLR
                    if due < nxt[0] and not low(due) and not all(val(le, "LE", x) for x in (due, min(nxt[0] - 1, due + 5e6))): bad["開かない"] += 1
    return n, bad


def test_moves(lo, hi, early):
    n, bad = faults(build("pmem"), (lo, hi), early)
    print(f"動きの順: 投入・停止・リセット {n} 通りで {bad}")
    assert not any(bad.values())
    def broken(edit):
        x = build("pmem"); edit(q55.devices(x)); return x
    trials = {"221 の 2 番を VCC に（解除で起動しない）": ("開かない", lambda p: p["U15"]["pins"].update({"2": "VCC"})),
              "FF の CLR を VCC に（閉じない）": ("閉じない", lambda p: p["U13"]["pins"].update({"13": "VCC"})),
              "FF を Q から取る（すぐ開く）": ("早い", lambda p: (p["U15"]["pins"].update({"13": "IR_SET", "4": "NC"}))),
              "後半を T0_n↓ で起動": ("閉じない", lambda p: p["U15"]["pins"].update({"9": "T0_n", "10": "VCC"}))}
    for title, (kind, edit) in trials.items():
        got = faults(broken(edit), (lo, hi), early)[1]
        print(f"  悪い例 {title}: {got}"); assert got[kind], title
    got = faults(build("pmem"), (120, 200), early)[1]; print("  悪い例 幅が短い:", got); assert got["早い"]


def test_dc():
    dc.SPEC_DIRS.insert(0, HERE / "pinspec")
    dc.NEW.update({LOW: dc.NEW["SN74ABT574AN"], HIGH: (.6, 20, 2, .8, [(24, .5)], [(1, 2.5), (3, 2.4)], 55),
                   MONO: (.001, 1, 2, .8, [(4, .33)], [(4, 3.84)], .08)})
    swaps = {k: v for k, v in dc.CANDIDATES.items() if k.split(".")[0] in dc.CARDS and k not in ("pmem.U3", "pmem.U4")} | {"ctrl.U13": "SN74LS74AN"}
    keep = {k: v for k, v in swaps.items() if not k.startswith("io.")}
    why = lambda rows: {(x[1], x[2], w) for x in rows for w in x[9]}
    for title, sw in (("今の型番", {}), ("型番の候補と一緒", swaps), ("io は今の型番のまま", keep)):
        dc.OVERRIDE = {}; r0, b0, _ = dc.check("", sw, quiet=True)
        dc.OVERRIDE = {n: build(n) for n in ("clk", "ctrl", "pmem")}
        r, b, wait = dc.check("", sw, quiet=True)
        ir = [x for x in r if x[2] in ("pmem.U3", "pmem.U4")]
        for ref in ("pmem.U3", "pmem.U4"):
            l, h = (max((x for x in ir if x[2] == ref), key=lambda x: x[k]) for k in (4, 6))
            print(f"直流（{title}）: {ref} L {l[4]:.2f} mA（{l[1]}）、H {h[6] * 1000:.0f} µA（{h[1]}）。枠は {d157.IR_OUT}")
        t0, op = (next(x for x in r if x[1].endswith(n)) for n in ("T0_n", "IR_OPEN"))
        print(f"  新しい違反 {sorted(why(b) - why(b0))}。T0_n の L は {t0[4] * 1000:.0f} µA、IR_OPEN の L は {op[4]:.3f} mA")
        assert len(ir) == 16 and not why(b) - why(b0) and t0[4] <= .05
    drive = {LOW: (64, 3000), HIGH: (24, 3000)}
    assert all(l >= d157.IR_OUT[0] and h >= d157.IR_OUT[1] for l, h in drive.values())
    print("IR の出力保証:", drive, "は枠", d157.IR_OUT, "を満たす")


if __name__ == "__main__":
    test_pins(); test_moves(*test_time()); test_dc()
    if len(sys.argv) == 2:
        sys.path.insert(0, str(q55.WIP.parent / "scripts"))
        import gen_card
        gen_card.PINSPEC_DIRS[:0] = [HERE / "pinspec"]
        gen_card.PINSPEC_DIRS.append(q55.WIP.parents[1] / "7400SeriesCollection/pcb-demo/_carrier/pinspec")   # サブモジュール未取得のとき
        q55.build = build
        q55.emit(Path(sys.argv[1]).resolve())
