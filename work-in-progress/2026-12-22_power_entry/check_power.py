"""card.json の値と配線から、しきい値の公差と異常時の動きを計算する。ngspice 42 が要る（Windows では WSL のものを使う）。
部品の模型は資料の規定値から作った簡単なもの。実物の試験の代わりにはならない。"""
import itertools, json, math, re, shutil, subprocess
from pathlib import Path
HERE = Path(__file__).resolve().parent
C = json.loads((HERE / "card.json").read_text(encoding="utf-8"))
PART = {c["ref"]: c for c in C["components"]}
def val(ref):
    m = re.match(r"([\d.]+)([kMunpm]?)", PART[ref]["value"]); return float(m[1]) * {"": 1, "k": 1e3, "M": 1e6, "u": 1e-6, "n": 1e-9, "p": 1e-12, "m": 1e-3}[m[2]]
fails = []
def ok(name, cond, text):
    print(("合格 " if cond else "不合格 ") + name + ": " + text)
    if not cond: fails.append(name)

# ---- 1. しきい値 ----
VREF, DREF = 2.5, 2.5e-3 + 2.5 * 100e-6 * 25 + 2e-3   # 初期値 ±2.5 mV、100 ppm/℃ × 25 ℃、電流の違い 2 mV
VOS, IB = 4e-3, 400e-9                               # LM339A 全温度の最大
def trip(top, bottom, fb, voh, vol, tol):
    """(下降, 上昇) の (最小, 中心, 最大)"""
    res = []
    for vout in (voh, vol):
        def f(vr, os, ib, a, b):
            n, rt, rb = vr + os, val(top) * a, val(bottom) * b
            return n + rt * (n / rb + (n - vout) / val(fb) - ib)
        x = [f(VREF + s * DREF, o * VOS, i * IB, 1 + a * tol, 1 + b * tol) for s, o, i, a, b in itertools.product((-1, 1), (-1, 1), (0, 1), (-1, 1), (-1, 1))]
        res.append((min(x), f(VREF, 0, 0, 1, 1), max(x)))
    return res
show = lambda t: " / ".join(f"{v:.3f}" for v in t)
T1, T01 = 0.01 + 0.0025, 0.001 + 0.000625            # 1% と 0.1% の抵抗、温度分 100 / 25 ppm/℃ × 25 ℃
pf, vl, vr = (trip(a, b, f, 5.13, .2, t) for a, b, f, t in (("R6", "R7", "R8", T1), ("R9", "R10", "R11", T01), ("R12", "R13", "R14", T01)))
print("\n下降と上昇のしきい値 [V]（最小 / 中心 / 最大）、0〜50 ℃")
for n, t in (("断予告（VBULK）", pf), ("左の 5 V", vl), ("右の J10", vr)): print(f"  {n}: 下降 {show(t[0])}、上昇 {show(t[1])}")
LEFT_MIN, J10_MIN = 4.910, 5.010                     # power.md 2 章の 5.130 V、55 mVpp の例での谷
ok("左の監視", vl[0][0] >= 4.75 and vl[1][2] <= LEFT_MIN, f"下降の最小 {vl[0][0]:.3f} ≥ 4.750、上昇の最大 {vl[1][2]:.3f} ≤ 通常の谷 {LEFT_MIN}")
ok("右の監視", vr[0][0] >= 4.85 and vr[1][2] <= 4.95, f"{vr[0][0]:.3f}〜{vr[1][2]:.3f} が目標 4.85〜4.95 の中（通常の谷 {J10_MIN}）")
VIN_MIN = 12 * .95 - 2.2 * .15 - .55                 # アダプタ −5%、2.2 A、線・ヒューズ・スイッチ 150 mΩ、D1 0.55 V
ok("断予告が普段は出ない", pf[1][2] + .15 <= VIN_MIN, f"上昇の最大 {pf[1][2]:.3f} V、入口の最低 {VIN_MIN:.2f} V（変動 0.15 V を引いて比べる）")
P, CB = 5.14 * 3.32 / .88, val("C1") * .8            # 効率 88% は仮定。C1 は −20%
def hold(v0, load=P, esr=.1):
    lo = 5.14 + 2 + load / 7.1 * esr                 # 資料の条件 Vin ≥ Vout + 2 V に ESR の降下を足す
    return CB * (v0**2 - lo**2) / 2 / load
