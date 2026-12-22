"""nixie_iso の境界、論理、電流と電圧の余裕を card.json の配線から確かめる。計算だけで、通電はしない。
部品の値は DESIGN.md 3 章の表。高圧試験の代わりにはならない。"""
import copy, itertools, json, math, re
from pathlib import Path
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
load = lambda p: json.loads(p.read_text(encoding="utf-8"))
C, K141 = load(HERE / "card.json"), load(ROOT / "hw/cards/nixie_141/card.json")
SCAN, OLD = (load(HERE.parent / f"2026-12-22_panel/cards/{n}/card.json") for n in ("nixie_scan", "nixie_anode"))
fails = []
def ok(name, cond, text=""):
    print(("合格 " if cond else "不合格 ") + name + (": " + text if text else ""))
    if not cond: fails.append(name)
conns = lambda d: {c["ref"]: c.get("signals", []) for c in [d["connector"], *d["extra_connectors"]]}
part = lambda d: {c["ref"]: c for c in d["components"]}
def val(ref):
    m = re.match(r"([\d.]+)([ku]?)", part(C)[ref]["value"]); return float(m[1]) * {"": 1, "k": 1e3, "u": 1e-6}[m[2]]

# ---- 1. 境界 ----
CROSS = {"LTV-851": ({"1", "2"}, {"3", "4"}), "ISO-DCDC": ({"1", "2"}, {"3", "4"})}
def islands(d):
    """部品と接続口を導体とみなしてつなぎ、GND から届くネットを返す。フォトカプラと絶縁電源だけ左右に分ける。"""
    groups = []
    for c in d["components"]:
        for side in CROSS.get(c.get("part"), (set(c["pins"]),)): groups.append({n for p, n in c["pins"].items() if p in side and n != "NC"})
    groups += [set(s) - {"NC"} for s in conns(d).values()]
    seen, grow = {"GND", "VCC"}, True
    while grow:
        grow = False
        for g in groups:
            if g & seen and not g <= seen: seen |= g; grow = True
    return seen, {n for g in groups for n in g} - seen
SEC = {"GNDS", "HV", "V5S", "V12S", "DPK", "K0", "TA1", "BCDS0"}
pri, sec = islands(C)
ok("一次側と二次側がつながっていない", SEC <= sec and not pri & sec, f"一次側 {len(pri)} ネット、二次側 {len(sec)} ネット")
bad = 0
for ref, pin in [(c["ref"], p) for c in C["components"] for p, n in c["pins"].items() if n in sec]:
    m = copy.deepcopy(C); part(m)[ref]["pins"][pin] = "GND"; bad += SEC <= islands(m)[1]
ok("二次側のどの端子を GND に誤配線しても見つける", bad == 0, f"見落とし {bad} 件")
ok("前の nixie_anode は同じ検査で落ちる", not {"HV", "DPK", "K0"} <= islands(OLD)[1])
need = {"J1": (SCAN, "J4"), "J5": (SCAN, "J3")}
ok("走査回路との接続口が同番", all(conns(C)[a] == conns(d)[b] for a, (d, b) in need.items()))
ren = dict(BCDS0="BCD0", BCDS1="BCD1", BCDS2="BCD2", BCDS3="BCD3", GNDS="GND", V5S="VCC")
ok("nixie_141 との接続口が同番", [ren[s] for s in conns(C)["J3"]] == conns(K141)["J1"] and conns(C)["J2"] == conns(K141)["J2"])

