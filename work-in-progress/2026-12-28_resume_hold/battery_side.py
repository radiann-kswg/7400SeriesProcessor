"""battery.py の止める印（B12）のうち、電池で動く側だけの回路の計算（ngspice 42。机上、審査前、採用していない）。

    python3 -B battery_side.py              推す形で全部の場面（135 通り、数秒）。外れがあれば終了コード 1
    python3 -B battery_side.py 名前=値 …    値を 1 つ以上替えて全部の場面。名前は下の NOM
        one=1       HOLD_n と FREE の MOSFET が、一番下の MOSFET（RESET_n）を共用する形（前の下書き）
        cut=setc    その線のコンデンサ 1 個が開いた形（ゲートの RC は setc・rel2・done・rel3・done2、VBK への 1 nF は hold_n・free1_n・free2_n）
        fold=free   closed.py の直し C（POR が H の間、FREE でなければ HOLD_n を引く MOSFET 3 個）を付け、中身が FREE のとき（ゲート 2 本が L）
        cl=1e-15    3 本の線に 1 nF を付けない形      to=0   1 nF を VOUT でなく GND へ付けた形      cg=1e-8   ゲートの RC を 0.1 ms にした形
    python3 -B battery_side.py half         直し C を付け、途中の形（Q1 = Q2）や HOLD のまま主電源が切れて戻ると、HOLD になるか
    python3 -B battery_side.py old          B15 が無く、HOLD_n に 100 nF を付けた前の形で、電池の抜き差しだけ（42 通り）

見るのは、B12（SN74HC132N の NAND 4 個で作るラッチ 2 組。HOLD: Q1 = 0・Q2 = 1、FREE: Q1 = 1・Q2 = 0）が、電源の切替・電池の抜き差し・電池の低下で化けないか。
ラッチは電気の模型にせず、電源と 3 本の線の波形から「ありうる中身の集まり」を追う。
  - 電源が 2.0 V（SN74HC132 の下限）を切ったら、中身は何でもありうる。
  - 線が VT− の最小と VT+ の最大の間にある間は、L と H の両方を試す（SCLS034H の 5 頁、2・4.5・6 V の値を結ぶ）。
主電源の側の信号（SETC・REL2・DONE・REL3・DONE2）は、主電源が 4.5 V を切った瞬間から VCC と同じ H、4.5 V に届いた後も 5 ms は H と置く（一番悪い側）。FREE2_n を引く道にある Q1 のゲートも、いつも H と置く（一番悪い側）。
"""
import itertools, subprocess, sys, tempfile
from pathlib import Path
import numpy as np

HOLD, FREE = (0, 1), (1, 0); ANY = frozenset(itertools.product((0, 1), repeat=2)); LINES = ("hold_n", "free1_n", "free2_n"); SIG = "setc", "rel2", "done", "rel3", "done2"
NOM = dict(trip=2.32, hys=.08, slow=1, vth=1.8, vr=4.65, td=80e-6, leak=1e-6, load=10e-6, c=1e-6, sw=.03, old=0, one=0, cl=1e-9, to='vout', stray=30e-12, cg=4.7e-7, pull=1e5, cut='', fold='')


def pwl(p): return "PWL(" + " ".join(f"{t:.9g} {v:.6g}" for t, v in p) + ")"
def at(p, t): return float(np.interp(t, *zip(*p)))
def steps(on, end, e=1e-6):
    """on = 1 になる区間の一覧 → 0/1 の PWL"""
    p = [(0, float(any(a <= 0 < b for a, b in on)))]
    for a, b in sorted(on):
        if a > 0: p += [(a, 0.), (a + e, 1.)]
        if b < end: p += [(b, 1.), (b + e, 0.)]
    return p + [(p[-1][0] + 1, p[-1][1])]                                       # 点が 1 つだけの PWL は ngspice が読み違える


def above(p, v, end):
    """PWL が v より上にある区間"""
    t = np.unique(np.concatenate([[x[0] for x in p], np.linspace(0, end, 200001)])); y = np.interp(t, *zip(*p)) > v; d = np.flatnonzero(np.diff(y.astype(int))); e = [0., *t[d + 1], end]
    return [(a, b) for a, b in zip(e, e[1:]) if at(p, (a + b) / 2) > v]