ok("予告から降圧器の下限まで", hold(pf[0][0]) >= 200e-6, f"{hold(pf[0][0])*1e6:.0f} µs（負荷 {P:.1f} W 一定、C1 −20%、ESR 0.1 Ω）。監視の遅れは次の ngspice に含める")
def ov(k, vr_, ir): return vr_ * (1 + val("R24") * (1 + k * T01) / val("R25") / (1 - k * T01)) + ir * val("R24")
lo, hi = ov(-1, 2.483 - .016, 0), ov(1, 2.507 + .016, 4e-6)
ok("過電圧の判定", lo > 5.25 and hi < 7, f"{lo:.3f}〜{hi:.3f} V。5.25 V を超え、74HC の絶対最大 7 V より下")
rt = lambda w: 1 / (1 / val("R3") + (0 if w is None else 1 / (val("R4") + w)))
vo = lambda w: .591 + 1182 / rt(w)
print(f"  出力の設定: 可変抵抗 10k で {vo(1e4):.3f} V、0 で {vo(0):.3f} V、接点が開くと {vo(None):.3f} V、接触 3 Ω のずれ {(vo(0)-vo(3))*1e3:.2f} mV")
ok("出力の設定範囲", vo(1e4) < 5.119 and vo(0) < 5.25 and vo(0) > 5.140, "5.119〜5.140 V に合わせられ、端まで回しても 5.25 V 未満")
W = next(w for w in range(0, 10000) if vo(w) < 5.13)
print(f"  5.130 V のとき可変抵抗は {W} Ω")

