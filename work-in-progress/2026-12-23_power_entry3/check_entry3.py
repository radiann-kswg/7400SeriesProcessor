"""第 3 案の図（card.json）を ngspice 42 で動かす。

    python -B check_entry3.py           起動・停止・遮断・短絡と、新しく入れた部品の故障（約 1 分）
    python -B check_entry3.py faults    監視の故障 159 件と新しい部品の故障の全部。公称と、部品が悪い側の両方（4 コアで約 8 分）。結果は faults.md

監視の故障の入れ方と合否の決め方は ../2026-12-22_dual_monitor/check_dual.py をそのまま使い、図だけを build_entry3.py のものに替える。
負荷は ../2026-12-22_slot_budget の「仮の枠＋仮の割り当て」（5 V の合計 4.02 A、未承認）。
部品の模型は簡単なもので、実物の試験の代わりにはならない。降圧器の制御の速さ・リップル・内部のコンデンサ・温度は入っていない。
"""
import concurrent.futures as cf, os, re, sys
from pathlib import Path
from runpy import run_path

HERE = Path(__file__).resolve().parent; UP = HERE.parent
SRC = UP / "2026-12-22_dual_monitor/check_dual.py"
code = SRC.read_text(encoding="utf-8"); old = 'run_path(str(HERE / "build_dual.py"))'; assert code.count(old) == 1
D = {"__file__": str(SRC), "__name__": "dual"}
exec(compile(code.replace(old, f"run_path({str(HERE / 'build_entry3.py')!r})"), str(SRC), "exec"), D)
E, sim, both, setr, sub, add, hold, CARD = (D[k] for k in ("E", "sim", "both", "setr", "sub", "add", "hold", "P"))
swap = hold["swap"]; val = E["val"]
sys.path.insert(0, str(UP / "2026-12-22_slot_budget")); import power_recount as R
LOADS = R.nodes("alloc")
NEW = ("U1", "L2", "D6", "C19", "C20", "F2")                          # E の模型に無い部品。下で書く
NEWVAL = {r: val(r) for r in ("L2", "C19", "C20")}
for r in NEW: E["PART"].pop(r)
pin = {r: {k: v.lower() for k, v in CARD[r]["pins"].items()} for r in NEW}
PTN = """
* PTN78020W（SLTS228C 3 頁の代表値）: 停止 5.2 V・開始 5.5 V、停止の端子は開放で 1.5 V・吸い込み 0.25 mA、電流制限 8.5 A。設定は 10 頁の式と同じ抵抗網
.subckt PTN vin en adj out
Bp15 p15 0 V=0.3*min(5,max(0,V(vin)))
Ren en p15 6k
Bu ut 0 V=V(vin) > (V(u)>0.5 ? 5.2 : 5.5) ? 1 : 0
Ru ut u 1k
Cu u 0 10n
Brun run 0 V=(V(u)>0.5 && V(en)>0.65) ? 1 : 0
Bss 0 ss I=V(run)>0.5 ? (V(ss)<1 ? 1e-6/6e-3 : 0) : -1e-3*max(0,V(ss))
Css ss 0 1u
Rss ss 0 1G
Rf1 out fb 54.9k
Rf2 fb 0 54.9k
Rf3 fb adj 6.49k
Bc 0 c I=V(run)>0.5 ? min(1e-3,max(-1e-3,0.47e-3*(1.25*V(ss)-V(fb)))) : -1e-3*V(c)
Cc c 0 1n
Rc c 0 100Meg
Bout 0 out I=V(run)*min(8.5,max(0,(min(V(c),V(vin)-0.3)-V(out))/0.005))
Bin vin 0 I=V(run)*min(8.5,max(0,(min(V(c),V(vin)-0.3)-V(out))/0.005))*max(0,V(out))/(0.88*max(3,V(vin)))
.ends
"""
BAD = dict(tol=.8, sat=.7, ej=50, e3=50, eb=200)                      # 電解 −20%、コイル −30%、ESR 大きめ（check_hold.py の悪い側）
def rset(v): return 68625 / (v - 2.5) - 6490
def okr(w): return .591 + 1182 * (1 / 274 + 1 / (3600 + w))          # check_dual.py が渡す OKR の可変抵抗の値を、電圧に読み替える
def net(setup, stop, meas, step="5u", wiper=None, v=None, tol=1.0, sat=1.0, ej=30, e3=30, eb=50, ij=None, L=None, cj=None, **k):
    """ej: J10 側の電解 1 個の ESR [mΩ]。v: 出力の設定 [V]。ij・L・cj は check_dual.py との互換のために受け取り、図と負荷の表の値を使う。"""
    v = v or (5.140 if wiper is None else okr(wiper))
    t = hold["net"](D["NOR"] + setup + PTN, stop, meas, step=step, L=0, wiper=rset(v) - val("R3"), tol=tol, e3=e3, eb=eb, ij=LOADS["j10"], **k)
    t = swap(t, "Bright vcc 0 I=0.91*", f"Bright vcc 0 I={LOADS['right']:.4f}*"); t = swap(t, "Bleft left 0 I=1.91*", f"Bleft left 0 I={LOADS['left']:.4f}*"); t = swap(t, "Bled left 0 I=.12*", "Bled left 0 I=0*")
    u, l, d = pin["U1"], pin["L2"], pin["D6"]
    new = [f"XU1 {u['2']} {u['3']} {u['4']} {u['6']} PTN", f"LL2 {l['1']} L2x {NEWVAL['L2']*sat}", f"RL2 L2x {l['2']} 20m", f"DD6 {d['2']} {d['1']} DS"]
    for c in ("C19", "C20"): new += [f"R{c}e {pin[c]['1']} {c}x {ej}m", f"C{c} {c}x {pin[c]['2'].replace('gnd', '0')} {NEWVAL[c]*tol}"]
    return swap(t, "Rj10 vcc j10 0.0075", "\n".join(["Rj10 vj10 j10 0.0075", *new]))
