"""監視 2 組の回路に故障を 1 つずつ入れ、禁止されるべき状態で PWR が H に残るかを見る。結果は faults.md。

    python -B check_dual.py        （ngspice 42、4 コアで約 4 分）

降圧器とコイルの模型は ../2026-12-22_power_buck/check_hold.py。監視の部品だけを build_dual.py の配線に替える。
見ないもの: 2 つ以上の同時の故障（論理の表だけで数える）、PWR_A と PWR_B を受ける側の故障、雑音、実際の基板の配線。
"""
import concurrent.futures as cf, itertools, os, re
from pathlib import Path
from runpy import run_path

HERE = Path(__file__).resolve().parent
hold = run_path(str(HERE.parent / "2026-12-22_power_buck/check_hold.py")); E = hold["E"]; sim = hold["sim"]
card = run_path(str(HERE / "build_dual.py"))["card"]()
P = {c["ref"]: c for c in card["components"]}
E["PART"].clear(); E["PART"].update({r: c for r, c in P.items() if r not in ("U8", "U5")})
gate = {u: {k: v.lower() for k, v in P[u]["pins"].items()} for u in ("U8", "U5")}
NOR = "\n.subckt NOR4 a b c d y vcc\nBy y0 0 V=(V(a)<V(vcc)/2 && V(b)<V(vcc)/2 && V(c)<V(vcc)/2 && V(d)<V(vcc)/2) ? V(vcc) : 0\nRy y0 y 60\nCy y 0 50p\n.ends\n" + "\n".join(
    f"X{u}{i} {g[a]} {g[b]} {g[c]} {g[d]} {g[y]} {g['14']} NOR4" for u, g in gate.items() for i, (a, b, c, d, y) in enumerate((("2", "3", "4", "5", "1"), ("9", "10", "11", "12", "13")))
) + "\nBrx rx 0 V=(V(pwr_a)>V(vcc)/2 && V(pwr_b)>V(vcc)/2) ? V(vcc) : 0\nRrx rx pwr 10\n"   # 受ける側は両方を要求する

# ---- 1. しきい値（0〜50 ℃、部品の上下限の全組み合わせ） ----
def trip(ch, vref, dref, tol, vos=4e-3, ib=400e-9, vcc=5.13):
    """(下降の最小, 中心, 最大), (上昇の …)。ib は両方の入力から流れ出る。"""
    base = {"AR": 40, "AV": 45, "AL": 50}[ch]; v = lambda i: E["val"](f"R{base+i}"); out = []
    for o in (.2, vcc):                                   # 良い = L のときが下降、不許可 = H のときが上昇
        f = lambda s, w, i, j, a, b: ((lambda r: r + (o - r) * v(2) / (v(2) + v(3)) + j * ib * v(2) + w * vos)(vref + s * dref)) * (1 + v(0) * (1 + a * tol) / (v(1) * (1 + b * tol))) - i * ib * v(0)
        x = [f(*c) for c in itertools.product((-1, 1), (-1, 1), (0, 1), (0, 1), (-1, 1), (-1, 1))]
        out.append((min(x), f(0, 0, 0, 0, 0, 0), max(x)))
    return out
D25 = 2.5e-3 + 2.5 * 100e-6 * 25 + 2e-3
R = trip("AR", 5.0, E["DREF"], E["T1"]); L = trip("AL", 2.5, D25, E["T01"]); V = trip("AV", 2.5, D25, E["T01"])

# ---- 2. 論理だけ: 片方の組の 3 本がどんな値でも、もう片方が不許可なら PWR は L ----
pwr = lambda a, b, pf: int(not any(a) and not pf) & int(not any(b) and not pf)   # どれも良いとき 0
for bad in itertools.product((0, 1), repeat=3):
    for stuck in itertools.product((0, 1), repeat=3):
        assert not any(bad) or pwr(stuck, bad, 0) == pwr(bad, stuck, 0) == 0

# ---- 3. 故障 ----
sub = lambda pat, rep: lambda t: _sub(pat, rep, t)
def _sub(pat, rep, t):
    t, k = re.subn(pat, rep, t, flags=re.M); assert k, pat; return t
def add(line): return lambda t: t.replace("\n.options", f"\n{line}\n.options", 1)
def both(*fs):
    def f(t):
        for g in fs: t = g(t)
        return t
    return f