# ---- 2. 異常時 ----
MODEL = """
.model DS D(IS=2e-6 N=1.05 RS=0.04 CJO=300p BV=60)
.model DTVS D(IS=1e-14 N=1 RS=0.3 BV=15 IBV=1m)
.model DLED D(IS=1e-18 N=2 RS=5)
.model QN NPN(IS=1e-14 BF=100 VAF=80 RB=10 RC=1 CJE=8p CJC=5p TF=0.4n)
.model QP PNP(IS=1e-14 BF=100 VAF=80 RB=10 RC=1 CJE=8p CJC=5p TF=0.4n)
.subckt OKR en vin gnd out trim
Ren en p5 10k
Bp5 p5 0 V=min(5,max(0,V(vin)))
Bu ut 0 V=V(vin) > (V(u)>0.5 ? 3.4 : 4.2) ? 1 : 0
Ru ut u 1k
Cu u 0 10n
Brun run 0 V=(V(u)>0.5 && V(en)>0.9) ? 1 : 0
Bss 0 ss I=V(run)>0.5 ? (V(ss)<1 ? 1e-6/6e-3 : 0) : -1e-3*max(0,V(ss))
Css ss 0 1u
Rss ss 0 1G
Btop out trim I=V(out,trim)/2000
Bc 0 c I=V(run)>0.5 ? min(1e-3,max(-1e-3,1e-3*(0.591*V(ss)-V(trim)))) : -1e-3*V(c)
Cc c 0 1n
Rc c 0 100Meg
Bout gnd out I=V(run)*min(19,max(0,(min(V(c),V(vin)-0.3)-V(out))/0.005))
Bin vin gnd I=V(run)*min(19,max(0,(min(V(c),V(vin)-0.3)-V(out))/0.005))*max(0,V(out))/(0.88*max(3,V(vin)))
.ends
.subckt CMP inm inp out vcc
Bo out 0 I=max(0,V(out))/80/(1+exp(-(V(inm)-V(inp))/0.5m))*(V(vcc)>2 ? 1 : 0)
Ib1 0 inm 25n
Ib2 0 inp 25n
.ends
.subckt REF25 k a
Bz k a I=max(0,V(k,a)-2.5)/0.3
.ends
.subckt T431 ref a k
Bi k a I=min(0.1,max(0,(V(ref,a)-2.495)*2))*min(1,max(0,(V(k,a)-1.8)/0.2))
Ck k a 50p
Rk k a 100k
Ir ref a 2u
.ends
.subckt SCR k a g
Dg g gi DG
Vg gi k 0
* BT152-600R の資料: IGT 最大 32 mA、点弧 2 µs、VT = 1.06 V + 0.03 Ω
.model DG D(IS=1e-12 N=1.1 RS=5)
Bt t 0 V=(I(Vg)>32m || (V(q)>0.5 && I(Va)>60m)) ? 1 : 0
Rq t q 1k
Cq q 0 2.9n
Va a ai 0
Bs ai k I=V(q)>0.5 ? max(0,V(ai,k)-1.06)/0.03 : 0
.ends
.subckt AND3 a b c y vcc
By y0 0 V=(V(a)>V(vcc)/2 && V(b)>V(vcc)/2 && V(c)>V(vcc)/2) ? V(vcc) : 0
Ry y0 y 60
.ends
"""
def n(x): return "0" if x == "GND" else x.lower()
def netlist(setup, stop, measures, contact=None, wiper=W, closed=True):
    """contact: 開いている J21/J24 の線。"""
    contact = contact or set(); out = ["* power_entry", MODEL]
    for r, c in PART.items():
        p = {k: n(v) for k, v in c["pins"].items()}; k = c.get("kind"); part = c.get("part")
        if r == "RV1": out.append(f"R{r} {p['1']} {p['2']} {wiper+0.1}")
        elif k == "R": out.append(f"R{r} {p['1']} {p['2']} {val(r)}")
        elif k in ("C", "CP"):
            esr = {"C1": .06, "C3": .05}.get(r, .005); out += [f"R{r}e {p['1']} {r}x {esr}", f"C{r} {r}x {p['2']} {val(r)}"]
        elif k == "LED": out.append(f"D{r} {p['2']} {p['1']} DLED")
        elif k == "DIODE": out.append(f"D{r} {p['2']} {p['1']} DTVS")
        elif k == "SW": out.append(f"R{r} {p['1']} {p['2']} 0.03")
        elif part == "FUSE": out += [f"V{r} {p['1']} {r}m 0", f"R{r} {r}m {p['2']} 0.03"]
        elif part == "SCHOTTKY-SUPPLY": out.append(f"D{r} {p['2']} {p['1']} DS")
        elif part == "OKR-T10": out.append(f"X{r} {p['1']} {p['2']} {p['3']} {p['4']} {p['5']} OKR")
        elif part == "LM339":
            for i, (a, b, o) in enumerate(((6, 7, 1), (4, 5, 2), (8, 9, 14), (10, 11, 13))): out.append(f"X{r}{i} {p[str(a)]} {p[str(b)]} {p[str(o)]} {p['3']} CMP")
        elif part == "LM4040-LP": out.append(f"X{r} {p['2']} {p['3']} REF25")
        elif part == "TL431-LP": out.append(f"X{r} {p['1']} {p['2']} {p['3']} T431")   # LP: 1 REF、2 A、3 K（KiCad の TO-92_Inline の穴の番号）
        elif part == "BT152": out.append(f"X{r} {p['1']} {p['2']} {p['3']} SCR")
        elif part in ("NPN-EBC", "PNP-EBC"): out.append(f"Q{r} {p['3']} {p['2']} {p['1']} {'QN' if part[0]=='N' else 'QP'}")
        elif part == "74x11":
            for i, (a, b, c_, y) in enumerate(((1, 2, 13, 12), (3, 4, 5, 6))): out.append(f"X{r}{i} {p[str(a)]} {p[str(b)]} {p[str(c_)]} {p[str(y)]} {p['14']} AND3")
        else: raise SystemExit(f"{r} の模型が無い")
    cut = lambda s, r: 1e9 if s in contact else r
    out += [f"Radp adp vin12 0.1",
        # 右の負荷と J10（0.5 A）、左の負荷。5 V に応じて増える電流として置く
        "Rj10 vcc j10 0.0075", "Bj10 j10 0 I=0.5*min(1,max(0,V(j10))/4)", "Bright vcc 0 I=0.91*min(1,max(0,V(vcc))/4)",
        "Rcr vcc crx 0.05", "Ccr crx 0 282u",
        f"Rj21 vcc left {cut('VCC', .055)}", "Bleft left 0 I=1.91*min(1,max(0,V(left))/4)", "Rcl left clx 0.05", "Ccl clx 0 235u", "Rlb left 0 10k",
        f"Rsl left sense_l {cut('SENSE_L', .05)}", f"Rlp loop 0 {cut('LOOP', .05)}", f"Rsr j10 sense_r {cut('SENSE_R', .05)}", "Rpw pwr 0 47k",
        setup, ".options method=gear reltol=1e-3 abstol=1e-9 vntol=1e-5 itl4=200", f".tran 5u {stop} 0 5u uic", *measures, ".end"]
    return "\n".join(out) + "\n"