D["N"] = net
Vt = D["V"]; TOP = val("R45"); LOW = TOP * (1 - (Vt[0][1] - Vt[0][0]) / (Vt[0][1] - 2.5))   # コイルの手前の監視のしきい値が一番低い個体
def lowest(name): return both(*(setr(r, LOW) for r in ("R45", "R65") if not name.startswith(r)))

cut_ = lambda ref: sub(rf"^X{ref} .*$", "*")
G = [("L2 の開放", sub(r"^LL2 .*$", "*")), ("L2 の短絡", add("Rs vcc vj10 0.001")), ("D6 の開放", sub(r"^DD6 .*$", "*")),
     *[(f"{c} の開放", sub(rf"^R{c}e .*$", "*")) for c in ("C19", "C3")], ("C19 の短絡", add("Rs vj10 0 0.01")),
     ("R3 の開放", setr("R3", 1e9)), ("R3 の短絡", setr("R3", .01)), ("RV1 の開放", setr("RV1", 1e9)), ("RV1 の短絡", setr("RV1", .01)),
     ("U1 の 3 番の開放（停止が効かない）", sub(r"^XU1 (\S+) \S+", r"XU1 \1 u1en")), ("U1 の挿し忘れ", cut_("U1"))]

ON, end = E["ON"], E["end"]
FET = "\nLf vin_u1 fx 0.2u\nSf fx vcc fc 0 SWF\n.model SWF SW(RON=0.02 ROFF=1e8 VT=0.5 VH=0)\nVfc fc 0 PWL(0 0 40m 0 40.001m 1)"
SHORT = "\nSsh vcc 0 stc 0 SWH\n.model SWH SW(RON=0.05 ROFF=1e9 VT=0.5 VH=0)\nVstc stc 0 PWL(0 0 40m 0 40.00001m 1)"
TRIP = "\nSr3 trim 0 stc 0 SWH\n.model SWH SW(RON=1 ROFF=1e9 VT=0.5 VH=0)\nVstc stc 0 PWL(0 0 40m 0 40.00001m 1)"