def net(vcc, bat, end, want, **k):
    """vcc・bat は PWL の点。bat は電池の電圧と、つながっている区間の一覧。want は、主電源が正しい間に出す合図 {名前: 区間}"""
    k = {**NOM, **k}; vb, on = bat
    rst = [(a + .14, b + k["td"]) if a > 0 else (0, b + k["td"]) for a, b in above(vcc, k["vr"], end) if a == 0 or b - a > .14]
    good = [(a + .005 if a else 0, b) for a, b in above(vcc, 4.5, end)]; hold = "Cold hold_n 0 100n" if k["old"] else ""
    sig = lambda n: f"V{n}g {n}g 0 {pwl(steps(good, end))}\nV{n}w {n}w 0 {pwl(steps(want.get(n, []), end))}\nB{n} {n} 0 V=V(vcc)*(1-V({n}g)*(1-V({n}w)))\n"
    fet = lambda i, d, g, s: f"M{i} {d} {g} {s} {s} NM\nCd{i} {d} {s} 20p\nCg{i} {d} {g} 5p\n"
    gate = lambda n: f"R{n} {n} g_{n} 10k\nC{n} g_{n} 0 {1e-12 if n == k['cut'] else k['cg']}\n"
    gq = "vout" if k["fold"] == "half" else "0"
    por = f"""Vpok pok 0 {pwl(steps([(a + .04 if a else 0, b + .001) for a, b in rst if b > a + .04], end))}
Bpor por 0 V=V(vcc)*(1-V(pok))
{fet(9, 'hold_n', gq, 'pors')}{fet(10, 'hold_n', gq, 'pors')}{fet(11, 'pors', 'por', '0')}""" if k["fold"] else ""
    det = "" if k["old"] else f"""Bs cmp 0 V=0.5+0.5*tanh((V(vout)-{k['trip']}-{k['hys']}*(1-V(seen)))/1m)
Rs cmp seen {130e-6 * k['slow'] / .693 / 1e-9:.6g}
Cs seen 0 1n
Bod hold_n 0 I=V(hold_n)*(1e-9+(0.5-0.5*tanh((V(seen)-0.5)/0.02))*(0.5+0.5*tanh((V(vout)-1)/0.02))/800)
"""
    return f"""* B12 の電池の側
Vcc vcc 0 {pwl(vcc)}
Vb cell 0 {pwl(vb)}
Von on 0 {pwl(steps(on, end))}
Bc cell b1 I=V(cell,b1)*(V(on)>0.5 ? 10 : 1e-9)
R10 b1 b2 220
D25 b2 vbatt D4148
Cv vbatt 0 1n
* MAX691A: VCC がリセットのしきい値か VBATT より上なら VCC、ほかは VBATT。どちらも寄生ダイオードつき
Bsel sel 0 V=0.5+0.5*tanh((max(V(vcc)-{k['vr']},V(vcc)-V(vbatt)-{k['sw']}*(1-2*V(s2))))/2m)
Rsel sel s2 1k
Csel s2 0 1n
Bv1 vcc vout I=V(vcc,vout)*V(s2)/1.2
Bv2 vbatt vout I=V(vbatt,vout)*(1-V(s2))/30
Dv1 vcc vout DB
Dv2 vbatt vout DB
Cout vout 0 {k['c']}
Iq vout 0 DC 0
Bq vout 0 I={k['load']}*min(1,max(0,V(vout)))
Vr en 0 {pwl(steps(rst, end))}
* RESET_n: 出すとき VOUT − 0.5 V。電池が 2 V 未満で VCC も 1 V 未満なら保証が無いので、VOUT と同じ H と置く
Bbad bad 0 V=(0.5-0.5*tanh((V(vcc)-1)/0.02))*(0.5-0.5*tanh((V(vbatt)-2)/0.02))
Brst rst 0 V=V(bad)*V(vout)+(1-V(bad))*V(en)*max(0,V(vout)-0.5)
{''.join(sig(n) + gate(n) for n in SIG)}
R1 vout hold_n {k['pull']}
R2 vout free1_n {k['pull']}
R3 vout free2_n {k['pull']}
{hold}
{''.join(f'Cl{n} {n} {k['to']} {1e-15 if n == k['cut'] else k['cl']}{chr(10)}Cs{n} {n} 0 {k['stray']}{chr(10)}Bl{n} {n} 0 I={k["leak"]}*min(1,max(0,V({n})))*{1 if n == "free1_n" else 2}{chr(10)}' for n in LINES)}
{fet(1, 'hold_n', 'g_setc', 'bot' if k['one'] else 'both')}{fet(2, 'free1_n', 'g_rel2', 'm1')}{fet(3, 'm1', 'g_done', 'bot')}{fet(4, 'free2_n', 'g_rel3', 'm2')}{fet(5, 'm2', 'g_done2', 'm3')}{fet(8, 'm3', 'vout', 'bot')}{fet(6, 'bot', 'rst', '0')}{'' if k['one'] else fet(7, 'both', 'rst', '0')}
{por}{det}
.model NM NMOS(LEVEL=1 VTO={k['vth']} KP=0.1 LAMBDA=0.01)
.model D4148 D(IS=2.5n N=1.75 RS=0.6)
.model DB D(IS=1e-12 N=1 RS=1)
.options reltol=1e-3 abstol=1e-10 method=gear rshunt=1e12
""", end


