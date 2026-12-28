"""U1 の 3 番（停止）の線が切れても止まる形を、少ない部品で作る案（ngspice 42）。stop_line.py の C（入口で切る、部品 10 点）と同じ場面で比べる。

    python -B stop_gate.py scenes    3 つの場面と、線の開放・温度の上下
    python -B stop_gate.py fet       FET が受ける電流・電圧・損失（公称と悪い側）
    python -B stop_gate.py faults    止める経路と、足した部品の故障
    python -B stop_gate.py basics    check_entry3.py のほかの検査
    python -B stop_gate.py all       D2 を入れた図で、check_entry3.py の故障の全部と足した部品の故障 → stop_gate_faults.md（all D3b なら D3b の図で → stop_gate_faults_d3b.md）

    D1: L1 の手前の P チャネルの FET のゲートを、待ち時間の比較器 TMO で直接引く。TMO は「待ち時間の内だけ L」のオープンコレクタなので、
        L の間だけ FET が入り、時間切れ・U2 の無給電・線の開放のどれでも FET が切れる。足す部品は FET と抵抗 2 本、変える値は R32（100 kΩ → 4.7 kΩ。H のときに TMO が Q1 のベースの抵抗で下がり、FET が半端に入るのを防ぐ）
    D2: D1 に、LOOP（J21 が抜けると H）からゲートへのダイオード 1 本を足す。J21 が抜けていれば最初から FET が入らない。変える値は R32 と R21（100 kΩ → 2.2 kΩ）
    D3: D2 の 2 本の道を、別々の監視で動かす。FET の道は組 A の待ち時間 TMO のまま。3 番の道（R33 → Q1）は、組 B の分圧と基準（BLI・BLF・VREFB）を読む 2 回路の比較器 U11（LM393）と、別の待ち時間 TMO2 で動かす。
        左の監視か待ち時間が 1 か所壊れても、もう片方の道が止める。許可 A・B は結合しない。足す部品は D2 に 7 点（U11、R93〜R96、C93、C94）
    D3b: D3 の R21 を 4.3 kΩ 2 本の並列、R91 を 24 kΩ 2 本の直列に分ける（抵抗 2 本増）。どちらか 1 本の開放・短絡でも、J21 が抜けていれば 5 V が出ない
    D3c: D3b の、左の 5 V を読む線 SENSE_L を、組 A（SENSE_L）と組 B（SENSE_B）の 2 本に分ける。左の基板の別々の点から 866 Ω を通して取り、R50・R70 は 9.53 → 8.66 kΩ（抵抗 2 本増、J21 の端子 1 本増）。設計側の 2026-12-29 04:01 の求め
図（../2026-12-23_power_entry3/card.json）と stop_line.py は変えない。未採用・審査前。
FET の模型は onsemi FQP47P06/D（2022-05 Rev. 3）2・3 頁の表（2026-12-28 に目視）に寄せた簡単なもの（−60 V、VGS ±25 V、最大 26 mΩ、しきい値 −2.0〜−4.0 V、84 nC）。型番は比べるための仮の候補。
"""
import os, re, sys
os.cpu_count = lambda: int(os.environ.get("JOBS", 4))                       # check_entry3.py の並べる数も JOBS に合わせる
import stop_line as S
C, sub, both, setr, add = S.C, S.sub, S.both, S.setr, S.add

SIM0 = C.sim
def sim(t):
    """解けずに途中で止まった計算（まれな故障で起きる）だけ、誤差の設定を緩めてもう 1 回走らせる。それでも止まれば例外にする。"""
    end = re.search(r"^\.tran \S+ ([\d.]+)(\w*) ", t, re.M); mark = f"\n.meas tran solved FIND V(vbulk) AT={float(end[1]) * .9999:.6f}{end[2]}\n"     # 終わりまで解けたときだけ出る
    for opt in ("", ".options reltol=0.003 abstol=1e-9 vntol=1e-5\n"):
        try: g = SIM0(t.replace("\n.tran ", mark + opt + ".tran ", 1))
        except RuntimeError: continue
        if g.pop("solved", None) is not None: return g
    raise RuntimeError("解けない")
