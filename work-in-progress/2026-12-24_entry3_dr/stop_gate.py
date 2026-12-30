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
    D3d: D3c の 2 本の線を、左の基板で分圧した後の電圧（ふだん約 2.7 V）にする。R50・R70 を左の基板へ移して 953 Ω にし、下側は 133 Ω + 887 Ω、C50・C70 は 22 nF（漏れに強くするため、分圧を約 1/10 の抵抗にする）。866 Ω はやめる。線が VCC に触れると電圧が上がるので、別の 2 回路の比較器 U12（LM393）が
        「高すぎ」（左で約 5.7 V に当たる所）と見て、左の監視の入力を L に引く。監視は「左が低い」と同じ道で止める。1 本だけ触れても、2 本とも触れても止まる。所有者の 2026-12-29 08:50 の条件（両側短絡の反例を解くこと）に向けた案
    D4: 左の 5 V を左の基板の上で判定し（LM393 と 1.225 V の基準 2 個、電源は左の 5 V）、J21 には「正常」の合図だけを逆向きの 2 本で渡す。D3d の漏れ・ずれ・起動時の反例（設計側の 2026-12-29 16:07）への答え。詳しい場面は left_local.py
    D5: D4 の 2 本の合図の、もう片側も見張る（A が GND、B が VCC に触れたら、その時点で止まる）。D4 に残る「A が GND、B が VCC へ同時に触れると止まらない」反例への答え。足す部品は LM393 1 個と抵抗 5 本
    python -B stop_gate.py lines [形…]    左の電圧を読む線 2 本の短絡・漏れ（両方いっぺんも）で止まるか
    python -B stop_gate.py loads [形…]    同じ線の漏れで、左の負荷が増える量と J21 の接触の抵抗を変えたとき、どこから止まるか