def sim(text, end, step):
    with tempfile.TemporaryDirectory() as d:
        o = Path(d) / "o"; (Path(d) / "a.cir").write_text(text + f".control\nset wr_singlescale\ntran {step} {end} 0 {step * 5}\nwrdata {o} v(vcc) v(vout) v(vbatt) {' '.join(f'v({n})' for n in LINES)}\nquit\n.endc\n.end\n", encoding="utf-8")
        r = subprocess.run(["ngspice", "-b", "a.cir"], cwd=d, capture_output=True, text=True, timeout=300)
        assert Path(f"{o}.data").exists() or o.exists(), r.stdout[-600:] + r.stderr[-900:]
        x = np.loadtxt(f"{o}.data" if Path(f"{o}.data").exists() else o); assert x[-1, 0] > .999 * end, (x[-1, 0], r.stderr[-600:]); return x


def track(x, start):
    """波形から、FF 2 個のありうる中身を追う。戻り値は（終わりの集まり, VOUT の最小, 2 V を切ったか）"""
    s, v = {start}, x[:, 2]; lo, hi = np.interp(v, (2, 4.5, 6), (.3, .9, 1.2)), np.interp(v, (2, 4.5, 6), (1.5, 3.15, 4.2)); y = x[:, 4:7]; lv = np.where(y < lo[:, None], 0, np.where(y > hi[:, None], 1, 2)); low = v < 2; last = None
    for l, z in zip(map(tuple, lv), low):
        if (l, z) == last: continue
        last = l, z
        if z: s = set(ANY); continue
        s = {(1 if a == 0 else 0 if h == 0 else q[0], 1 if h == 0 else 0 if b == 0 else q[1]) for q in s for h, a, b in itertools.product(*((0, 1) if i == 2 else (i,) for i in l))}
    return s, v.min(), bool(low.any())


WEAK, FULL = [(0, 3.2), (1e3, 3.2)], [(0, 4.35), (1e3, 4.35)]; ON = lambda e: [(0, 2 * e)]
def case(name, vcc, bat, end, want, starts, ok, step=None, **k):
    """starts: 始めの中身 → 期待する終わりの中身。ok は 2 V を切ってよいか"""
    t, e = net(vcc, bat, end, want, **k); x = sim(t, e, step or end / 4000); out = []
    for s, w in starts.items():
        g, vm, low = track(x, s); out.append(g == {w} and (ok or not low))
    return name, all(out), vm, [sorted(track(x, s)[0]) for s in starts], x


KEEP = {HOLD: HOLD, FREE: FREE}; TOHOLD = {s: HOLD for s in ANY}
CORNER = [dict(sw=.3, vth=.5, trip=2.262, hys=.023, slow=3, td=2.4e-4, vr=4.5, load=40e-6), dict(vth=3.0, trip=2.378, hys=.139, slow=3, td=2.4e-4, vr=4.75, load=40e-6), dict(vth=.5, trip=2.378, hys=.139, slow=.3, vr=4.5, load=1e-6, leak=0)]
def halves():
    """直し C。どの中身から始めても、主電源が戻った後は HOLD。ゲートは H のまま（FREE でない間はどちらかが H）と置く。"""
    for (i, c), (n, b), f in itertools.product(enumerate(CORNER), (("3.2 V", WEAK), ("4.35 V", FULL)), (.2e-3, 1e-3, 1e-2, .1)):
        a = .02; g = a + f + .02; e = g + f + .2; yield f"途中の形で主電源の断と復帰 {f * 1e3:g} ms、電池 {n}、組 {i}", [(0, 5), (a, 5), (a + f, 0), (g, 0), (g + f, 5), (e, 5)], (b, ON(1e3)), e, {}, {s: HOLD for s in ((1, 1), (0, 0), HOLD)}, False, {**c, "fold": "half"}