C.sim = C.D["scen"].__globals__["sim"] = sim

def fet(vto): return f".model PF47 VDMOS(PCHAN VTO={vto} KP=9.4 RD=14m RS=5m RG=2 CGDMAX=2.5n CGDMIN=0.3n CGS=3.2n CJO=1.7n IS=1e-12 RB=5m)"
def plan(diode, vto=-3.0):
    parts = ["MQ6 vsw fg vbulk PF47", fet(vto), f"RR90 vbulk fg {'470k' if diode else '100k'}", f"RR91 fg tmo {'47k' if diode else '1k'}"] + (["DD7 loop fg DS"] if diode else [])
    edit = [sub(r"^LL1 vbulk ", "LL1 vsw "), sub(r"^RR30 vbulk ", "RR30 vsw "), setr("R32", 4700)] + ([setr("R21", 2200)] if diode else [])
    return both(*edit, add("\n".join(parts)))
TWO = both(sub(r"^RR33 tmo q1b ", "RR33 tmo2 q1b "), add("\n".join(["XU110 bli blf dis2 vbulk CMP", "XU111 vrefb tim2 tmo2 vbulk CMP", "RR93 vbulk tim2 100k", "RR94 tim2 0 47k", "RR95 tim2 dis2 1k", "RR96 vbulk tmo2 100k", "RC93e tim2 C93x 0.005", "CC93 C93x 0 2.2u"])))   # C94（U11 の電源の 100 nF）は模型に入れない
PLANS = {"D1": plan(False), "D2": plan(True), "D3": both(plan(True), TWO)}
def split(r21=4300, r91=24000): return both(sub(r"^RR21 vbulk loop \S+$", f"RR21 vbulk loop {r21}\nRR21B vbulk loop {r21}"), sub(r"^RR91 fg tmo \S+$", f"RR91 fg fgm {r91}\nRR91B fgm tmo {r91}"))
PLANS["D3b"] = both(PLANS["D3"], split())
def taps(r=866, top=8660):
    """左の 5 V を読む線を、組 A・組 B で 2 本に分ける。左の基板の別々の点から r Ω を通して取り、R50・R70 をその分だけ減らす。J21 が抜けると 2 本とも開く。"""
    def f(t):
        m = re.search(r"^Rsl left sense_l (\S+)$", t, re.M); q, j = float(m[1]), float(re.search(r"^Rj21 vcc left (\S+)$", t, re.M)[1]); a, b = q if q > 1e6 else q + r, 1e9 if j > 1e6 else .05 + r      # SENSE_L だけが開いたときは、SENSE_B は残る
        for x, y in ((m[0], f"Rsl left sense_l {a}\nRslb left sense_b {b}"), (r"RR50 sense_l ali 9530.0", f"RR50 sense_l ali {top}"), ("RR70 sense_l bli 9530.0", f"RR70 sense_b bli {top}")): assert t.count(x) == 1, x; t = t.replace(x, y)
        return t
    return f