# ---- 2. 論理（実際の配線をたどる） ----
P = {r: c["pins"] for r, c in part(C).items()}
INV = [((2, 18), (4, 16), (6, 14), (8, 12)), ((11, 9), (13, 7), (15, 5), (17, 3))]
def run(an, bcd, dp, vcc=1, v5s=1, j1=1, j5=1):
    """点いている（桁, 数字か None, 小数点）を返す。入力の開放は抵抗があれば L、無ければ H。"""
    v = {f"AN{i+1}": int(an >> i & 1) if j1 else 0 for i in range(8)} | {"DP_LED": dp if j1 else 0, "GND": 0, "VCC": 1}
    v |= {f"BCD{b}": bcd >> b & 1 if j5 else 1 for b in range(4)}
    vcc = vcc and j5                                        # 一次側の 5 V は J5 から来る
    sec_ok = 0 if (v5s and vcc) else 1                      # U14 が引かなければ R40 で H
    lit = set()                                             # L で吸い込まれている LK
    for u in ("U20", "U21"):
        for g, bank in zip((1, 19), INV):
            assert P[u][str(g)] == "SEC_OK_n"
            for a, y in bank:
                if vcc and not sec_ok and v[P[u][str(a)]]: lit.add(P[u][str(y)])
    on = {u: P[u]["2"] in lit and P[u]["1"].startswith("LA") for u in P if part(C)[u].get("part") == "LTV-851" and u != "U14"}
    col = {P[u]["4"]: 0 if on[u] else 1 for u in ("U10", "U11", "U12", "U13")}
    inv = {P["U15"][str(y)]: 1 - col[P["U15"][str(a)]] for a, y in ((1, 2), (3, 4), (5, 6), (9, 8))}
    j3, j2, u1 = conns(C)["J3"], conns(C)["J2"], part(K141)["U1"]["pins"]
    b = {conns(K141)["J1"][i]: inv.get(s) for i, s in enumerate(j3)}
    code = b[u1["3"]] + 2 * b[u1["6"]] + 4 * b[u1["7"]] + 8 * b[u1["4"]]
    out = dict(zip(range(10), (16, 15, 8, 9, 13, 14, 11, 10, 1, 2)))
    k = j2[conns(K141)["J2"].index(u1[str(out[code])])] if v5s and code < 10 else None
    res = set()
    for i in range(1, 9):
        if on[f"U{i}"] and P[f"U{i}"]["4"] == "HV":
            assert P[f"R{10+i}"] == {"1": P[f"U{i}"]["3"], "2": f"TA{i}"}
            pins = conns(C)[f"J{10+i}"]; d = {n: (10 - n if n else 0) for n in range(10)}   # 管の端子 2 が 0、3〜11 が 9〜1
            digit = None if k is None else next(n for n in range(10) if pins[1 if n == 0 else 11 - n] == k)
            res.add((pins.index(f"TA{i}") == 0 and i, digit, on["U9"] and pins[11] == P["R19"]["1"]))
    return res
n = 0
for i, bcd, dp in itertools.product(range(8), range(16), (0, 1)):
    n += run(1 << i, bcd, dp) == {(i + 1, bcd if bcd < 10 else None, bool(dp))}
ok("8 桁 × 値 16 通り × 小数点", n == 256, f"{n}/256。10〜15 は数字が点かない")
ok("消灯", not run(0, 5, 1))
ok("二次側の 5 V が無いと全桁消灯", not run(255, 3, 1, v5s=0)); ok("J1 が抜けると全桁消灯", not run(255, 3, 1, j1=0)); ok("J5 が抜けると全桁消灯", not run(255, 3, 1, j5=0))

