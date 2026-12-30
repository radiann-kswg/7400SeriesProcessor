"""D4（stop_gate.py の local。左の 5 V を左の基板の上で判定し、「正常」の合図を逆向きの 2 本で渡す形）の検査。ngspice。審査前・未採用。

    python -B left_local.py run     運転中: 線の漏れ・短絡 × 左の負荷の増え方。許可（RX）が落ちる時刻と、左が 4.75 V を切る時刻を比べる
    python -B left_local.py cold    投入の前からの故障: 左が 4.75 V に届かないとき、RX が一瞬でも H になるか（刻み 0.5 µs）
    python -B left_local.py corner  左の判定の誤差（基準・抵抗・比較器）を同じ向きに重ねたとき
    python -B left_local.py ramp    12 V をゆっくり入れたとき、一度落として戻したとき
    python -B left_local.py again   禁止の後に、許可が上がり直すか
    python -B left_local.py pair    A が GND へ、B が VCC へ、別々の抵抗で同時に触れたとき（D4 に残る反例。D5 の確かめ）
    最後に形の名前を付けると、その形だけ（既定は D4 と D3d）。
"""
import re
import sys
import stop_gate as G
S, C, add, both, sub = G.S, G.C, G.add, G.both, G.sub
PAIR = {"D3d": ("ali", "bli"), "D4": ("sla", "slb"), "D5": ("sla", "slb")}
def leak(p, a, b, ab=None, cold=False):
    """線 A を a = (相手, Ω)、線 B を b へ、ab なら A と B を ab Ω でつなぐ。cold でなければ 40 ms から。"""
    r = lambda o: f"{o}" if cold else f"R='time>40m ? {o} : 1e10'"; x, y = PAIR[p]
    return add("\n".join([f"Rk{n} {l} {w[0]} {r(w[1])}" for n, l, w in (("a", x, a), ("b", y, b)) if w] + ([f"Rkab {x} {y} {r(ab)}"] if ab else [])) or "*")
def load(a): return f"\nBov left 0 I={a}*min(1,max(0,V(left))/4)*(time>40m ? 1 : 0)" if a else ""
def go(job):
    p, f, a, stop, step, rj = job; e = float(stop[:-1]) - 1
    m = [".meas tran drop WHEN V(left)=4.75 FALL=1 TD=40m", ".meas tran deny WHEN V(rx)=2.5 FALL=1 TD=40m", ".meas tran pre FIND V(rx) AT=39m", f".meas tran tail FIND V(vcc) AT={e}m", ".meas tran rxmax MAX V(rx) FROM=0 TO=39.9m", ".meas tran lmax MAX V(left) FROM=0 TO=39.9m", f".meas tran lend MIN V(left) FROM=40m TO=40.5m", ".meas tran up WHEN V(rx)=2.5 RISE=1", ".meas tran down WHEN V(rx)=2.5 FALL=1"]
    t = G.PLANS[p](S.NET0(C.ON + load(a), stop, m, step=step)); t = f(t) if f else t
    if rj: assert t.count("Rj21 vcc left 0.055") == 1; t = t.replace("Rj21 vcc left 0.055", f"Rj21 vcc left {rj}")
    return job, G.sim(t)
def table(rows, cols, jobs, say):
    R = dict(S.pmap(go, list(dict.fromkeys(jobs.values())))); print("|形|線|" + "|".join(map(str, cols)) + "|\n|---|---|" + "---|" * len(cols))
    for p, n in rows: print(f"|{p}|{n}|" + "|".join(say(R[jobs[p, n, c]]) for c in cols) + "|", flush=True)