PLANS["D3c"] = both(PLANS["D3b"], taps())
S.PLANS.update(PLANS | {"D2（しきい値 −1.5 V）": plan(True, -1.5), "D2（しきい値 −4 V）": plan(True, -4.0)})
CUT = {"故障なし": None, "3 番の線の開放": S.OPEN3, "Q1 の開放": S.Q1OPEN, "ゲートの線（R91）の開放": setr("R91", 1e9), "TMO の線の開放": C.D["dead"]("U2", 3)}
S.NEW.update({p: [("Q6 開放", sub(r"^MQ6 .*$", "*")), ("Q6 短絡（D-S）", add("Rq6 vbulk vsw 0.01")), ("Q6 短絡（G-S）", add("Rq6 vbulk fg 0.01")), ("Q6 短絡（G-D）", add("Rq6 vsw fg 0.01")),
                  *[(f"{r} {n}", setr(r, v)) for r in ("R90", "R91", "R32") + (("R21",) if p != "D1" else ()) + (("R93", "R94", "R95", "R96") if p[:2] == "D3" else ()) + (("R21B", "R91B") if p in ("D3b", "D3c") else ()) for n, v in (("開放", 1e9), ("短絡", .01))],
                  *([("D7 開放", sub(r"^DD7 .*$", "*")), ("D7 短絡", add("Rd7 loop fg 0.01"))] if p != "D1" else []),
                  *([("U11 の監視の出力の開放", sub(r"^XU110 .*$", "*")), ("U11 の監視の出力の L 短絡", add("Ru110 dis2 0 1")), ("TMO2 の開放", sub(r"^XU111 .*$", "*")), ("TMO2 の L 短絡", add("Ru111 tmo2 0 1")), ("C93 開放", setr("C93e", 1e9)), ("C93 短絡", add("Rc93s tim2 0 0.01")),
                     ("U11 の GND 開放（2 回路とも引けない）", both(sub(r"^XU110 .*$", "*"), sub(r"^XU111 .*$", "*")))] if p[:2] == "D3" else []),
                  *([("監視線 SENSE_L と VCC の短絡", add("Rcm1 sense_l vcc 0.01")), ("監視線 LOOP と GND の短絡", add("Rcm2 loop 0 0.01")), ("R22 開放", setr("R22", 1e9)), ("R22 短絡", setr("R22", .01))] if p in ("D3b", "D3c") else []),
                  *([("監視線 SENSE_B と VCC の短絡", add("Rcm3 sense_b vcc 0.01")), ("監視線 SENSE_L と SENSE_B の短絡", add("Rcm4 sense_l sense_b 0.01")), ("監視線 SENSE_B の開放", sub(r"^Rslb left sense_b .*$", "*")),
                     ("監視線 SENSE_L と GND の短絡", add("Rcm5 sense_l 0 0.01")), ("監視線 SENSE_B と GND の短絡", add("Rcm6 sense_b 0 0.01"))] if p == "D3c" else [])] for p in PLANS})   # 2 本の道が一緒に使う線と、前の一覧に抜けていた R22
def canon(n):
    """S.NEW・S.OLD の短い名前が check_entry3.py の長い名前（後ろに括弧の説明が付く）と同じ故障なら、長いほうを返す。"""
    return next((m for m, _ in C.D["F"] + C.G if m.startswith(n + "（")), n)
def names(p):
    """形 p の故障の一覧。同じ故障が 2 通りの名前で入らないようにする。"""
    return list((dict(C.D["F"] + C.G) | {canon(n): f for n, f in S.NEW[p]}).items())

def say(case, g):
    try: s = S.say(case, g)
    except KeyError: return "起動しない" if g.get("vmax", 9) < 1 else f"？ {g}"
    return s + (f"。{1e3*(g['toff']):.0f} ms 後に止まる" if case.startswith("J21") and g["vmax"] > 1 and g.get("toff") and g["vend"] < 1 else "")
def scenes():
    print("|形|故障|" + "|".join(S.CASES) + "|\n|---|---|" + "---|" * len(S.CASES))
    rows = [(p, n) for p in sys.argv[2:] or PLANS for n in CUT] + [(p, "3 番の線の開放") for p in S.PLANS if "しきい値" in p]
    R = dict(S.pmap(S.scene, [(p, CUT[n], c) for p, n in rows for c in S.CASES]))
    for p, n in rows: print(f"|{p}|{n}|" + "|".join(say(c, R[p, CUT[n], c]) for c in S.CASES) + "|", flush=True)