setr = lambda r, v: sub(rf"^(R{r} \S+ \S+) \S+$", rf"\g<1> {v}")
node = lambda s: "0" if s == "GND" else s.lower()
CH = {("U2", 0): "AL", ("U2", 1): "AV", ("U2", 2): "AR", ("U2", 3): "TMO", ("U7", 0): "BL", ("U7", 1): "BV", ("U7", 2): "BR", ("U7", 3): "PF"}
def dead(u, i): return both(sub(rf"^(X{u}{i} \S+ \S+) \S+", rf"\g<1> dead{u}{i}"), add(f"Rd{u}{i} dead{u}{i} 0 1G"))
def low(u, i):
    def f(t): return add(f"Rk{u}{i} {re.search(rf'^X{u}{i} \S+ \S+ (\S+)', t, re.M)[1]} 0 1")(t)
    return f
def nosup(u): return both(sub(rf"^(X{u}\d \S+ \S+ \S+) \S+ CMP", rf"\g<1> {u}v CMP"), add(f"R{u}v {u}v 0 1k"))
def ref25(x, v): return both(sub(rf"^(X{x} \S+ \S+) REF25$", r"\g<1> REF25X"), add(f".subckt REF25X k a\nBz k a I=max(0,V(k,a)-{v})/0.3\n.ends"))
def ref5(x, v): return both(sub(rf"^(X{x} \S+ \S+ \S+) LT5$", r"\g<1> LT5X"), add(f".subckt LT5X vin gnd out\nBv o 0 V=min({v},max(0,V(vin)-1.5))\nRo o out 0.1\n.ends"))
F = [("なし（正常）", None)]
for (u, i), n in CH.items(): F += [(f"{u} {n} の出力の開放", dead(u, i)), (f"{u} {n} の出力が L に短絡", low(u, i))]
for u in ("U2", "U7"):
    F += [(f"{u} の無給電・挿し忘れ", nosup(u)), (f"{u} の GND 開放（出力が全部 H とした場合）", both(*(dead(u, i) for i in range(4)))), (f"{u} の GND 開放（出力が全部 L とした場合）", both(*(low(u, i) for i in range(4))))]
for x, r in (("U3", "VREF"), ("U10", "VREFB")): F += [(f"{x} の開放", sub(rf"^X{x} .*$", "*")), (f"{x} の短絡", add(f"Rs{x} {r.lower()} 0 0.1")), (f"{x} が 5% 低い", ref25(x, 2.375)), (f"{x} が 5% 高い", ref25(x, 2.625))]
for x in ("U6", "U9"): F += [(f"{x} が {v} V", ref5(x, v)) for v in (0, 4.90, 4.97, 5.03, 5.10)]
MON = [r for r in P if re.fullmatch(r"R(4\d|5[0-4]|6\d|7[0-4])", r)] + "R5 R6 R7 R8 R15 R18 R19 R20 R31 R32 R33 R34 R35 R36".split()
F += [(f"{r} 開放（{P[r]['role']}）", setr(r, 1e9)) for r in MON] + [(f"{r} 短絡（{P[r]['role']}）", setr(r, .01)) for r in MON]
F += [(f"{r} 短絡（{P[r]['role']}）", add(f"Rs{r} {node(P[r]['pins']['1'])} {node(P[r]['pins']['2'])} 0.01")) for r in ["C7", "C10"] + [f"C{b}" for b in (40, 45, 50, 60, 65, 70)]]
# U8・U5 の出力を外し、100k の引き下げだけ、または H・L に固着させる
def gout(u, y, how):
    n = gate[u][y]; i = 0 if y == "1" else 1
    return both(sub(rf"^(X{u}{i} \S+ \S+ \S+ \S+) \S+ ", rf"\g<1> dead_{n} "), add(f"Rd_{n} dead_{n} 0 1G" + {"開放": "", "H": f"\nRh_{n} {n} vcc 1", "L": f"\nRh_{n} {n} 0 1"}[how]))
for u in ("U8", "U5"):
    F += [(f"{u} の挿し忘れ・無給電", sub(rf"^X{u}\d .*$", "*")), (f"{u} の GND 開放（出力が全部 H とした場合）", both(gout(u, "1", "H"), gout(u, "13", "H")))]
    F += [(f"{u} {P[u]['pins'][y]} の出力" + {"開放": "の開放", "H": "が H に固着", "L": "が L に固着"}[h], gout(u, y, h)) for y in ("1", "13") for h in ("開放", "H", "L")]
F += [("Q1 開放", sub(r"^QQ1 .*$", "*")), ("Q1 短絡", add("Rq1s en 0 1")), ("Q2 開放", sub(r"^QQ2 .*$", "*")), ("Q2 短絡", add("Rq2s timer 0 1"))]
F += [(f"監視線 {s} の開放", {s}) for s in ("SENSE_R", "SENSE_L", "LOOP")]

