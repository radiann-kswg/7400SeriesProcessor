"""第 2 案の監視に故障を 1 つずつ入れて、PWR と 5 V がどうなるかを見る。結果は faults.md。

    python -B check_faults.py

check_power.py の模型（ngspice 42）をそのまま使う。部品の模型は簡単なもので、実物の試験の代わりにはならない。
見るもの: 部品 1 個の開放・短絡・値のずれで、禁止されるべき状態なのに PWR が H のまま残るか。
見ないもの: 2 つ以上の同時の故障、はんだの不良による間欠、雑音、U5（最後の AND）の出力が H に張り付く故障（模型にできない。必ず危険側）。
"""
import concurrent.futures as cf, contextlib, importlib.util, io, re, shutil, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("check_power", HERE / "check_power.py")
e = importlib.util.module_from_spec(spec)
with contextlib.redirect_stdout(io.StringIO()):          # 元の検査を一度通す（全項目が合格でなければ先へ進まない）
    try: spec.loader.exec_module(e)
    except SystemExit as end:
        if end.code: raise SystemExit("check_power.py が不合格。先にそちらを直す")
N = e.n
def pins(ref): return {k: N(v) for k, v in e.PART[ref]["pins"].items()}

# ---- 故障の入れ方（ネットリストの文字を書き換える） ----
def setr(ref, v): return lambda t: re.sub(rf"^(R{ref} \S+ \S+) \S+$", rf"\g<1> {v}", t, flags=re.M)
def add(line): return lambda t: t.replace("\n.options", f"\n{line}\n.options", 1)
def drop(prefix): return lambda t: re.sub(rf"^{prefix} .*$", f"* {prefix} removed", t, flags=re.M)
def cmp_open(i): return lambda t: add(f"Rdead{i} dead{i} 0 1G")(re.sub(rf"^(XU2{i} \S+ \S+) \S+", rf"\g<1> dead{i}", t, flags=re.M))
def cmp_low(i): return lambda t: add(f"Rstk{i} {re.search(rf'^XU2{i} \S+ \S+ (\S+)', t, re.M)[1]} 0 1")(t)
def u2_nosupply(t): return add("Ru2v u2v 0 1k")(re.sub(r"^(XU2\d \S+ \S+ \S+) \S+ CMP", r"\g<1> u2v CMP", t, flags=re.M))
def ref25(v): return lambda t: re.sub(r"^(XU3 \S+ \S+) REF25", r"\g<1> REF25X", t, flags=re.M).replace(".subckt REF25 k a", f".subckt REF25X k a\nBz k a I=max(0,V(k,a)-{v})/0.3\n.ends\n.subckt REF25 k a", 1)
def ref5(v): return lambda t: t.replace("Bv o 0 V=min(5,", f"Bv o 0 V=min({v},")
def cshort(ref): p = pins(ref); return add(f"Rsh{ref} {p['1']} {p['2']} 0.01")
CMP = {0: "左の比較（VL_OK）", 1: "断予告の比較（PF_n）", 2: "右の比較（VR_OK）", 3: "待ち時間の比較（EN）"}
FAULTS = [("なし（正常）", lambda t: t)]
FAULTS += [(f"U2 {CMP[i]}の出力が開放", cmp_open(i)) for i in CMP] + [(f"U2 {CMP[i]}の出力が L に短絡", cmp_low(i)) for i in CMP]
FAULTS += [("U2 の電源の端子が開放（IC の挿し忘れも同じ）", u2_nosupply)]
FAULTS += [("U3（2.5 V の基準）が開放", drop("XU3")), ("U3 が短絡", add("Rshu3 vref 0 0.1")), ("U3 が 5% 低い（2.375 V）", ref25(2.375)), ("U3 が 5% 高い（2.625 V）", ref25(2.625))]
FAULTS += [(f"U6（5 V の基準）が {v:.2f} V", ref5(v)) for v in (4.90, 4.97, 5.03, 5.10)] + [("U6 の出力が 0 V", ref5(0))]
ROLE = {r: e.PART[r]["role"] for r in e.PART}
for r in "R5 R6 R7 R8 R9 R10 R11 R12 R13 R14 R15 R16 R17 R18 R19 R20 R21 R22".split():
    FAULTS += [(f"{r} 開放（{ROLE[r]}）", setr(r, 1e9))]
    if r in "R6 R7 R9 R10 R12 R13 R18 R19".split(): FAULTS += [(f"{r} 短絡（{ROLE[r]}）", setr(r, .01))]
FAULTS += [(f"{c} 短絡（{ROLE[c]}）", cshort(c)) for c in ("C7", "C8", "C9", "C10")]
FAULTS += [("Q1 開放（J21 の抜けで止める）", drop("QQ1")), ("Q1 短絡", add("Rq1s en 0 1")), ("Q2 開放（待ち時間を戻す）", drop("QQ2")), ("Q2 短絡", add("Rq2s timer 0 1"))]