def scenes(old=0):
    if not old:
        for (i, c), (n, b) in itertools.product(enumerate(CORNER), (("3.2 V", WEAK), ("4.35 V", FULL))):
            for f in (.2e-3, 1e-3, 1e-2, .1):                                 # 主電源を f 秒で 5 → 0 V、少し置いて 0 → 5 V
                a = .02; g = a + f + .02; e = g + f + .2
                yield f"主電源の断と復帰 {f * 1e3:g} ms、電池 {n}、組 {i}", [(0, 5), (a, 5), (a + f, 0), (g, 0), (g + f, 5), (e, 5)], (b, ON(1e3)), e, {}, KEEP, False, c
            for d in (4.6, 4.2, 3.4, 2.6, 1.5):                               # 浅い落ち込み
                yield f"主電源が {d} V まで落ちて戻る、電池 {n}、組 {i}", [(0, 5), (.02, 5), (.021, d), (.03, d), (.031, 5), (.25, 5)], (b, ON(1e3)), .25, {}, KEEP, False, c
        for (i, c), v in itertools.product(enumerate(CORNER), (4.8, 5.25)):
            yield f"WRITE の位置で HOLD へ、{v} V、組 {i}", [(0, v), (1, v)], (FULL, ON(1)), .05, {"setc": [(.01, .05)]}, TOHOLD, False, c
            ends = {"done": [(.005, .05)], "done2": [(.005, .05)]}; one, two = {"rel2": [(.015, .0306)]}, {"rel3": [(.01, .04)]}
            yield f"解除の合図 2 つで FREE へ、{v} V、組 {i}", [(0, v), (1, v)], (FULL, ON(1)), .05, {**ends, **one, **two}, {HOLD: FREE, FREE: FREE}, False, c
            yield f"1 の道の合図だけでは FREE にならない、{v} V、組 {i}", [(0, v), (1, v)], (FULL, ON(1)), .05, {**ends, **one}, {HOLD: (1, 1), FREE: FREE}, False, c
            yield f"解除の合図だけ（256 語の印なし）、{v} V、組 {i}", [(0, v), (1, v)], (FULL, ON(1)), .05, {**one, **two}, KEEP, False, c
            yield f"電池なしで主電源の断と復帰、{v} V、組 {i}", [(0, v), (.02, v), (.03, 0), (3, 0), (3.05, v), (3.3, v)], (WEAK, []), 3.3, {}, TOHOLD, True, c
            yield f"電池が切れた後、ゆっくり（1 秒）主電源が入る、{v} V、組 {i}", [(0, 0), (.1, 0), (1.1, v), (1.4, v)], (WEAK, []), 1.4, {}, TOHOLD, True, c
        for i, c in enumerate(CORNER):
            yield f"主電源なしで電池が 3.2 → 0 V へ下がり、主電源が入る、組 {i}", [(0, 0), (3.2, 0), (3.25, 5), (3.5, 5)], ([(0, 3.2), (3, 0), (9, 0)], ON(9)), 3.5, {}, TOHOLD, True, c
    for i, c in enumerate(CORNER):                                              # 主電源なしで、電池を gap 秒だけ外して戻す。長いと 2 V を切るので HOLD、短いとそのまま
        for gap in (1e-3, 5e-3, 1e-2, 2e-2, 3e-2, .05, .1, .15, .2, .3, .5, 1, 3, 10):
            e = .01 + gap + .1; yield f"主電源なしで電池を {gap * 1e3:g} ms 外して戻す、組 {i}", [(0, 0), (99, 0)], (WEAK, [(0, .01), (.01 + gap, 99)]), e, {}, None, True, {**c, "old": old}


def main():
    old = "old" in sys.argv; over = {a: (b if a in ("to", "cut", "fold") else float(b)) for a, b in (x.split("=") for x in sys.argv[1:] if "=" in x)}; bad = safe = 0; low = {}; n = 0
    from concurrent.futures import ThreadPoolExecutor
    def one(a):
        name, vcc, bat, end, want, starts, ok, c = a; t, e = net(vcc, bat, end, want, **{**c, **over}); x = sim(t, e, end / 4000); r = {s: track(x, s) for s in (starts or {HOLD: 0, FREE: 0})}; cut = next(iter(r.values()))[2]
        w = starts or (TOHOLD if cut else KEEP); return name, all(r[s][0] == {w[s]} for s in r) and (ok or not cut) or (2 if all(r[s][0] <= {w[s], HOLD} for s in r) and not cut else 0), next(iter(r.values()))[1], cut, {s: sorted(q[0]) for s, q in r.items()}
    with ThreadPoolExecutor(4) as ex:
        for name, good, vm, cut, got in ex.map(one, halves() if "half" in sys.argv else scenes(old)):
            n += 1; bad += not good; safe += good == 2; g = name.split("、組")[0]; low[g] = min(vm, low.get(g, 9))
            if good != 1 or "-v" in sys.argv: print({0: "**外れ**", 1: "合", 2: "安全側（FREE が HOLD に落ちうる。照合のやり直しが要る）:"}[int(good)], name, f"VOUT の最小 {vm:.2f} V", "2 V を切った" if cut else "", got if not good else "", flush=True)
    print(f"{n} 件、外れ {bad}、安全側に落ちたもの {safe}"); print("2 V を切らないはずの場面の VOUT の最小:", f"{min(v for g, v in low.items() if '電池 3.2 V' in g):.2f} V" if not old and "half" not in sys.argv else "—"); return bad


if __name__ == "__main__": sys.exit(bool(main()))