# ---- 3. 電流 ----
T = .05; lo5, hi5 = 4.75, 5.25; VF, VFl = 1.4, 1.0
# LED を引く IC。型番を替えたら card.json の device とここを直して、もう一度回す。値は資料の文字で、頁の目視は未了。(L のとき流せる電流 A, そのときの VOL V, IIL A)
DRIVER = {"SN74ACT240N": (.024, .44, 1e-6), "SN74ABT240AN": (.064, .55, 1e-6), "SN74LS240N": (.024, .5, .2e-3), "MC74F240N": (.064, .55, 1e-3)}
SINK = {f"R{n}": DRIVER[part(C)[u]["device"]] for u, rs in (("U20", range(21, 29)), ("U21", (29, 41, 42, 43, 44))) for n in rs}
led = lambda r: ((lo5 - VF - SINK[r][1]) / (val(r) * (1 + T)), (hi5 - VFl) / (val(r) * (1 - T)))
IIL = max(DRIVER[part(C)[u]["device"]][2] for u in ("U20", "U21"))
ok("LED を引く電流", all(led(r)[1] <= SINK[r][0] for r in SINK), "、".join(f"{part(C)[u]['device']} 最大 {max(led(r)[1] for r in rs)*1e3:.1f} mA ≤ {DRIVER[part(C)[u]['device']][0]*1e3:.0f} mA" for u, rs in (("U20", ("R21",)), ("U21", ("R29", "R41")))))
CTR, AGE = .40, .5                                          # 40% は 5 mA・5 V の規定。経年で半分は仮定
print("\nLED の電流と、受け側に残る余裕（CTR 40% × 経年の仮定 0.5）")
def coupler(name, i, load, unit=1e3):
    can = i[0] * CTR * AGE
    ok(name, can >= load and i[1] <= .025, f"LED {i[0]*unit:.1f}〜{i[1]*unit:.1f} mA、流せる {can*unit:.2f} mA ≥ 要る {load*unit:.2f} mA")
HVN, VM = 178, 145; HVHI = HVN * 1.03
ia = (HVHI - 135) / (val("R11") * (1 - T))                  # 維持電圧は代表値 145 V、低めに 135 V と置く
print(f"  陽極の電流: 公称 {(HVN-VM-2.5-.3)/val('R11')*1e3:.2f} mA、多めに見て {ia*1e3:.2f} mA")
coupler("桁（公称の陽極電流）", led("R21"), (HVN - VM - 2.8) / val("R11"))
# 上側の条件（高圧 +3%、維持 135 V、15 kΩ −5%）でも足りるか。card.json の値は変えずに、組み合わせだけ比べる（2026-12-22_order/isolation_link.py の指摘）
IFMAX = .050 * .8                                           # LTV-851 の IF 絶対最大 50 mA の 80%
def digit(dev, r, ra=None, show=True):
    lim, vol, _ = DRIVER[dev]; ra = ra or val("R11")
    lo, hi = (lo5 - VF - vol) / (r * (1 + T)), (hi5 - VFl) / (r * (1 - T))
    need, nom = (HVHI - 135) / (ra * (1 - T)), (HVN - VM - 2.8) / ra
    why = [t for c, t in ((lo * CTR * AGE < need, f"流せる {lo*CTR*AGE*1e3:.2f} mA < 要る {need*1e3:.2f} mA"), (hi > lim, f"LED 最大 {hi*1e3:.1f} mA > IC の {lim*1e3:.0f} mA"), (hi > IFMAX, f"LED 最大 {hi*1e3:.1f} mA > {IFMAX*1e3:.0f} mA")) if c]
    if show: print(f"  {dev:13} {r:>4} Ω、陽極 {ra/1e3:.0f} kΩ: LED {lo*1e3:.1f}〜{hi*1e3:.1f} mA、流せる {lo*CTR*AGE*1e3:.2f} mA、要る {need*1e3:.2f} mA（公称 {nom*1e3:.2f} mA）→ " + ("足りる" if not why else "不足: " + "、".join(why)))
    return not why