end = E["end"]; N = hold["net"]
BACK = "Vadp adp0 0 PWL(0 0 0.1m 12 1 12)\nSadp adp0 adp ctl 0 SWM\n.model SWM SW(RON=0.01 ROFF=1e7 VT=0.5 VH=0)\nVctl ctl 0 PWL(0 1 40m 1 40.001m 0 48m 0 48.001m 1)"
def scen(f):
    c = f if isinstance(f, set) else set(); g = f if callable(f) else lambda t: t; o = {}
    ON = E["ON"]
    o["n"] = sim(g(N(ON, "40m", [*end("39m", "vcc", "j10", "left", "pwr", "pwr_a", "pwr_b")], step="10u", contact=c)))
    o["mid"] = sim(g(N(ON, "40m", end("39m", "j10", "pwr"), step="10u", wiper=6000, contact=c)))
    o["lo"] = sim(g(N(ON, "40m", end("39m", "j10", "pwr"), step="10u", wiper=10000, contact=c))) if o["mid"]["pwrend"] > .5 else o["mid"]   # 5.02 V で L なら 4.98 V でも L
    o["left"] = sim(g(setr("j21", .23)(N(ON, "130m", [*end("59m", "left", "pwr"), *end("129m", "vcc")], step="10u", contact=c))))
    o["j21"] = sim(g(N(ON, "130m", [".meas tran vmax MAX V(vcc)", ".meas tran pmax MAX V(pwr)", *end("129m", "vcc")], step="10u", contact=c | {"VCC", "SENSE_L", "LOOP"})))
    o["cut"] = sim(g(N(BACK, "70m", [".meas tran pb FIND V(pwr) AT=39m", ".meas tran tp WHEN V(pwr)=1 FALL=1 TD=40m", ".meas tran tj WHEN V(j10)=5.0 FALL=1 TD=40m",
        ".meas tran back WHEN V(pwr)=2.5 RISE=1 TD=40.1m", ".meas tran jb FIND V(j10) WHEN V(pwr)=2.5 RISE=1 TD=40.1m", ".meas tran lb FIND V(left) WHEN V(pwr)=2.5 RISE=1 TD=40.1m"], contact=c)))
    return o
def judge(o):
    H = lambda d: d.get("pwrend", 0) > 2.5
    bad, note = [], []; n, lo, mid, left, j, cut = (o[k] for k in ("n", "lo", "mid", "left", "j21", "cut"))
    if H(lo): bad.append(f"J10 {lo['j10end']:.3f} V で PWR が H")
    elif H(mid): bad.append(f"J10 {mid['j10end']:.3f} V で PWR が H")
    if H(left): bad.append(f"左 {left['leftend']:.2f} V で PWR が H")
    if j["pmax"] > 2.5: bad.append("J21 が抜けていても PWR が H")
    if cut["pb"] > 2.5:
        if "tp" not in cut or cut.get("tj", 9) < cut["tp"]: bad.append("12 V の遮断で、J10 が 5.00 V を切っても PWR が H")
        elif cut["tj"] - cut["tp"] < 200e-6: note.append(f"12 V の遮断から J10 が 5.00 V を切るまでの余裕が {1e6*(cut['tj']-cut['tp']):.0f} µs に減る")
    if "jb" in cut and (cut["jb"] < 5.0 or cut["lb"] < 4.75): bad.append(f"復帰のとき J10 {cut['jb']:.3f}・左 {cut['lb']:.3f} V で PWR が H")
    if left["vccend"] > 1: note.append("左が低いまま右の給電が続く")
    if j["vmax"] > 1: note.append("J21 が抜けていても右に 5 V が出る" + ("（後で止まる）" if j["vccend"] < 1 else ""))
    if bad: return "危険", "。".join(bad + note)
    if n["vccend"] < 1: return "安全側", "降圧器が動かない"
    if not H(n): return "安全側", "PWR が L のまま。" + ("組の合否が食い違うので分かる" if (n["pwraend"] > 2.5) != (n["pwrbend"] > 2.5) else "組の合否は食い違わない")
    return ("余裕が減る", "。".join(note)) if note else ("気づけない", "PWR は正しく動くが、正常な個体と見分けが付かない")