def run(name, *a, **k):
    cmd = ["ngspice", "-b"] if shutil.which("ngspice") else ["wsl.exe", "-e", "ngspice", "-b"]
    r = subprocess.run(cmd, input=netlist(*a, **k).encode("ascii", "replace"), capture_output=True, timeout=900)
    text = (r.stdout + r.stderr).decode(errors="replace"); got = {m[1]: float(m[2]) for m in re.finditer(r"^(\w+)\s*=\s*([-+\d.eE]+)", text, re.M)}
    if "simulation(s) aborted" in text or "singular" in text and not got: raise SystemExit(name + "\n" + text[-3000:])
    return got
ON = "Vadp adp 0 PWL(0 0 0.1m 12 1 12)"
end = lambda t, *v: [f".meas tran {x.replace('_','')}end FIND V({x}) AT={t}" for x in v]
print("\n異常時の動き（ngspice）")
g = run("起動", ON, "120m", [*end("119m", "vcc", "j10", "left", "pwr", "vbulk", "pwr_led", "ledok"), ".meas tran i2t INTEG par('i(vf1)*i(vf1)') FROM=0 TO=20m", ".meas tran ipk MAX i(vf1) FROM=0 TO=20m",
     ".meas tran tpwr WHEN V(pwr)=2.5 RISE=1", ".meas tran jat FIND V(j10) WHEN V(pwr)=1 RISE=1", ".meas tran lat FIND V(left) WHEN V(pwr)=1 RISE=1", ".meas tran vmax MAX V(vcc)"])
ok("起動", abs(g["vccend"] - 5.13) < .02 and g["pwrend"] > 4 and g["ledokend"] > 1 and g["jat"] > 4.85 and g["lat"] > 4.75 and g["vmax"] < 5.25,
   f"分岐 {g['vccend']:.3f}、J10 {g['j10end']:.3f}、左 {g['leftend']:.3f} V。PWR は {g['tpwr']*1e3:.1f} ms で H（J10 {g['jat']:.3f}、左 {g['lat']:.3f} V）。突入 {g['ipk']:.0f} A・{g['i2t']:.2f} A²s")