def both_to(w, o): return dict(a=(w, o), b=(w, o))
OHM = (.01, 100, 1e3, 2.2e3, 3e3, 4.7e3, 1e4, 3e4, 1e5)
def running(P):
    N = {"なし": {}} | {f"2 本とも {w} {o:g} Ω": both_to(w if w != "GND" else "0", o) for w in ("vcc", "GND") for o in OHM} | {"A–B 0.01 Ω": dict(a=None, b=None, ab=.01), "A–B 1 kΩ": dict(a=None, b=None, ab=1e3), "A–VCC・B–GND": dict(a=("vcc", .01), b=("0", .01)), "A–GND・B–VCC": dict(a=("0", .01), b=("vcc", .01))}
    F = {(p, n): leak(p, **k) if k else None for p in P for n, k in N.items()}; A = (0, 4, 5, 6); jobs = {(p, n, a): (p, F[p, n], a, "180m", "5u", None) for p, n in F for a in A}
    def say(g):
        d, q = g.get("deny"), g.get("drop"); end = "" if g["tail"] < .5 else "、**5 V は出たまま**"
        if d is None: return f"許可のまま（左 {g['lend']:.3f} V）" if g["lend"] >= 4.75 else f"**許可のまま（左 {g['lend']:.3f} V）**"
        return (f"{1e6 * (d - .04):.0f} µs で禁止" + ("" if q is None else f"（4.75 V の {1e6 * (q - d):.1f} µs 前）" if d < q else f"（**4.75 V の {1e6 * (d - q):.0f} µs 後**）")) + end
    table(F, A, jobs, say)
def cold(P):
    N = {"なし": {}} | {f"2 本とも {w} {o:g} Ω": both_to(w if w != "GND" else "0", o) for w in ("vcc", "GND") for o in (.01, 100, 1e3, 2.2e3, 4.7e3, 1e4, 1e5)} | {"A–B 0.01 Ω": dict(a=None, b=None, ab=.01), "A–GND・B–VCC": dict(a=("0", .01), b=("vcc", .01))}
    F = {(p, n): leak(p, cold=True, **k) if k else None for p in P for n, k in N.items()}; Z = (.055, .3, .5, 1, 3); jobs = {(p, n, z): (p, F[p, n], 0, "42m", "0.5u", z) for p, n in F for z in Z}
    def say(g):
        if g["rxmax"] < 2.5: return f"許可しない（左 {g['lmax']:.2f} V）"
        w = "ずっと H" if g.get("down") is None else f"{1e6 * (g['down'] - g['up']):.0f} µs だけ H"
        return f"許可（左 {g['lmax']:.2f} V）" if g["lmax"] >= 4.75 else f"**{w}（左 {g['lmax']:.2f} V）**"
    table(F, Z, jobs, say)
def f(k, off):
    """corner の説明の、同じ向きに重ねたずれ。k = 1 が隠す向き、−1 が止める向き、off は比較器のずれ（mV）。"""
    def g(t):
        for n in ("5", "7"):
            for d, s in (("0", -1), ("1", 1)): t = re.sub(rf"(?m)^(RR{n}{d} \w+ \w+ )(\S+)$", lambda m: m[1] + str(float(m[2]) * (1 + s * k * .001)), t)
        t = t.replace("V(k,a)-1.225)", f"V(k,a)-{1.225 * (1 - k * .0075)})")
        for a, b, s in (("XU140 da ra2 ", "XU140 da ra3 ", -1), ("XU141 rfb db2 ", "XU141 rfb db3 ", 1)):
            assert t.count(a) == 1; t = t.replace(a, b)
        return add(f"Vo1 ra3 ra2 {-k * off}m\nVo2 db3 db2 {k * off}m\nIo1 0 da 0.4u\nIo2 0 ra2 0.4u\nIo3 0 rfb 0.4u\nIo4 0 db2 0.4u")(t)
    return g
def corner(P):
    """ずれは、左が低いのを隠す向き（+）と、正常なのに止める向き（−）。D4 だけ。比較器のずれ 4 mV（LM393A）と 9 mV（LM393）、入力の電流 0.4 µA、抵抗 0.1 %、基準 0.75 %（LM4041 A 級の全温度の ±9.2 mV）。"""
    N = {"公称": None} | {f"{'隠す' if k > 0 else '止める'}向き、比較器 {o} mV": f(k, o) for k in (1, -1) for o in (4, 9)}; A = (0, 2, 3, 4, 4.5, 5, 6, 8); P = [p for p in P if p in ("D4", "D5")]; jobs = {(p, n, a): (p, N[n], a, "42m", "1u", None) for p in P for n in N for a in A}
    def say(g):
        d, q = g.get("deny"), g.get("drop")
        return (f"**起動しない**" if g["pre"] < 2.5 else f"許可のまま（左 {g['lend']:.3f} V）" if d is None and g["lend"] >= 4.75 else f"**許可のまま（左 {g['lend']:.3f} V）**" if d is None else f"{1e6 * (d - .04):.0f} µs で禁止" + ("" if q is None else f"（{1e6 * (q - d):.1f} µs 前）"if d < q else f"（**{1e6 * (d - q):.0f} µs 後**）"))
    table([(p, n) for p in P for n in N], A, jobs, say)
