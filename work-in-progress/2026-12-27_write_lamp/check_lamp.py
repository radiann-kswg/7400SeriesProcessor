"""書込み中の灯を延ばす回路（74HC14 1 個の 2 回路と RC）を ngspice で動かす（机上。審査待ち・未採用。README を参照）。

    python3 -B check_lamp.py            部品の値の端の組と、書込みの長さごとの灯の時間。続けて、部品 1 個の断線・短絡と足 1 本の開放の表

74HC14 は、閾値を持つスイッチで置いた簡単な模型。閾値は TI SN74HC14（SCLS085L）の 4.5 V と 6 V の最小・最大を電源の電圧で比例させた値（VT+ 1.55/4.5〜4.2/6、VT- 0.9/4.5〜2.45/4.5）。
ダイオードは 1N4148 の普通の定数。コンデンサはフィルム（許容差 10 %）とみて、温度・電圧・年月の分として、さらに 10 %（置いた数）を重ねる。入力の漏れは最大の 1 µA（資料の全温度の値）を、悪い向きに流す。
"""
import re, subprocess, sys, tempfile
from itertools import product
from pathlib import Path

UP, DOWN = (1.55 / 4.5, 4.2 / 6), (.9 / 4.5, 2.45 / 4.5)                # 閾値 / 電源（最小, 最大）
NOM = dict(vcc=5., rs=22e3, rd=330., rt=820e3, c=3.3e-6, rp=10e3, rl=1e3, up=.53, dn=.33, leak=0.)
#   部品 : LOCK -Rs- 1A(1)  1Y(2)=LX -Rt- LC、LC -D-Rd- LX、LC -Ct- GND、LC -Rp- 2A(3)  2Y(4) -Rl- D18 - GND
BREAK = [(n, k) for n in ("rs", "rd", "rt", "rp", "rl") for k in ("断線", "短絡")] + [("d", "断線"), ("d", "短絡"), ("ct", "断線"), ("ct", "短絡"), ("led", "断線"), ("led", "短絡")] + \
        [(f"p{p}", x) for p in (1, 3) for x in ("開放 L", "開放 H")] + [("p2", "開放"), ("p4", "開放"), ("p2", "L 固着"), ("p2", "H 固着"), ("p4", "L 固着"), ("p4", "H 固着")]


def deck(v, lock, stop, bad=None):
    """lock = [(始め, 終わり), …] 秒。H の間が書込み中"""
    n, k = bad or ("", ""); r = lambda name, val: 1e12 if (n, k) == (name, "断線") else 1e-3 if (n, k) == (name, "短絡") else val
    w = " ".join(f"{a:.7f} 0 {a + 1e-6:.7f} {v['vcc']} {b:.7f} {v['vcc']} {b + 1e-6:.7f} 0" for a, b in lock)
    out = lambda p, inp, y: {f"p{p} L 固着": f"R{y}x {y} 0 50\n", f"p{p} H 固着": f"R{y}x {y} vcc 50\n", f"p{p} 開放": f"R{y}x {y} 0 1e12\n"}.get(f"{n} {k}") or \
        f"S{y}n {y} 0 {inp} 0 inv{'' if v['up'] > v['dn'] else 'x'} OFF\nS{y}p vcc {y} {inp} 0 invp ON\n"
    vt, vh = v["vcc"] * (v["up"] + v["dn"]) / 2, v["vcc"] * (v["up"] - v["dn"]) / 2
    pin = lambda p, net: {f"p{p} 開放 L": "0", f"p{p} 開放 H": "vcc"}.get(f"{n} {k}", net)
    return f"""lamp
Vcc vcc 0 {v['vcc']}
Vl lock 0 PWL(0 0 {w})
Rs lock a1 {r('rs', v['rs'])}
{'Ra1 a1 0 1e7' if (n, k) == ('rs', '断線') else ''}
{out(2, pin(1, 'a1'), 'lx')}Rt lx lc {r('rt', v['rt'])}
Rd lx dk {r('rd', v['rd'])}
{'' if (n, k) == ('d', '断線') else 'Vdx lc dk 0' if (n, k) == ('d', '短絡') else 'D1 lc dk dm'}
C1 lc ct {v['c']} IC=0
Rct ct 0 {1e12 if (n, k) == ('ct', '断線') else 1e-3}
{'Rcs lc 0 1e-3' if (n, k) == ('ct', '短絡') else ''}
Cs lc 0 20p
Rp lc a2 {r('rp', v['rp'])}
Il {'a2 0' if v['leak'] > 0 else '0 a2'} {abs(v['leak'])}
Ca a2 0 10p
{out(4, pin(3, 'a2'), 'ly')}Rl ly la {r('rl', v['rl'])}
{'' if (n, k) == ('led', '断線') else 'Rled la 0 1e-3' if (n, k) == ('led', '短絡') else 'Dl la li dl'}
Vm li 0 0
Rli la 0 1e9
.model dm D(IS=4.35n N=1.906 RS=0.65 CJO=0.7p TT=3.5n)
.model dl D(IS=1e-18 N=2 RS=10)
.model inv SW(VT={vt} VH={vh} RON=50 ROFF=1e9)
.model invp SW(VT={vt} VH={vh} RON=1e9 ROFF=50)
.option method=gear
.tran 0.2m {stop} 0 {'0.2m' if stop < 2 else '1m'} uic
.control
run
wrdata OUT i(Vm) v(lc)
.endc
.end
"""