print("  桁の上側の条件での比較（今の値は 1 行め。不足しても管が暗くなるだけで、壊れる向きではない）")
now = digit(part(C)["U20"]["device"], val("R21"))
rng = lambda dev: [r for r in (100, 110, 120, 130, 150, 160, 180, 200, 220) if digit(dev, r, show=False)]
for dev, r, ra in (("SN74ACT240N", 180, None), ("SN74ABT240AN", 150, None), ("SN74ABT240AN", 130, None), ("MC74F240N", 130, None), ("SN74ACT240N", 200, 20e3)): digit(dev, r, ra)
ok("桁: 抵抗だけでは上側の条件を満たせない", not now and not rng("SN74ACT240N") and not rng("SN74LS240N"), f"24 mA 級の 240 では E24 のどの値でも不足。64 mA 級なら {rng('SN74ABT240AN')} Ω で足りる")
coupler("小数点", led("R29"), (HVHI - 135) / ((val("R11") + val("R19")) * (1 - T)))
coupler("BCD", led("R41"), 5.25 / (val("R45") * (1 - T)))
iok = ((lo5 - VF - 2.1) / (val("R53") * (1 + T)) - VF / (val("R54") * (1 - T)), (hi5 - VFl - 1.9) / (val("R53") * (1 - T)))
coupler("点灯の許可", iok, 5.25 / (val("R40") * (1 - T)) + 4 * IIL)
ok("ケーブルが抜けたときの入力", IIL * val("R31") * 1.05 <= .8, f"{IIL*val('R31')*1.05:.2f} V ≤ 0.8 V")
def drv(r): return 2.4 * val("R39") * .95 / (val("R39") * .95 + r * 1.05)
ok("小数点の入力（走査側 R3 を 120 Ω に変えた場合）", drv(120) >= 2.0, f"{drv(120):.2f} V ≥ 2.0 V。今の 1 kΩ では {drv(1000):.2f} V で足りない")
trip = lambda k: 2.495 * (1 + k * .01) * (1 + val("R51") * (1 + k * .01) / val("R52") / (1 - k * .01))
ok("二次側 5 V の監視", trip(-1) > 4.4 and trip(1) < 4.75, f"{trip(-1):.2f}〜{trip(1):.2f} V で切れる。4.75 V は保証しない")
total = led("R21")[1] + led("R29")[1] + 4 * led("R41")[1]
print(f"  一次側 5 V の追加: LED {total*1e3:.0f} mA ＋ 240 が 2 個（型番しだい）")
i5 = .025 + .012 + 4 * 5.25 / val("R45") + iok[1]; ihv = ia * 1.0
# PS1 = THM 3-1212: 設定 ±1%、線路 0.2%、負荷 0.2%、±0.02%/K × 25 K。3 W、電流制限は代表値で 150%、出力の容量は 130 µF まで、過電圧の保護 13.5〜16 V
# 昇圧モジュール（D125、8 桁で 1 台）: 入力 3.7〜15 V、出力 100〜230 V 可変の品を第一候補とする
PS_P, PS_LIM, PS_C = 3.0, 1.5, 130; dps = .01 + .002 + .002 + .02 * 25 / 100
v12 = (12 * (1 - dps), 12 * (1 + dps)); MOD_IN = (3.7, 15.0); ETA = .75
ok("昇圧モジュールの入力の範囲", MOD_IN[0] <= v12[0] and v12[1] <= MOD_IN[1], f"PS1 の出力 {v12[0]:.2f}〜{v12[1]:.2f} V は {MOD_IN[0]}〜{MOD_IN[1]} V の中。PS1 が壊れたときの 16 V は {MOD_IN[1]:.0f} V を超える")
phv = HVHI * (ihv + 2 * HVHI / (2 * val("R1") * (1 - T))) / ETA; pall = v12[1] * i5 + phv
ok("PS1 の電力", pall <= PS_P * .8, f"{pall:.2f} W ≤ 3 W の 80%（昇圧の効率 75% は仮定）。モジュールの入力は最大 {phv/v12[0]*1e3:.0f} mA。二次側 5 V は {i5*1e3:.0f} mA、U16 の損失 {(v12[1]-5)*i5*1e3:.0f} mW")
FUSE = .125; ifault = PS_P * PS_LIM / 12 - i5                # J6 の先のヒューズ T125 mA。IEC 60127-2 の T 型は定格の 2.1 倍で 2 分以内
ok("ヒューズが普段は切れない", phv / v12[0] <= FUSE * .75, f"{phv/v12[0]*1e3:.0f} mA ≤ {FUSE*1e3:.0f} mA の 75%")
ok("昇圧器の異常が続いたらヒューズが切れる", ifault >= 2.1 * FUSE and ifault * 12 <= 5, f"PS1 の制限（代表値 150%）で {ifault*1e3:.0f} mA ＝ 定格の {ifault/FUSE:.2f} 倍。切れるまで D1 が受けるのは最大 {ifault*12:.1f} W ≤ 5 W（リード 75 ℃）")
c12 = sum(val(r) for r in ("C31", "C32")) * 1e6
print(f"  PS1 の出力につく容量: 基板に {c12:.1f} µF。モジュールの入力の容量は {PS_C-c12:.0f} µF まで（現物で測る）")