図（../2026-12-23_power_entry3/card.json）と stop_line.py は変えない。未採用・審査前。
FET の模型は onsemi FQP47P06/D（2022-05 Rev. 3）2・3 頁の表（2026-12-28 に目視）に寄せた簡単なもの（−60 V、VGS ±25 V、最大 26 mΩ、しきい値 −2.0〜−4.0 V、84 nC）。型番は比べるための仮の候補。
"""
import os, re, subprocess, sys, types
os.cpu_count = lambda: int(os.environ.get("JOBS", 4))                       # check_entry3.py の並べる数も JOBS に合わせる
import stop_line as S
C, sub, both, setr, add = S.C, S.sub, S.both, S.setr, S.add

SIM0 = C.sim
SIM0.__globals__["subprocess"] = types.SimpleNamespace(run=lambda *a, **k: subprocess.run(*a, **{**k, "timeout": 240}))   # 進まなくなった計算を 900 秒待たずに、下のなめらかな境目へ回す
def sim(t):
    """解けずに途中で止まった計算（まれな故障で起きる）だけ、誤差の設定を緩めてもう 1 回走らせる。
    それでも止まれば、比較器の「電源が 2 V を超えたら引ける」と出力の切り替わりの境目をなめらかにして走らせる（出力が自分の電源と短絡すると、境目で引く・離すを無限にくり返して止まるため）。240 秒で終わらない計算（刻み 0.1 µs で、ある時刻から進まなくなるもの）も同じ。まだ止まれば例外にする。"""
    end = re.search(r"^\.tran \S+ ([\d.]+)(\w*) ", t, re.M); mark = f"\n.meas tran solved FIND V(vbulk) AT={float(end[1]) * .9999:.6f}{end[2]}\n"     # 終わりまで解けたときだけ出る
    edge = "*(V(q)>0.5 ? 1 : 0)*(V(vcc)>2 ? 1 : 0)"; assert t.count(edge) == 1; soft = t.replace(edge, "/(1+exp(-(V(q)-0.5)/10m))/(1+exp(-(V(vcc)-2)/50m))")
    slow = False
    for u, opt in ((t, ""), (t, ".options reltol=0.003 abstol=1e-9 vntol=1e-5\n"), (soft, "")):
        if slow and u is t: continue
        try: g = SIM0(u.replace("\n.tran ", mark + opt + ".tran ", 1))
        except RuntimeError: continue
        except subprocess.TimeoutExpired: slow = True; continue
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
def window(pick=4.7e3, ref=47e3, fb=220e3, top=953, tap=133, low=887, cap=22e-9):
    """D3d。ali・bli が J21 を通る線（分圧の後）、ali2・bli2 が監視の比較器の入力。U12 は、線が高すぎるときに ali2・bli2 を L に引き、基準も下げて、離れにくくする。"""
    def f(t):
        t = taps(0, top)(t)
        for a, b in (("RR51 ali 0 10200.0", f"RR51 ali ato {tap}\nRR51B ato 0 {low}"), ("RR71 bli 0 10200.0", f"RR71 bli bto {tap}\nRR71B bto 0 {low}"), ("XU20 ali alf ", "XU20 ali2 alf "), ("XU70 bli blf ", "XU70 bli2 blf "), ("XU110 bli blf ", "XU110 bli2 blf ")): assert t.count(a) == 1, a; t = t.replace(a, b)
        t = both(*(sub(rf"^CC{n}0 C{n}0x 0 .*$", f"CC{n}0 C{n}0x 0 {cap}") for n in (5, 7)))(t)
        return add("\n".join(f"RR{n} {x}li {x}li2 {pick}\nRR{n + 1} {v} {x}of {ref}\nRR{n + 2} {x}of {x}li2 {fb}\nXU12{i} {x}to {x}of {x}li2 vbulk CMP" for i, (x, n, v) in enumerate((("a", 101, "vref"), ("b", 111, "vrefb")))))(t)
    return f
PLANS["D3d"] = both(PLANS["D3b"], window())
def local(top=2980, low=1e3, vr=1.225, rr=2200, hys=1e6, pu=4700, bu=1500, bd=3900, ser=2200, cap=2.2e-9):
    """D4。左の 5 V は左の基板の上で判定し、J21 には「正常」の合図を逆向きの 2 本（la: 正常で L、lb: 正常で H）で渡す。
    la は開放と VCC への短絡で、lb は開放と GND への短絡で「異常」に見える。da・db が左の分圧、rfa・rfb が左の 1.225 V の基準。右の比較器は、合図が 2.5 V より上か下かだけを見る。
    la の引上げは VBULK から取る。右の 5 V から取ると、切った後に 5 V が落ちて la が L（正常）に見え、もう一度入ってしまう。
    同じことが、線どうしや線と VCC の短絡で起きないように、待ち時間を戻す条件に右の 5 V の監視を足し（U8 の空いた入力へ av_n）、bli は右の 5 V より上がらないようにする（D8）。"""
    def f(t):
        m = re.search(r"^Rsl left sense_l (\S+)$", t, re.M); q = 1e9 if float(m[1]) > 1e6 else .05; j = 1e9 if float(re.search(r"^Rj21 vcc left (\S+)$", t, re.M)[1]) > 1e6 else .05
        for x, y in ((m[0], f"Rsl la sla {q}\nRslb lb slb {j}"), ("RR50 sense_l ali 9530.0", f"RR50 left da {top}"), ("RR51 ali 0 10200.0", f"RR51 da 0 {low}"), ("RR70 sense_l bli 9530.0", f"RR70 left db {top}"), ("RR71 bli 0 10200.0", f"RR71 db 0 {low}"),
                     ("XU81 al_n al_n al_n al_n left_ok", "XU81 al_n av_n al_n al_n left_ok"), ("RR53 al_n alf ", "RR53 al_n ali "), ("XU20 ali alf ", "XU20 alf ali ")): assert t.count(x) == 1, x; t = t.replace(x, y)
        t = both(*(sub(rf"^CC{n}0 C{n}0x 0 .*$", f"CC{n}0 C{n}0x 0 {cap}") for n in (5, 7)))(t)
        return add("\n".join([".subckt REF12 k a", f"Bz k a I=max(0,V(k,a)-{vr})/0.3", ".ends", f"RR121 left rfa {rr}", "XU12 rfa 0 REF12", f"RR122 left rfb {rr}", "XU13 rfb 0 REF12",
                              "RR123 rfa ra2 1k", f"RR124 la ra2 {hys:g}", "XU140 da ra2 la left CMP", "RR125 db db2 0.01", f"RR126 lb db2 {hys:g}", "XU141 rfb db2 lb left CMP", f"RR127 left lb {bu}",
                              f"RR128 vbulk sla {pu}", f"RR132 sla 0 {pu}", f"RR129 sla ali {ser}", f"RR130 slb 0 {bd}", f"RR131 slb bli {ser}", "DD8 bli vcc DS"]))(t)
    return f
PLANS["D4"] = both(PLANS["D3b"], local())
def ends(rs=787, lo=(78700, 10000), hi=(2490, 10000)):
    """D5。D4 の 2 本の合図に、もう片側の見張りを足す。A の正常を 0 V 近くから約 1.6 V へ上げ（左の基板の直列 rs）、2 回路の比較器 U15（LM393、VBULK）で「A が低すぎる」（VBULK の約 0.113 倍より下）と「B が高すぎる」（VCC の約 0.80 倍より上）を見て、
    その組の右の 5 V の監視の入力（avi・bvi）を L に引く。監視は「5 V が低い」と同じ道で、許可を落とし、待ち時間の後に 5 V を止める。線が GND・VCC のどちらに触れても、触れた時点で止まる。"""
    return both(sub(r"^Rsl la sla (\S+)$", rf"Rsl las sla \1\nRR141 la las {rs}"), add("\n".join([f"RR142 vbulk alo {lo[0]}", f"RR143 alo 0 {lo[1]}", f"RR144 vcc bhi {hi[0]}", f"RR145 bhi 0 {hi[1]}", "XU150 alo ali avi vbulk CMP", "XU151 bli bhi bvi vbulk CMP"])))
PLANS["D5"] = both(PLANS["D4"], ends())
S.PLANS.update(PLANS | {"D2（しきい値 −1.5 V）": plan(True, -1.5), "D2（しきい値 −4 V）": plan(True, -4.0)})
def touch(line, node, ohm=.01): return add(f"Rtc{line}{node} {line} {node} {ohm:g}")
SPLIT = "D3b", "D3c", "D3d", "D4", "D5"
def lines(p): return {"D3d": ("ali", "bli"), "D4": ("sla", "slb"), "D5": ("sla", "slb")}.get(p) or ("sense_l", "sense_l" if p in ("D3", "D3b") else "sense_b")
LINES4 = {"SENSE_B と VCC の短絡": touch("slb", "vcc"), "SENSE_L と SENSE_B の短絡": touch("sla", "slb"), "SENSE_B の開放": sub(r"^Rslb lb slb .*$", "*"), "SENSE_L と GND の短絡": touch("sla", "0"), "SENSE_B と GND の短絡": touch("slb", "0"), "SENSE_L と VBULK の短絡": touch("sla", "vbulk"), "SENSE_B と VBULK の短絡": touch("slb", "vbulk")}
LINES = {"SENSE_L と VCC の短絡": touch("ali", "vcc"), "SENSE_B と VCC の短絡": touch("bli", "vcc"), "SENSE_L と SENSE_B の短絡": touch("ali", "bli"), "SENSE_B の開放": sub(r"^Rslb left sense_b .*$", "*"), "SENSE_L と GND の短絡": touch("ali", "0"), "SENSE_B と GND の短絡": touch("bli", "0")}
def bias(p, i=.4e-6):
    """監視の比較器の入力から流れ出る電流（LM339・LM393 とも最大 −400 nA。TI SLCS006Z の 10 頁・SLCS005AH の 8 頁）。組 B の線は U7 と U11 の 2 つの入力が受ける。"""
    a, b = ("ali2", "bli2") if p == "D3d" else ("ali", "bli"); return add(f"Ibi1 0 {a} {i:g}\nIbi2 0 {b} {2 * i:g}")
def shorts(p):
    """線の短絡と漏れ。片方だけと、2 本いっぺん。"""
    a, b = lines(p); two = lambda x, o: both(touch(a, x, o), touch(b, x, o)) if a != b else touch(a, x, o)
    out = {"なし": None, **{f"A–{x} 0.01 Ω": touch(a, x.lower() if x != "GND" else "0") for x in ("VCC", "GND")}, **{f"B–{x} 0.01 Ω": touch(b, x.lower() if x != "GND" else "0") for x in ("VCC", "GND")}, "A–VCC と B–GND": both(touch(a, "vcc"), touch(b, "0")), "A–GND と B–VCC": both(touch(a, "0"), touch(b, "vcc")), "A–B": touch(a, b)}
    return out | {"A–B と VCC": both(touch(a, b), touch(a, "vcc"))} | {f"2 本とも VCC {o:g} Ω": two("vcc", o) for o in (.01, 1, 10, 100, 1e3, 3e3, 1e4, 3e4, 5e4, 7e4, 1e5, 2e5, 1e6)}
CUT = {"故障なし": None, "3 番の線の開放": S.OPEN3, "Q1 の開放": S.Q1OPEN, "ゲートの線（R91）の開放": setr("R91", 1e9), "TMO の線の開放": C.D["dead"]("U2", 3)}
S.NEW.update({p: [("Q6 開放", sub(r"^MQ6 .*$", "*")), ("Q6 短絡（D-S）", add("Rq6 vbulk vsw 0.01")), ("Q6 短絡（G-S）", add("Rq6 vbulk fg 0.01")), ("Q6 短絡（G-D）", add("Rq6 vsw fg 0.01")),
                  *[(f"{r} {n}", setr(r, v)) for r in ("R90", "R91", "R32") + (("R21",) if p != "D1" else ()) + (("R93", "R94", "R95", "R96") if p in SPLIT + ("D3",) else ()) + (("R21B", "R91B") if p in SPLIT else ()) for n, v in (("開放", 1e9), ("短絡", .01))],
                  *([("D7 開放", sub(r"^DD7 .*$", "*")), ("D7 短絡", add("Rd7 loop fg 0.01"))] if p != "D1" else []),
                  *([("U11 の監視の出力の開放", sub(r"^XU110 .*$", "*")), ("U11 の監視の出力の L 短絡", add("Ru110 dis2 0 1")), ("TMO2 の開放", sub(r"^XU111 .*$", "*")), ("TMO2 の L 短絡", add("Ru111 tmo2 0 1")), ("C93 開放", setr("C93e", 1e9)), ("C93 短絡", add("Rc93s tim2 0 0.01")),
                     ("U11 の GND 開放（2 回路とも引けない）", both(sub(r"^XU110 .*$", "*"), sub(r"^XU111 .*$", "*")))] if p in SPLIT + ("D3",) else []),
                  *([("監視線 SENSE_L と VCC の短絡", add(f"Rcm1 {lines(p)[0]} vcc 0.01")), ("監視線 LOOP と GND の短絡", add("Rcm2 loop 0 0.01")), ("R22 開放", setr("R22", 1e9)), ("R22 短絡", setr("R22", .01))] if p in SPLIT else []),
                  *([("監視線 SENSE_B と VCC の短絡", add("Rcm3 sense_b vcc 0.01")), ("監視線 SENSE_L と SENSE_B の短絡", add("Rcm4 sense_l sense_b 0.01")), ("監視線 SENSE_B の開放", sub(r"^Rslb left sense_b .*$", "*")),
                     ("監視線 SENSE_L と GND の短絡", add("Rcm5 sense_l 0 0.01")), ("監視線 SENSE_B と GND の短絡", add("Rcm6 sense_b 0 0.01"))]  if p == "D3c" else []),
                  *([(f"監視線 {n}", f) for n, f in LINES.items() if n in ("SENSE_B と VCC の短絡", "SENSE_L と SENSE_B の短絡", "SENSE_B の開放", "SENSE_L と GND の短絡", "SENSE_B と GND の短絡")] + [(f"{r} {n}", setr(r, v)) for r in ("R51B", "R71B", "R101", "R102", "R103", "R111", "R112", "R113") for n, v in (("開放", 1e9), ("短絡", .01))]
                    + [(f"U12 の {x} 側の出力の{n}", f) for x, i, o in (("A", 0, "ali2"), ("B", 1, "bli2")) for n, f in (("開放", sub(rf"^XU12{i} .*$", "*")), ("L 短絡", add(f"Ru12{i} {o} 0 1")), ("VBULK 短絡", add(f"Ru12{i} {o} vbulk 1")))]
                    + [("U12 の GND 開放（2 回路とも引けない）", both(sub(r"^XU120 .*$", "*"), sub(r"^XU121 .*$", "*")))] if p == "D3d" else []),
                  *([(f"監視線 {n}", f) for n, f in LINES4.items()] + [(f"{r} {n}", setr(r, v)) for r in ("R121", "R122", "R123", "R124", "R126", "R127", "R128", "R129", "R130", "R131", "R132") for n, v in (("開放", 1e9), ("短絡", .01))]
                    + [(f"左の基準 {x} の{n}", f) for x, i, o in (("A", 2, "rfa"), ("B", 3, "rfb")) for n, f in (("開放", sub(rf"^XU1{i} .*$", "*")), ("短絡", add(f"Rr1{i} {o} 0 1")))]
                    + [(f"U14 の {x} 側の出力の{n}", f) for x, i, o in (("A", 0, "la"), ("B", 1, "lb")) for n, f in (("開放", sub(rf"^XU14{i} .*$", "*")), ("L 短絡", add(f"Ru14{i} {o} 0 1")), ("左の 5 V 短絡", add(f"Ru14{i} {o} left 1")))]
                    + [("U14 の GND 開放（2 回路とも引けない）", both(sub(r"^XU140 .*$", "*"), sub(r"^XU141 .*$", "*"))), ("U14 の 2 回路とも L 短絡", add("Ru142 la 0 1\nRu143 lb 0 1")), ("D8 開放", sub(r"^DD8 .*$", "*")), ("D8 短絡", add("Rd8 bli vcc 0.01"))] if p in ("D4", "D5") else []),
                  *([(f"{r} {n}", setr(r, v)) for r in ("R141", "R142", "R143", "R144", "R145") for n, v in (("開放", 1e9), ("短絡", .01))]
                    + [(f"U15 の {x} 側の出力の{n}", f) for x, i, o in (("A", 0, "avi"), ("B", 1, "bvi")) for n, f in (("開放", sub(rf"^XU15{i} .*$", "*")), ("L 短絡", add(f"Ru15{i} {o} 0 1")), ("VBULK 短絡", add(f"Ru15{i} {o} vbulk 1")))]
                    + [("U15 の GND 開放（2 回路とも引けない）", both(sub(r"^XU150 .*$", "*"), sub(r"^XU151 .*$", "*")))] if p == "D5" else [])] for p in PLANS})   # 2 本の道が一緒に使う線と、前の一覧に抜けていた R22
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

def both_lines():
    P = {p: shorts(p) for p in sys.argv[2:] or ["D3b", "D3c", "D3d"]}; J = [(p, f, c) for p in P for f in P[p].values() for c in ("故障の前のまま", *list(S.CASES)[1:])]; S.CASES["故障の前のまま"] = ("", "300m", set())
    R = dict(S.pmap(S.scene, J)); print("|形|線|左は正常のまま|左が 0.1 Ω で短絡|左の負荷が 4 A 増える|\n|---|---|---|---|---|")
    for p in P:
        for n, f in P[p].items():
            g = R[p, f, "故障の前のまま"]; q = "5 V が出たまま、許可は " + ("H" if g["pmax"] > 2.5 else "**L**") if g["vend"] > 1 else f"許可は L で、5 V も止まる（山 {g['vmax']:.2f} V）" if g["pmax"] < 2.5 else f"**許可が H で止まる** {g}"
            print(f"|{p}|{n}|{q}|" + "|".join(say(c, R[p, f, c]) if R[p, f, c].get("toff") or R[p, f, c]["vend"] > .5 else "40 ms より前に止まっている" for c in list(S.CASES)[1:3]) + "|", flush=True)

def loads():
    P = sys.argv[2:] or ["D3b", "D3c", "D3d"]; A = (3, 3.5, 4, 4.25, 4.5, 5, 6); Z = (.1, .2, .3, .5, 1)
    for a in A: S.CASES[f"+{a} A"] = (f"\nBov left 0 I={a}*min(1,max(0,V(left))/4)*(time>40m ? 1 : 0)", "300m", set())
    for z in Z: S.CASES[f"J21 {z} Ω"] = ("", "300m", set())
    K = [*(f"+{a} A" for a in A), *(f"J21 {z} Ω" for z in Z)]; F = {p: {n: f for n, f in shorts(p).items() if n == "なし" or n.startswith("2 本とも")} | {"入力の電流が最大": bias(p)} for p in P}
    bad = lambda f, c: both(*(x for x in (f, sub(r"^Rj21 vcc left \S+$", f"Rj21 vcc left {c[4:-2]}") if c[0] == "J" else None) if x)) if f or c[0] == "J" else None
    J = {(p, n, c): (p, bad(f, c), c) for p in P for n, f in F[p].items() for c in K}; R = dict(S.pmap(S.scene, J.values()))
    print("|形|線|" + "|".join(K) + "|\n|---|---|" + "---|" * len(K))
    for p in P:
        for n in F[p]: print(f"|{p}|{n}|" + "|".join("止まる" if (g := R[J[p, n, c]])["vend"] < .5 else f"**左 {g['lend']:.2f} V**" for c in K) + "|", flush=True)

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
    if mode == "lines": both_lines()
    if mode == "loads": loads()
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