def run(v, lock, stop, bad=None):
    with tempfile.TemporaryDirectory() as d:
        f = Path(d, "a.cir"); o = Path(d, "o"); f.write_text(deck(v, lock, stop, bad).replace("OUT", str(o))); p = subprocess.run(["ngspice", "-b", f], capture_output=True, text=True, timeout=300)
        got = [q for q in (o, Path(f"{o}.data")) if q.exists()]; assert got, p.stdout[-2000:] + p.stderr[-2000:]
        rows = [[float(x) for x in l.split()] for l in got[0].read_text().splitlines()]
    t = [r[0] for r in rows]; return t, [r[1] for r in rows]


def lit(t, i, a=0.):
    """灯（1 mA 以上）がついている区間"""
    out, on = [], None
    for x, y in zip(t, i):
        if y > 1e-3 and on is None: on = x
        if y <= 1e-3 and on is not None: out.append((on, x)); on = None
    if on is not None: out.append((on, None))
    return [z for z in out if z[1] is None or z[1] > a]


LO = dict(NOM, vcc=5.25, rt=820e3 * .99, c=3.3e-6 * .9 * .9, up=UP[0], dn=DOWN[0], leak=-1e-6)
HI = dict(NOM, vcc=4.75, rt=820e3 * 1.01, c=3.3e-6 * 1.1 * 1.1, up=UP[1], dn=DOWN[1], leak=1e-6, rd=330 * 1.01)
W, T0 = (6.7e-3, 32.6e-3, 118.1e-3, 2.), 10.       # 書込みの長さ（SRAM の案の最短・最長、EEPROM の案の最長、長引いた場合）


def see(v, w, bad=None):
    """(待っている間についているか, 点くまで, 終わってから消えるまで〔None は消えない〕, 途中で消えたか, LOCK の電流の最大)"""
    t, i = run(v, [(T0, T0 + w)], T0 + w + 8, bad); z = lit(t, i, T0); before = any(a < T0 for a, _ in z)
    return before, z[0][0] - T0 if z else None, (z[-1][1] and z[-1][1] - T0 - w) if z else 0, len(z) != 1


def word(o):
    before, on, off, cut = o
    if on is None: return "点かない"
    if before: return "待っている間も点いたまま"
    return ("途中で切れる、" if cut else "") + ("消えない" if off is None else f"{off:.2f} 秒で消える" if off > .5 else f"**延びない（{off * 1e3:.0f} ms）**")


if __name__ == "__main__":
    print("## 灯の時間\n\n|組|書込み|始まってから点くまで|終わってから消えるまで|\n|---|---|---:|---:|")
    for name, v in (("普通", NOM), ("いちばん短い組", LO), ("いちばん長い組", HI), ("放電がいちばん遅い組", dict(HI, dn=DOWN[0]))):
        for w in W:
            b, on, off, cut = see(v, w); assert not b and not cut and off > .5, (name, w, b, on, off, cut); print(f"|{name}|{w * 1e3:.1f} ms|{on * 1e3:.2f} ms|{off:.2f} 秒|", flush=True)
    print("\n## 部品 1 個の断線・短絡と、足 1 本の故障（普通の値。書込み 32.6 ms と 2 秒）\n\n|故障|32.6 ms|2 秒|\n|---|---|---|")
    for bad in BREAK:
        a, b = (see(NOM, w, bad) for w in (W[1], W[3])); print(f"|{bad[0]} {bad[1]}|{word(a)}|{word(b)}|", flush=True)