def pair(P):
    """A が GND へ、B が VCC へ、別々の抵抗で同時に触れたとき（設計側の 2026-12-29 22:08 の反例）。左 +5 A と +6 A。D5 の「隠す」は f() のずれに、足した見張りのずれ（抵抗 1 %、比較器 9 mV、右の 2.5 V の基準 1 %）も隠す向きに重ねる。"""
    O = (.01, 100, 300, 600, 800, 1e3, 1.3e3, 1.7e3, 2.2e3, 3e3, 1e4, None); B = (.01, 300, 600, 1e3, None); A = (5, 6); name = lambda o: "なし" if o is None else f"{o:g}"
    def bad(t):
        for n, k in (("RR142 vbulk alo", 1.01), ("RR143 alo 0", .99), ("RR144 vcc bhi", .99), ("RR145 bhi 0", 1.01), ("RR141 la las", 1.01)): t, m = re.subn(rf"(?m)^{n} (\S+)$", lambda q: f"{n} {float(q[1]) * k:.2f}", t); assert m == 1, n
        for a, b in (("XU150 alo ali avi ", "XU150 alo alx avi "), ("XU151 bli bhi bvi ", "XU151 blx bhi bvi ")): assert t.count(a) == 1; t = t.replace(a, b)
        t, m = re.subn(r"(?m)^XU3 vref 0 REF25$", "XU3 vref vro REF25\nVro vro 0 25m", t); assert m == 1
        t, m = re.subn(r"(?m)^XU10 vrefb 0 REF25$", "XU10 vrefb vrp REF25\nVrp vrp 0 25m", t); assert m == 1
        return add("Vow1 alx ali 9m\nVow2 bli blx 9m")(f(1, 9)(t))
    for p in P:
        N = {"公称": None} | ({"隠す向きに重ねたずれ": bad} if p == "D5" else {}); jobs = {(n, a, b, i): (p, G.both(leak(p, ("0", a) if a else None, ("vcc", b) if b else None), N[n] or (lambda t: t)), i, "180m", "5u", None) for n in N for a in O for b in B for i in A}
        R = dict(S.pmap(go, list(jobs.values())))
        def cell(g):
            d, q = g.get("deny"), g.get("drop")
            if g["pre"] < 2.5: return "起動しない"
            return ("**許可のまま**" if d is None else f"{1e6 * (d - .04):.0f} µs" + ("" if q is None or d < q else f"（**{1e6 * (d - q):.0f} µs 遅れ**）")) + ("" if g["tail"] < .5 else "、**5 V は出たまま**")
        for n in N: print(f"\n|{p} {n}: A–GND ＼ B–VCC（Ω）。左 +5 A／+6 A で禁止まで|" + "|".join(map(name, B)) + "|\n|---|" + "---|" * len(B)); [print(f"|{name(a)}|" + "|".join("／".join(cell(R[jobs[n, a, b, i]]) for i in A) for b in B) + "|", flush=True) for a in O]