def sim(net):
    cmd = ["ngspice", "-b"] if shutil.which("ngspice") else ["wsl.exe", "-e", "ngspice", "-b"]
    r = subprocess.run(cmd, input=net.encode("ascii", "replace"), capture_output=True, timeout=900)
    text = (r.stdout + r.stderr).decode(errors="replace")
    got = {m[1]: float(m[2]) for m in re.finditer(r"^(\w+)\s*=\s*([-+\d.eE]+)", text, re.M)}
    if not got: raise RuntimeError(text[-1500:])
    return got
LOAD = "\nBiso vbulk 0 I=3.75/max(V(vbulk),7)\nBled left 0 I=.12*min(1,max(0,V(left))/4)\n"   # Codex の entry2_review と同じ追加の負荷（絶縁電源 3.75 W、左 120 mA）
E = e.end
SCEN = {   # 名前: (ネットリスト, 追加の書き換え)
    "n": (e.netlist(e.ON + LOAD, "60m", E("59m", "vcc", "j10", "left", "pwr")), None),
    "lo": (e.netlist(e.ON + LOAD, "60m", E("59m", "j10", "pwr"), wiper=10000), None),            # J10 が約 4.99 V（禁止されるべき）
    "mid": (e.netlist(e.ON + LOAD, "60m", E("59m", "j10", "pwr"), wiper=6000), None),            # J10 が約 5.03 V（しきい値 5.04〜5.06 V の少し下。禁止されるべき）
    "left": (e.netlist(e.ON + LOAD, "200m", [*E("59m", "left", "pwr"), *E("199m", "vcc")]), setr("j21", .23)),   # 左の 5 V だけが約 4.68 V に下がる
    "j21": (e.netlist(e.ON + LOAD, "200m", [".meas tran vmax MAX V(vcc)", ".meas tran pmax MAX V(pwr)", *E("199m", "vcc")], contact={"VCC", "SENSE_L", "LOOP"}), None),   # J21 が抜けたまま通電
    "cut": (e.netlist(e.OFF + LOAD, "110m", [".meas tran tp WHEN V(pwr)=1 FALL=1 TD=100m", ".meas tran tj WHEN V(j10)=5.0 FALL=1 TD=100m", *E("99m", "pwr")]), None),
}
def one(args):
    name, f = args; out = {}
    for k, (net, more) in SCEN.items():
        try: out[k] = sim(f(more(net) if more else net))
        except Exception as x: out[k] = {"err": str(x)[-200:]}
    return name, out

EXTRA = {"R15 開放（H へ引く）": "模型では H に読むが、PF_n は R8 を通して約 2.9 V になり、HC の入力の規定（H は 3.15 V 以上）の外。実物では PWR が不定"}
def judge(o, name=""):
    """(区分, 説明)。危険 = 禁止されるべき状態で PWR が H。"""
    H = lambda d: d.get("pwrend", 0) > 2.5
    n, lo, mid, left, cut = (o[k] for k in ("n", "lo", "mid", "left", "cut"))
    if any("err" in x for x in o.values()): return "計算できず", "ngspice が収束しない"
    bad, note = [], []
    if H(lo): bad.append(f"J10 {lo['j10end']:.3f} V でも PWR が H")
    elif H(mid): bad.append(f"右のしきい値が下がる（J10 {mid['j10end']:.3f} V で PWR が H。{lo['j10end']:.3f} V では L）")
    if H(left): bad.append(f"左が {left['leftend']:.2f} V でも PWR が H")
    if H(left) or left["vccend"] > 1: note.append("左が低いまま右の給電が続く" if left["vccend"] > 1 else "")
    j = o["j21"]
    if j["pmax"] > 2.5: bad.append("J21 が抜けていても PWR が H")
    elif j["vmax"] > 1: note.append("J21 が抜けていても右に 5 V が出る（" + ("約 80 ms で止まる" if j["vccend"] < 1 else "止まらない") + "）")
    if cut["pwrend"] > 2.5:
        if "tp" not in cut or ("tj" in cut and cut["tp"] > cut["tj"]): bad.append("12 V を切っても、J10 が 5.00 V を切るまで PWR が H")
        elif "tj" in cut and cut["tj"] - cut["tp"] < 200e-6: note.append(f"12 V を切ってから J10 が 5.00 V を切るまでの余裕が {1e6*(cut['tj']-cut['tp']):.0f} µs に減る（正常は 1.7 ms。予告が効かず、右の監視だけで止めている）")
    note = [x for x in note if x]
    if bad: return "危険", "。".join(bad + note)
    if n["vccend"] < 1: return "安全側", "降圧器が動かない（左右とも給電しない）"
    if not H(n): return "安全側", f"PWR が L のまま（J10 {n['j10end']:.3f} V）" + ("".join("。" + x for x in note))
    if name in EXTRA: note.append(EXTRA[name])
    return ("余裕が減る", "。".join(note)) if note else ("影響なし", f"正常と同じ（J10 {n['j10end']:.3f} V で H、{mid['j10end']:.3f} V で L、左 {left['leftend']:.2f} V で L）")