def basics():
    ok = []
    def show(name, cond, text): ok.append(cond); print(("合格 " if cond else "不合格 ") + name + ": " + text, flush=True)
    for name, k in (("公称", {}), ("悪い側", BAD)):
        a = sim(net(ON, "60m", [".meas tran vm MAX V(vcc)", ".meas tran jm MAX V(j10)", ".meas tran ipk MAX i(vf1)", ".meas tran i2t INTEG par('i(vf1)*i(vf1)') FROM=0 TO=20m", ".meas tran iav AVG i(vf1) FROM=50m TO=59m", *end("59m", "vcc", "j10", "left", "pwr")], step="2u", **k))
        show(f"起動（{name}）", a["pwrend"] > 4 and a["jm"] < 5.25 and a["vm"] < 5.25, f"VCC {a['vccend']:.4f}・J10 {a['j10end']:.4f}・左 {a['leftend']:.4f} V、山 VCC {a['vm']:.3f}・J10 {a['jm']:.3f} V、F1 の平均 {a['iav']:.2f} A、突入 {a['ipk']:.0f} A・{a['i2t']:.2f} A²s")
        m = [".meas tran v0 FIND V(j10) AT=39.99m", *[f".meas tran d{t} FIND V(j10) AT={40+t/1000}m" for t in (10, 20)], ".meas tran tl WHEN V(left)=4.75 FALL=1 TD=40m"]
        h = sim(net(ON + hold["STOP"], "40.4m", m, step="0.2u", **k)); d = [1e3 * (h["v0"] - h[f"d{t}"]) for t in (10, 20)]
        show(f"降圧器だけの停止（{name}）", 40 > d[0], f"J10 の下がり 10 µs {d[0]:.1f}・20 µs {d[1]:.1f} mV（しきい値の下端 5.040 V から 5.00 V まで 40 mV）、左が 4.75 V を切るまで {1e6*(h['tl']-.04):.0f} µs")
        s = [D["stop"](w) for w in (E["W"], 2600, 3200, 3600)] if k else []
        for g in s: show("  止まる直前の VCC を変えて、PWR が L になって 10.5 µs 後", g["pb"] < 2.5 or g["v"] >= 5.0, "許可が出ていない" if g["pb"] < 2.5 else f"VCC {g['v0']:.3f} V から J10 {g['v']:.4f} V、左 {g['l']:.3f} V")
        c = sim(net(D["BACK"], "48m", [".meas tran tp WHEN V(pwr)=2.5 FALL=1 TD=40m", ".meas tran tj WHEN V(j10)=5.0 FALL=1 TD=40m", ".meas tran tv WHEN V(vbulk)=7.25 FALL=1 TD=40m"], step="1u", **k))
        show(f"12 V の遮断（{name}）", c["tj"] - c["tp"] > 200e-6, f"PWR が L になってから J10 5.00 V まで {1e6*(c['tj']-c['tp']):.0f} µs、VBULK 7.25 V まで {1e6*(c['tv']-c['tp']):.0f} µs")
        f = sim(net(ON + FET, "60m", [".meas tran vm MAX V(vcc) FROM=39m", ".meas tran jm MAX V(j10) FROM=39m"], step="0.5u", **k))
        show(f"U1 の上側の短絡（{name}）", max(f["vm"], f["jm"]) < 6.5, f"山 VCC {f['vm']:.2f}・J10 {f['jm']:.2f} V")
        r = sim(net(ON + TRIP, "160m", [".meas tran vm MAX V(vcc) FROM=39m", ".meas tran jm MAX V(j10) FROM=39m", *end("60m", "vcc"), ".meas tran late MAX V(vcc) FROM=150m TO=159m", ".meas tran ipk MAX i(vf1) FROM=41m", ".meas tran p MAX V(pwr) FROM=41m"], step="1u", **k))
        show(f"出力の設定が 0 Ω に短絡（{name}）", max(r["vm"], r["jm"]) < 6.5 and r["late"] < 1 and r["p"] < 2.5, f"山 VCC {r['vm']:.2f}・J10 {r['jm']:.2f} V、20 ms 後 {r['vccend']:.2f} V、110 ms 後 {r['late']:.2f} V、F1 の山 {r['ipk']:.1f} A")
        q = sim(net(ON + SHORT, "45m", [".meas tran dm MAX par('V(vj10)-V(vcc)') FROM=40m", ".meas tran t5 TRIG par('V(vj10)-V(vcc)') VAL=0.5 RISE=1 TD=40m TARG par('V(vj10)-V(vcc)') VAL=0.5 FALL=1 TD=40m", ".meas tran id MAX @dd6[id] FROM=40m"], step="0.2u", **k))
        show(f"降圧器の出口の短絡 50 mΩ（{name}）", q["dm"] < 1.5, f"J10 が右より高い差の山 {q['dm']:.2f} V、0.5 V を超える時間 {1e6*q.get('t5', 0):.0f} µs")
    for r3 in (18.2e3, 19.1e3, 19.6e3):
        g = lambda r: 2.5 + 68625 / (r + 6490)
        k = [5.140 / g(r3 + x) for x in (0, 1000)]; print(f"  R3 {r3/1e3:.1f}k: 初期の誤差 {100*(k[0]-1):+.2f}〜{100*(k[1]-1):+.2f}% の個体を 5.140 V に合わせられる。RV1 の短絡で最大 {k[1]*g(r3):.3f} V")
    return all(ok)