OFF = "Vadp adp0 0 PWL(0 0 0.1m 12 1 12)\nSadp adp0 adp ctl 0 SWM\n.model SWM SW(RON=0.01 ROFF=1e7 VT=0.5 VH=0)\nVctl ctl 0 PWL(0 1 100m 1 100.001m 0)"
g = run("断", OFF, "110m", [".meas tran tp WHEN V(pwr)=1 FALL=1 TD=100m", ".meas tran tj WHEN V(j10)=5.0 FALL=1 TD=100m", ".meas tran tv WHEN V(vbulk)=7.14 FALL=1 TD=100m", ".meas tran tf WHEN V(vbulk)=%.3f FALL=1 TD=100m" % pf[0][1]])
ok("12 V の急な遮断", g["tp"] < g["tj"] and g["tv"] - g["tp"] > 200e-6, f"遮断から {1e6*(g['tp']-.1):.0f} µs で PWR が L（VBULK がしきい値を切ってから {1e6*(g['tp']-g['tf']):.0f} µs）。その {1e6*(g['tv']-g['tp']):.0f} µs 後に VBULK 7.14 V、{1e6*(g['tj']-g['tp']):.0f} µs 後に J10 5.00 V（C1 は公称値）")
g = run("J21 抜け", ON, "200m", [".meas tran vmax MAX V(vcc)", ".meas tran lmax MAX V(left)", ".meas tran pmax MAX V(pwr)"], contact={"VCC", "SENSE_L", "LOOP"})
ok("J21 が抜けたまま通電", g["vmax"] < .5 and g["pmax"] < .5, f"右の 5 V は最大 {g['vmax']:.3f} V。左右とも給電しない")
g = run("左 5 V 線の開放", ON, "300m", [".meas tran pmax MAX V(pwr)", ".meas tran toff WHEN V(vcc)=1 FALL=1", *end("299m", "vcc")], contact={"VCC"})
ok("J21 の 5 V だけ開放", g["pmax"] < .8 and g["vccend"] < .5, f"PWR は L のまま、{g['toff']*1e3:.0f} ms で右も止まり、そのまま（300 ms で {g['vccend']:.3f} V）")
for s, t in (("SENSE_L", "左の監視線"), ("SENSE_R", "右の監視線")):
    g = run(t, ON, "60m", [".meas tran pmax MAX V(pwr)"], contact={s}); ok(t + "の断線", g["pmax"] < .8, f"PWR は L のまま（最大 {g['pmax']:.2f} V）")
g = run("折返しの断線", ON, "60m", [".meas tran vmax MAX V(vcc)"], contact={"LOOP"}); ok("折返しの断線", g["vmax"] < .5, f"給電しない（最大 {g['vmax']:.3f} V）")
FET = ON + "\nLf vbulk fx 0.5u\nSf fx vcc fc 0 SWF\n.model SWF SW(RON=0.02 ROFF=1e8 VT=0.5 VH=0)\nVfc fc 0 PWL(0 0 100m 0 100.001m 1)"
g = run("上側の短絡", FET, "110m", [".meas tran vmax MAX V(vcc) FROM=99m TO=110m", ".meas tran over TRIG V(vcc) VAL=5.6 RISE=1 TD=100m TARG V(vcc) VAL=5.6 FALL=1 TD=100m", ".meas tran i2t INTEG par('i(vf1)*i(vf1)') FROM=100m TO=110m", ".meas tran va FIND i(vf1) AT=109m", ".meas tran vce FIND V(vcc) AT=109m", ".meas tran is MAX i(v.xd2.va) FROM=99m TO=110m", ".meas tran s2 INTEG par('i(v.xd2.va)*i(v.xd2.va)') FROM=100m TO=110m"])
ok("降圧器の上側が短絡", g["vmax"] < 7, f"5 V の山 {g['vmax']:.2f} V（5.6 V を超えるのは {g['over']*1e6:.0f} µs）。10 ms 後 {g['vce']:.2f} V・入口 {g['va']:.0f} A、10 ms の I²t {g['i2t']:.0f} A²s（電流を絞らない電源のとき）。サイリスタは山 {g['is']:.0f} A・{g['s2']:.0f} A²s")
g = run("逆接", "Vadp adp 0 PWL(0 0 0.1m -12 1 -12)", "50m", [".meas tran vb MIN V(vbulk)", ".meas tran i MIN i(vf1)"], )
ok("12 V の逆接", g["vb"] > -.3 and g["i"] > -.02, f"VBULK は最低 {g['vb']:.3f} V、入口の電流 {abs(g['i'])*1e3:.1f} mA")
print("\n不合格 " + (" / ".join(fails) if fails else "なし")); raise SystemExit(bool(fails))