def again(P):
    """禁止の後。左の負荷が増えたまま、または短い時間で元に戻るとき、許可（RX）が上がり直すか。上がり直したときに左が 4.75 V 未満の時間（遅れて禁止した分は「初めの遅れ」に分ける）。D4 だけ。"""
    N = {"公称": None, "隠す向き、比較器 9 mV": f(1, 9)}; T = {"20 µs": .02, "200 µs": .2, "5 ms": 5, "増えたまま": None}
    def one(job):
        n, a, w = job; p = "1" if T[w] is None else f"(time<{40 + T[w]}m ? 1 : 0)"; m = [".meas tran deny WHEN V(rx)=2.5 FALL=1 TD=40m", ".meas tran back WHEN V(rx)=2.5 RISE=1 TD=40m", ".meas tran drop WHEN V(left)=4.75 FALL=1 TD=40m", ".meas tran low INTEG V(viol) FROM=40m TO=179m", ".meas tran late INTEG V(viol) FROM=40m TO=40.1m", ".meas tran last FIND V(rx) AT=179m", ".meas tran l2 FIND V(left) AT=179m", ".meas tran pre FIND V(rx) AT=39m"]
        net = S.NET0(C.ON + load(a).replace("(time>40m ? 1 : 0)", f"(time>40m ? {p} : 0)") + "\nBviol viol 0 V=(V(rx)>2.5 && V(left)<4.75) ? 1 : 0", "180m", m, step="2u"); t = G.PLANS["D4"](net); t = N[n](t) if N[n] else t; g = G.sim(t); assert g["pre"] > 2.5
        if g.get("deny") is None: return job, "許可のまま"
        b = g.get("back"); return job, f"{1e6 * (g['deny'] - .04):.0f} µs で禁止、" + ("上がり直さない" if b is None else f"{1e3 * (b - .04):.1f} ms で上がり直す") + f"（終わりは{'許可' if g['last'] > 2.5 else '禁止'}、左 {g['l2']:.2f} V）" + (f"、初めの遅れ {1e6 * g['late']:.1f} µs" if g["late"] > 5e-8 else "") + (f"、**後で 4.75 V 未満の H {1e6 * (g['low'] - g['late']):.1f} µs**" if g["low"] - g["late"] > 5e-8 else "")
    A = (4, 5, 6, 8); R = dict(S.pmap(one, [(n, a, w) for n in N for a in A for w in T])); print("|ずれ|左の負荷の時間|" + "|".join(f"+{a} A" for a in A) + "|\n|---|---|" + "---|" * len(A))
    for n in N: [print(f"|{n}|{w}|" + "|".join(R[n, a, w] for a in A) + "|") for w in T]
def ramp(P):
    """12 V の入れ方。左が 4.75 V 未満なのに許可（RX）が H だった時間の合計と、終わりに許可が出ているか。"""
    ON = "Vadp adp 0 PWL(0 0 0.1m 12 1 12)"
    V = {f"{k} ms かけて上げる": (f"0 0 {k}m 12 9 12", 60 + 2 * k) for k in (1, 10, 50, 150)} | {f"{lo} V へ {d} ms 下げて戻す": (f"0 0 0.1m 12 60m 12 60.1m {lo} {60.1 + d}m {lo} {60.2 + d}m 12 9 12", 130 + d) for lo in (0, 5, 8) for d in (.5, 5, 50, 200)}
    N = {"なし": (None, None), "J21 1 Ω": (None, 1), "2 本とも VCC 1 kΩ": (both_to("vcc", 1e3), None), "J21 1 Ω、2 本とも VCC 1 kΩ": (both_to("vcc", 1e3), 1)}
    def one(job):
        p, n, v = job; k, z = N[n]; w, end = V[v]; m = [f".meas tran low INTEG V(viol) FROM=0 TO={end - 1}m", f".meas tran last FIND V(rx) AT={end - 1}m", f".meas tran l2 FIND V(left) AT={end - 1}m"]
        t = G.PLANS[p](S.NET0(C.ON + "\nBviol viol 0 V=(V(rx)>2.5 && V(left)<4.75) ? 1 : 0", f"{end}m", m, step="2u")); t = leak(p, cold=True, **k)(t) if k else t; assert t.count(ON) == 1; t = t.replace(ON, f"Vadp adp 0 PWL({w})")
        if z: assert t.count("Rj21 vcc left 0.055") == 1; t = t.replace("Rj21 vcc left 0.055", f"Rj21 vcc left {z}")
        try: g = G.sim(t)
        except RuntimeError: return job, "解けない"
        s = f"{'許可' if g['last'] > 2.5 else '許可しない'}（左 {g['l2']:.2f} V）"; return job, s if g["low"] < 5e-8 else f"**4.75 V 未満で H {1e6 * g['low']:.1f} µs**、{s}"
    R = dict(S.pmap(one, [(p, n, v) for p in P for n in N for v in V]))
    for p in P: print(f"\n|{p} 12 V の入れ方|" + "|".join(N) + "|\n|---|" + "---|" * len(N)); [print(f"|{v}|" + "|".join(R[p, n, v] for n in N) + "|") for v in V]
if __name__ == "__main__": {"run": running, "cold": cold, "corner": corner, "ramp": ramp, "again": again, "pair": pair}[sys.argv[1]](sys.argv[2:] or ["D4", "D3d"])