def stress():
    """FET の電流の山、切れるときの損失の積分、残るゲートの電圧。"""
    probe = both(sub(r"^MQ6 vsw fg vbulk ", "MQ6 vsw fg qs "), add("Vq vbulk qs 0\nBpw pw 0 V=(V(vbulk)-V(vsw))*I(Vq)"))
    m = lambda a, b: [f".meas tran ipk MAX i(vq) FROM={a} TO={b}", f".meas tran ppk MAX V(pw) FROM={a} TO={b}", f".meas tran e INTEG V(pw) FROM={a} TO={b}", f".meas tran vds MAX par('V(vbulk)-V(vsw)') FROM={a} TO={b}", ".meas tran vgon MAX par('V(vbulk)-V(fg)')"]
    case = lambda n: S.CASES[n][0]
    J = [("起動", C.ON, "20m", ("0", "19m"), None), ("左の短絡で切れるとき（3 番の線の開放）", C.ON + case("左の 5 V が 0.1 Ω で短絡"), "125m", ("118m", "124m"), S.OPEN3),
         ("左の 4 A 増で切れるとき（3 番の線の開放）", C.ON + case("左の負荷が 4 A 増える"), "140m", ("131m", "139m"), S.OPEN3), ("U1 の上側の短絡", C.ON + C.FET, "60m", ("39m", "59m"), None),
         ("降圧器の出口の短絡 50 mΩ", C.ON + C.SHORT, "60m", ("39m", "59m"), None), ("定常", C.ON, "60m", ("50m", "59m"), None)]
    for p in PLANS:
        for corner, k in (("公称", {}), ("悪い側", C.BAD)):
            for n, setup, stop, w, f in J:
                t = probe(PLANS[p](S.NET0(setup, stop, m(*w), step="0.5u" if n != "定常" else "5u", **k))); g = C.sim(f(t) if f else t)
                print(f"|{p}|{corner}|{n}|{g['ipk']:.1f} A|{g['vds']:.2f} V|{g['ppk']:.1f} W|{1e3*g['e']:.2f} mJ|{g['vgon']:.1f} V|", flush=True)

if __name__ == "__main__":
    mode = sys.argv[1]
    if mode == "scenes": scenes()
    if mode == "fet": print("|形|部品|場面|電流の山|D-S の山|損失の山|損失の積分|G-S の最大|\n|---|---|---|---:|---:|---:|---:|---:|"); stress()
    if mode == "all":
        p = (sys.argv + ["D2"])[2]; S.use(PLANS[p]); rows, cnt, bad, ok = C.faults(names(p))
        out = [f"# 第 3 案に {p}（止める線が切れても止まる形）を入れ、故障を 1 つ入れたとき（stop_gate.py all{'' if p == 'D2' else ' ' + p} の出力）", "", "審査前の計算。区分の決め方は check_entry3.py と同じ。右端は、部品が悪い側のときに 12 V を切り、PWR が L になってから J10 が 5.00 V を切るまでの時間。", "", "|区分（公称）|件数|", "|---|---:|", *[f"|{k}|{v}|" for k, v in cnt.items()], "", "|故障|区分|どうなるか|悪い側の余裕|", "|---|---|---|---:|"]
        for k in cnt: out += [f"|{a}|{b}|{c}|{'前から不許可' if not bad[a] else f'{bad[a][1]:.0f} µs'}|" for a, b, c in rows if b == k]
        (S.HERE / f"stop_gate_faults{'' if p == 'D2' else '_' + p.lower()}.md").write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n"); print("外れなし" if ok else "外れあり")
    for p in sys.argv[2:] or PLANS if mode in ("faults", "basics") else ():
        S.use(PLANS[p]); print(f"\n### {p}\n")
        if mode == "basics": print("外れなし" if C.basics() else "外れあり"); continue
        rows, cnt, bad, _ = C.faults([("なし（正常）", None)] + S.OLD + S.NEW[p]); print("\n|故障|区分|見え方|12 V を切ったときの余裕|\n|---|---|---|---:|")
        for a, b, c in rows: print(f"|{a}|{b}|{c}|{'前から不許可' if not bad[a] else f'{bad[a][1]:.0f} µs'}|")