# ---- 4. 高圧 ----
print("\n高圧側")
VBR = lambda v, t: v * (1 + 10.8e-4 * (t - 25))
HVMAX = VBR(210, 140)
ok("ふだんは D1 が働かない", HVHI <= VBR(190, 0), f"調整 178 V ±3% の上限 {HVHI:.1f} V ≤ 0 ℃ の最小 {VBR(190,0):.1f} V")
ok("フォトカプラの耐圧", HVMAX <= 300 * .8, f"昇圧器の異常時 最大 {HVMAX:.0f} V（接合 140 ℃）≤ 300 V の 80%")
off = lambda hv, vm: max(0, (hv - vm - 60) / (val("R11") * .95))
ok("値 10〜15 のときの 74x141 の出力", off(HVHI, 120) <= 2e-3, f"ふだん {off(HVHI,120)*1e3:.2f} mA ≤ 絶対最大 2 mA。昇圧器の異常が重なると {off(HVMAX,135)*1e3:.1f} mA で超える")
r2 = 2 * val("R1") * 1.05
print("  放電の時間（0.94 MΩ 2 組、片方が切れた場合）: " + "、".join(f"{c} µF なら 60 V まで {r2/2*c*1e-6*math.log(HVMAX/60):.1f} / {r2*c*1e-6*math.log(HVMAX/60):.1f} 秒" for c in (1, 4.7, 10)))
print(f"  60 秒待てば、片方が切れていても 60 V を下回る出力容量の上限 {60/(r2*math.log(HVMAX/60))*1e6:.0f} µF")
print(f"  抵抗 1 本: 放電 {HVMAX/2:.0f} V・{(HVMAX/2)**2/val('R1')*1e3:.0f} mW。陽極 15 kΩ はふだん {ia**2*15e3*1e3:.0f} mW、管の端子が短絡したまま走査が止まると {HVHI**2/val('R11'):.1f} W")
BAND = [(50, .6, .4), (100, .6, .5), (150, .6, .8), (170, 1.25, .8), (250, 1.25, .8), (300, 1.25, .8)]
def gap(v): return next((b2, a6) for top, b2, a6 in BAND if v <= top)
print("\n  隣り合う端子          最大の電位差  外層の銅箔(B2)  端子(A6)  あき（穴の間隔 − 銅箔の径）")
for name, v, pitch, pad in (("U1〜U8 の 3・4 番", HVMAX, 2.54, 1.6), ("U9 の 3・4 番", HVMAX, 2.54, 1.6), ("同上、幅 1.2 mm の長円", HVMAX, 2.54, 1.2), ("J4 の 1・3 番", HVMAX, 5.0, 1.7), ("J2 の隣どうし", 100, 2.54, 1.6), ("J11〜J18 の 1・2 番", HVMAX, None, 0)):
    b2, a6 = gap(v); a = None if pitch is None else pitch - pad
    print(f"  {name}: {v:.0f} V  {b2} mm  {a6} mm  " + ("ソケット未確定" if a is None else f"{a:.2f} mm → " + ("足りる" if a >= b2 else "銅箔には足りない")))
ok("一次側と二次側の間隔（基板の沿面）", 7.62 - 1.6 >= 5.0, f"DIP-4 の列間で銅箔のあき {7.62-1.6:.2f} mm ≥ 強化絶縁の目安 5.0 mm（250 Vrms、汚損度 2、材料群 IIIa、基礎 2.5 mm の 2 倍）。PS1 は資料で 8 mm")
raise SystemExit(bool(fails))