def stop(wiper):
    """降圧器だけが止まる。PWR が L になってから 10.5 µs 後の J10（悪い側）。"""
    k = dict(L=10, cj=470, ej=50, e3=50, eb=200, tol=.8, sat=.7, ij=.6, wiper=wiper)
    m = lambda t: [".meas tran v0 FIND V(vcc) AT=39.99m", ".meas tran pb FIND V(pwr) AT=39.99m", ".meas tran tp WHEN V(pwr)=2.5 FALL=1 TD=40m", ".meas tran vp FIND V(j10) WHEN V(pwr)=2.5 FALL=1 TD=40m"] + ([f".meas tran v FIND V(j10) AT={t}", f".meas tran l FIND V(left) AT={t}"] if t else [])
    s = E["ON"] + hold["STOP"]; a = sim(N(s, "40.4m", m(None), step="0.1u", **k))
    return a | sim(N(s, "40.4m", m(a["tp"] + 10.5e-6), step="0.1u", **k)) if a["pb"] > 2.5 else a

# コイルの手前の監視のしきい値が一番低い個体。上の分圧の抵抗を小さくして、2 組とも計算の下限まで下げる
LOW = 1e4 * (1 - (V[0][1] - V[0][0]) / (V[0][1] - V[0][1] / 2))
lowv = both(*(sub(rf"^(RR{r} \S+ \S+) \S+(.*)$", rf"\g<1> {LOW:.0f}") for r in (45, 65)))
def pf_low(n):
    """断予告の側の故障と、しきい値の一番低い個体が重なったとき。(名前, PWR が L になるときの J10, J10 が 5.00 V を切るまでの余裕 [µs])"""
    r = sim(lowv(dict(F)[n](N(BACK, "48m", [".meas tran tp WHEN V(pwr)=2.5 FALL=1 TD=40m", ".meas tran jp FIND V(j10) WHEN V(pwr)=2.5 FALL=1 TD=40m", ".meas tran tj WHEN V(j10)=5.0 FALL=1 TD=40m"], step="1u"))))
    return n, r["jp"], 1e6 * (r["tj"] - r["tp"])

if __name__ == "__main__":
    base_net = E["netlist"]; E["netlist"] = lambda setup, *a, **k: base_net(NOR + setup, *a, **k)
    show = lambda t: " / ".join(f"{v:.4f}" for v in t)
    print("しきい値 [V]（最小 / 中心 / 最大）"); [print(f"  {n}: 下降 {show(t[0])}、上昇 {show(t[1])}") for n, t in (("J10", R), ("コイルの手前", V), ("左", L))]
    assert R[0][0] - E["RIP"] / 2 >= 5.0 and R[1][2] <= E["J10_MEAN"] and L[0][0] >= 4.75 and L[1][2] <= E["LEFT_MIN"], (R, L, E["J10_MEAN"], E["LEFT_MIN"])
    with cf.ThreadPoolExecutor(os.cpu_count()) as ex:
        stops = list(ex.map(stop, (E["W"], 2600, 3200, 3600)))
        res = list(ex.map(lambda f: (f[0], *judge(scen(f[1]))), F)); base = scen(None)
        lows = list(ex.map(pf_low, [r[0] for r in res if "12 V の遮断から" in r[2]]))   # 断予告が効かなくなる故障すべて
    for n, j, t in lows: print(f"  しきい値の一番低い個体で {n}: PWR が L のとき J10 {j:.3f} V、5.00 V まで {t:.1f} µs")
    assert lows and all(j >= 5.0 and t > 0 for _, j, t in lows)
    assert res[0][1] == "気づけない", (res[0], base); rows = res[1:]
    assert not [r for r in rows if r[1] == "危険"]
    order = ["危険", "余裕が減る", "安全側", "気づけない"]; cnt = {k: sum(r[1] == k for r in rows) for k in order}
    print(f"故障 {len(rows)} 件: " + "、".join(f"{k} {v}" for k, v in cnt.items())); print("正常:", base["n"], base["cut"])
    for g in stops: print("停止:", g)
    out = ["# 監視 2 組に故障を 1 つ入れたとき（check_dual.py の出力）", "", "審査前の計算。模型は簡単なもので、実物の試験の代わりにはならない。", "", "|区分|件数|", "|---|---:|", *[f"|{k}|{v}|" for k, v in cnt.items()], "", "|故障|区分|どうなるか|", "|---|---|---|"]
    for k in order: out += [f"|{a}|{b}|{c}|" for a, b, c in rows if b == k]
    (HERE / "faults.md").write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n")
    for r in rows:
        if r[1] in ("危険", "余裕が減る"): print(" ", *r)