def stop_case(wiper, step):
    """降圧器だけが止まる。step: 止まった瞬間がリップルの谷だった場合の差 [V]（監視の入口を同じだけ下げて模す）。"""
    net = e.netlist(e.ON + LOAD, "31m", [".meas tran tp WHEN V(pwr)=2.5 FALL=1 TD=30m", ".meas tran seen FIND V(sense_r) WHEN V(pwr)=2.5 FALL=1 TD=30m",
        ".meas tran j0 FIND V(j10) AT=29.99m", ".meas tran j1 FIND V(j10) AT=30.0005m", ".meas tran lp FIND V(left) WHEN V(pwr)=2.5 FALL=1 TD=30m", ".meas tran t475 WHEN V(left)=4.75 FALL=1 TD=30m", ".meas tran tj5 WHEN V(sense_r)=5.0 FALL=1 TD=30m"], wiper=wiper)
    net = net.replace(".tran 5u 31m 0 5u uic", ".tran 0.1u 31m 0 0.1u uic")
    net = net.replace("Rsr j10 sense_r 0.05", f"Rsr j10 srx 0.05\nVval srx sense_r PWL(0 0 30m 0 30.00002m {step})")
    net = add("Sst en 0 stc 0 SWS\n.model SWS SW(RON=1 ROFF=1e9 VT=0.5 VH=0)\nVstc stc 0 PWL(0 0 30m 0 30.00001m 1)")(net)
    return sim(net)