def judge(o):
    """check_dual.py の judge は「設定を下げたのに許可が出る」を危険と数える。故障で設定そのものが下げられず、J10 が上昇のしきい値より高いままなら、許可は正しい。"""
    kind, text = D["judge"](o); up = D["R"][1][2]
    if kind == "危険" and text.count("PWR が H") == 1 and text.startswith("J10") and min(o[k]["j10end"] for k in ("lo", "mid")) >= up:
        return "余裕が減る", f"出力を下げられない。J10 は {o['lo']['j10end']:.3f} V で、許可は正しい"
    return kind, text

def worst(a):
    """故障 1 つ＋悪い側の部品＋手前の監視のしきい値が最低で、12 V を切る。(名前, 前から不許可なら None、または L のときの J10 と 5.00 V までの余裕 [µs])"""
    n, f = a; c = f if isinstance(f, set) else set(); g = f if callable(f) else (lambda t: t)
    r = sim(g(lowest(n)(net(D["BACK"], "48m", [".meas tran pb FIND V(pwr) AT=39.9m", ".meas tran tp WHEN V(pwr)=2.5 FALL=1 TD=40m", ".meas tran j FIND V(j10) WHEN V(pwr)=2.5 FALL=1 TD=40m", ".meas tran tb WHEN V(j10)=5.0 FALL=1 TD=40m"], step="1u", contact=c, **BAD))))
    return n, None if r["pb"] < 2.5 else (r.get("j", 0), 1e6 * (r.get("tb", 9) - r.get("tp", 9)))

def faults(F):
    with cf.ThreadPoolExecutor(os.cpu_count()) as ex:
        res = list(ex.map(lambda f: (f[0], *judge(D["scen"](f[1]))), F)); bad = dict(ex.map(worst, F))
    order = ["危険", "余裕が減る", "安全側", "気づけない"]; rows = res[1:]; cnt = {k: sum(r[1] == k for r in rows) for k in order}
    print(f"故障 {len(rows)} 件（公称）: " + "、".join(f"{k} {v}" for k, v in cnt.items()))
    live = sorted((v[1], v[0], n) for n, v in bad.items() if v); short = [x for x in live if x[0] < .83]
    print(f"悪い側で 12 V を切る {len(F)} 通り（故障なしを含む）: 前から不許可 {len(F)-len(live)}、余裕が 0.83 µs に足りない {len(short)}、一番短い余裕 {live[0][0]:.1f} µs（{live[0][2]}）")
    for t, j, n in live:
        if t < 200: print(f"  {n}: L のとき J10 {j:.4f} V、5.00 V まで {t:.1f} µs")
    for r in rows:
        if r[1] in ("危険", "余裕が減る"): print(" ", *r)
    return rows, cnt, bad, not cnt["危険"] and not short and res[0][1] == "気づけない"

if __name__ == "__main__":
    print(f"負荷 [A]: " + "、".join(f"{k} {v:.3f}" for k, v in LOADS.items())); show = lambda t: " / ".join(f"{v:.4f}" for v in t)
    for n, t in (("J10", D["R"]), ("コイルの手前", Vt), ("左", D["L"])): print(f"  {n}: 下降 {show(t[0])}、上昇 {show(t[1])} V（最小 / 中心 / 最大）")
    if sys.argv[1:] == ["faults"]:
        rows, cnt, bad, ok = faults(D["F"] + G)
        out = ["# 第 3 案に故障を 1 つ入れたとき（check_entry3.py faults の出力）", "", "審査前の計算。模型は簡単なもので、実物の試験の代わりにはならない。右端は、部品が悪い側のときに 12 V を切り、PWR が L になってから J10 が 5.00 V を切るまでの時間。", "", "|区分（公称）|件数|", "|---|---:|", *[f"|{k}|{v}|" for k, v in cnt.items()], "", "|故障|区分|どうなるか|悪い側の余裕|", "|---|---|---|---:|"]
        for k in cnt: out += [f"|{a}|{b}|{c}|{'前から不許可' if not bad[a] else f'{bad[a][1]:.0f} µs'}|" for a, b, c in rows if b == k]
        (HERE / "faults.md").write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n")
    else:
        ok = basics(); print("\n新しく入れた部品の故障"); rows, *_, ok2 = faults([("なし（正常）", None)] + G); ok &= ok2
        for r in rows: print(" ", *r)
    print("外れなし" if ok else "外れあり"); raise SystemExit(not ok)