if __name__ == "__main__":
    out = ["# 第 2 案の監視に故障を 1 つ入れたとき（check_faults.py の出力）", "", "審査前の計算。模型は簡単なもので、実物の試験の代わりにはならない。", ""]
    with cf.ThreadPoolExecutor(4) as ex: res = dict(ex.map(one, FAULTS))
    base = judge(res["なし（正常）"]); assert base[0] == "影響なし", base
    rows = [(name, *judge(res[name], name)) for name, _ in FAULTS[1:]]
    order = ["危険", "余裕が減る", "計算できず", "安全側", "影響なし"]
    cnt = {k: sum(r[1] == k for r in rows) for k in order}
    print(f"故障 {len(rows)} 件: " + "、".join(f"{k} {v}" for k, v in cnt.items() if v))
    out += [f"## 1　部品 1 個の故障（{len(rows)} 件）", "", "禁止されるべき状態を 5 つ作り、PWR を見た: J10 が約 4.99 V、約 5.03 V、左だけ約 4.68 V、12 V の遮断、J21 の抜け。**危険 = そのどれかで PWR が H のまま。** 「余裕が減る」は、PWR は L になるが、止まるはずの給電が続くもの。", "",
            "|区分|件数|", "|---|---:|", *[f"|{k}|{v}|" for k, v in cnt.items() if v], "", "|故障|区分|どうなるか|", "|---|---|---|"]
    for k in order:
        for name, kind, text in rows:
            if kind == k: out.append(f"|{name}|{kind}|{text}|"); print(f"  {kind}: {name} — {text}")

    # ---- 2. 降圧器だけが止まる ----
    thr, thr_min, slope = e.vr[0][1], e.vr[0][0], 3.44 / 747e-6
    out += ["", "## 2　降圧器だけが止まる（12 V は残る）", "", f"負荷 3.44 A、5 V 側の容量 747 µF で、止まった後は {slope*1e-3:.1f} mV/µs で下がる。止まるとリップルも消えるので、その後の J10 は監視の入口が見ている電圧と同じになる。",
            "「PWR が L になった瞬間の J10」を、しきい値からの遅れで表す。しきい値がいちばん低い個体（5.040 V）での値が最悪。", "",
            "|止まる前の J10 の平均|止まった瞬間|0.5 µs 後の段差|PWR が L になるまで|その瞬間の、しきい値からの遅れ|しきい値が最小の個体での J10|左が 4.75 V を切るまで|", "|---|---|---:|---:|---:|---:|---:|"]
    worst, steps = 9, []
    for wiper, label in ((e.W, "ふつう"), (4000, "しきい値のすぐ上")):
        for step, when in ((0, "山か、リップルなし"), (e.RIP / 2, "リップルの谷")):
            g = stop_case(wiper, step); lag = thr - g["seen"]; at = thr_min - lag; worst = min(worst, at); steps.append(g["j0"] - g["j1"])
            line = f"|{g['j0']:.3f} V（{label}）|{when}|{1e3*(g['j0']-g['j1']):.0f} mV|{1e6*(g['tp']-.03):.1f} µs|{lag*1e3:.1f} mV|{at:.4f} V|{1e6*(g['t475']-.03):.0f} µs|"
            out.append(line); print("  停止:", line)
    ok5 = worst >= 5.0
    out += ["", f"- **止まった瞬間に、コンデンサの直列抵抗の分だけ J10 が約 {1e3*max(steps):.0f} mV 下がる。** 降圧器が流していた 3.44 A をコンデンサが肩代わりするためで、監視が動く前に起きる。模型の直列抵抗は C3 が 50 mΩ、基板の分が左右とも 50 mΩ（仮定）。降圧器の資料は、容量を 200 µF より増やすなら直列抵抗 15 mΩ 以上を求めるので、この段差は 0 にできない（15 mΩ でも約 52 mV。資料の文字を読んだ段階）。",
            f"- いちばん悪い組み合わせで、PWR が L になる瞬間の J10 は {worst:.4f} V。**5.00 V を{'切らない' if ok5 else f'約 {1e3*(5-worst):.0f} mV 切る'}。** 比較器の応答は代表値 1.3 µs の模型で、上限は資料に無い。",
            "- ふつうの設定（5.14 V）なら、段差のあとも 5.07 V で、PWR が L になる瞬間は 5.02 V 以上。5.00 V を切るのは、しきい値のすぐ上で動いていた個体が止まったときだけ。",
            "- 左の母板の 5 V（J21 の先）が 4.75 V を切るのは、止まってから 39〜58 µs 後。PWR はその前（1.4〜7.7 µs）に L になる。**「全部の IC が 4.75 V 以上のうちに禁止する」は守れるが、「J10 が 5.00 V 以上のうちに禁止する」は、この止まり方では守れない。** 監視を速くしても変わらない。"]
    print(f"  降圧器だけが止まる: 最悪の J10 {worst:.4f} V")

    # ---- 3. 基準どうしを比べる場合の幅（案。回路には入れていない） ----
    d25 = 2.5e-3 + 2.5 * 100e-6 * 25 + 2e-3; d5 = e.DREF
    win = 2 * d25 + d5 + 2 * e.VOS + 5 * 2 * e.T01
    out += ["", "## 3　基準の故障を見つける案（回路には入れていない）", "",
            f"- U6 と U3 を互いに比べる（U6 の半分と U3 を、上下 2 個の比較器で見る）: 正常な個体を止めないために、幅は 5 V の側で ±{win*1e3:.0f} mV 要る（U3 ±{d25*1e3:.1f} mV の 2 倍、U6 ±{d5*1e3:.1f} mV、比較器 ±{e.VOS*1e3:.0f} mV の 2 倍、分圧 0.1%）。",
            f"  U6 が {win*1e3:.0f} mV より大きく外れた故障（4.90 V など）と、U3 の大きな故障は止められる。それより小さいずれは通るので、右のしきい値は最悪 {thr_min - win:.3f} V まで下がりうる。D120 の 5.00 V は守れない。",
            "- 5.000 V の基準と比較器をもう 1 組足し、両方が良いときだけ PWR を H にする: 片方の基準か比較器が低い側へ壊れても、もう片方が 5.040 V 以上で止める。部品は LT1236 1 個、比較器 1 回路、抵抗 3 本、コンデンサ 2 個。U5 の空きゲートで足せる。"]
    # ---- 4. J21 の GND が開く ----
    il, pins_gnd = 1.91 + .12, 29
    out += ["", "## 4　J21 の GND だけが開く", "",
            f"- 左の戻りの電流 {il:.2f} A は、ブリッジの GND {pins_gnd} 極を通る（[ブリッジの検査](../2026-12-22_main/bridge.md)の「GND 29」）。1 極あたり {il/pins_gnd*1e3:.0f} mA。",
            *[f"- 接点 1 か所 {r} mΩ（両端で 2 か所）、{k} 極が効いているとして、GND の差は {il*2*r/k:.1f} mV。" for r, k in ((30, 29), (30, 8), (100, 8))],
            f"- `SENSE_L` は GND の差の分だけ高く読む。左の監視の下降の最小は {e.vl[0][0]:.3f} V なので、差が {1e3*(e.vl[0][0]-4.75):.0f} mV までなら、左が 4.75 V を切る前に止まる。",
            "- `LOOP` は左の GND で折り返すので、J21 の GND が開いてもブリッジ経由で L のまま。この故障は見つけられない。ブリッジも外れていれば `LOOP` が H になり、降圧器は止まる。"]
    (HERE / "faults.md").write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n")
    print("→ faults.md")
