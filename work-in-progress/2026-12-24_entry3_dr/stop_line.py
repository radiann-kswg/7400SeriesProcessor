"""第 3 案で U1 の 3 番（停止）の線が切れた場合に、止める手を 2 つ比べる（ngspice 42）。

    python -B stop_line.py            3 つの場面 × 6 通り、足した部品の故障、入口で切る形でのほかの検査（4 コアで約 6 分）
    python -B stop_line.py quick      3 つの場面だけ

    B: Q1 と、そのベースの抵抗 2 本を、もう 1 組並べる（Q1b・R22b・R33b）。3 番の足と線は 1 本のまま
    C: 3 番を使わない止め方を足す。L1 の手前に P チャネルの FET（模型は 0.1 Ω のスイッチ）を入れ、LOOP か TMO が H になったら Q4・Q5 でゲートを切る

図（../2026-12-23_power_entry3/card.json）と check_entry3.py は変えない。回路の文に行を足して走らせる。未採用の比較用で、部品の型番は決めていない。
"""
import concurrent.futures as cf, importlib.util, os, re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("check_entry3", HERE.parent / "2026-12-23_power_entry3" / "check_entry3.py")
C = importlib.util.module_from_spec(spec); spec.loader.exec_module(C)
D, NET0, add, sub, both, setr = C.D, C.net, C.add, C.sub, C.both, C.setr

OPEN3 = sub(r"^XU1 (\S+) \S+", r"XU1 \1 u1en"); Q1OPEN = sub(r"^QQ1 .*$", "*")
PLAN_B = add("QQ1b en q1c 0 QN\nRR22b loop q1c 100k\nRR33b tmo q1c 100k")
PLAN_C = both(sub(r"^LL1 vbulk ", "LL1 vsw "), sub(r"^RR30 vbulk ", "RR30 vsw "), add("\n".join([
    "Sfet vbulk vsw vbulk fg SWP", ".model SWP SW(RON=0.1 ROFF=1e7 VT=3 VH=0.3)",          # ゲートが 3 V 以上引かれたら 0.1 Ω
    "RR90 vbulk fg 100k", "RR91 fg 0 10k", "DDZ1 fg vbulk DZ10", ".model DZ10 D(IS=1e-14 RS=5 BV=10 IBV=1m)",   # ふだんは R91 がゲートを引いて入り。ゲートは 10 V で抑える
    "QQ5 fg q5b vbulk QP", "RR92 vbulk q5b 100k", "RR93 q5b q4c 22k", "QQ4 q4c q4b 0 QN", "RR94 tmo q4b 100k", "RR95 loop q4b 100k"])))
PLANS = {"今の図": None, "B（Q1 を 2 個）": PLAN_B, "C（入口で切る）": PLAN_C}

def use(plan):
    C.net = (lambda *a, **k: plan(NET0(*a, **k))) if plan else NET0; D["N"] = C.net

END = "299m"
CASES = {   # 名前: (準備に足す行, 終わり, 開く線)
    "J21 を抜いたまま電源を入れる": ("", "130m", {"VCC", "SENSE_L", "LOOP"}),
    "左の 5 V が 0.1 Ω で短絡": ("\nSsl left 0 slc 0 SWL\n.model SWL SW(RON=0.1 ROFF=1e9 VT=0.5 VH=0)\nVslc slc 0 PWL(0 0 40m 0 40.01m 1)", "300m", set()),
    "左の負荷が 4 A 増える": ("\nBov left 0 I=4*min(1,max(0,V(left))/4)*(time>40m ? 1 : 0)", "300m", set()),
}

def scene(a):
    plan, fault, case = a; extra, stop, contact = CASES[case]; t9 = f"{int(stop[:-1]) - 1}m"; t8 = f"{int(stop[:-1]) - 20}m"
    meas = [".meas tran vmax MAX V(vcc)", f".meas tran vend FIND V(vcc) AT={t9}", f".meas tran lend FIND V(left) AT={t9}", f".meas tran i21 AVG par('(V(vcc)-V(left))/0.055') FROM={t8} TO={t9}",
            f".meas tran if1 AVG i(vf1) FROM={t8} TO={t9}", ".meas tran toff WHEN V(vcc)=0.5 FALL=1 TD=40m", f".meas tran pmax MAX V(pwr) FROM=41m TO={t9}"]
    t = NET0(C.ON + extra, stop, meas, step="5u", contact=contact)
    for f in (PLANS[plan], fault): t = f(t) if f else t
    return a, C.sim(t)

def say(case, g):
    if case.startswith("J21"): return f"VCC の山 {g['vmax']:.2f} V" + ("（右に 5 V が出る）" if g["vmax"] > 1 else "（給電しない）")
    if g["vend"] < .5 and abs(g["i21"]) < .1: return f"{1e3 * (g['toff'] - .04):.0f} ms 後に止まる"
    return f"止まらない。VCC {g['vend']:.2f} V・左 {g['lend']:.2f} V、J21 に {g['i21']:.1f} A、F1 に {g['if1']:.2f} A" + ("、許可は L" if g["pmax"] < 2.5 else "、**許可が H**")

def pmap(f, args):
    with cf.ThreadPoolExecutor(min(int(os.environ.get("JOBS", 4)), os.cpu_count() or 1)) as ex: return list(ex.map(f, args))

def scenes():
    rows = [("今の図", None, "故障なし"), ("今の図", OPEN3, "3 番の線の開放"), ("今の図", Q1OPEN, "Q1 の開放"),
            ("B（Q1 を 2 個）", Q1OPEN, "Q1 の開放"), ("B（Q1 を 2 個）", OPEN3, "3 番の線の開放"),
            ("C（入口で切る）", None, "故障なし"), ("C（入口で切る）", OPEN3, "3 番の線の開放"), ("C（入口で切る）", Q1OPEN, "Q1 の開放")]
    R = dict(pmap(scene, [(p, f, c) for p, f, _ in rows for c in CASES]))
    print("|図|故障|" + "|".join(CASES) + "|\n|---|---|" + "---|" * len(CASES))
    for p, f, n in rows: print(f"|{p}|{n}|" + "|".join(say(c, R[p, f, c]) for c in CASES) + "|", flush=True)
    return R

NEW = {
    "B（Q1 を 2 個）": [("Q1b 開放", sub(r"^QQ1b .*$", "*")), ("Q1b 短絡", add("Rq1bs en 0 1")), *[(f"{r} {n}", setr(r, v)) for r in ("R22b", "R33b") for n, v in (("開放", 1e9), ("短絡", .01))]],
    "C（入口で切る）": [("FET 開放", sub(r"^Sfet .*$", "*")), ("FET 短絡", add("Rfs vbulk vsw 0.01")), ("Q4 開放", sub(r"^QQ4 .*$", "*")), ("Q4 短絡", add("Rq4s q4c 0 1")),
                  ("Q5 開放", sub(r"^QQ5 .*$", "*")), ("Q5 短絡", add("Rq5s vbulk fg 1")), ("ZD1 開放", sub(r"^DDZ1 .*$", "*")), ("ZD1 短絡", add("Rzs vbulk fg 0.01")),
                  *[(f"{r} {n}", setr(r, v)) for r in ("R90", "R91", "R92", "R93", "R94", "R95") for n, v in (("開放", 1e9), ("短絡", .01))]],
}
OLD = [("Q1 開放", Q1OPEN), ("R22 開放", setr("R22", 1e9)), ("R33 開放", setr("R33", 1e9)), ("U1 の 3 番の開放", OPEN3)]

if __name__ == "__main__":
    scenes()
    if sys.argv[1:] == ["quick"]: raise SystemExit
    for plan in PLANS:
        use(PLANS[plan]); print(f"\n### {plan}: 止める経路の故障" + ("" if plan == "今の図" else "と、足した部品の故障") + "（区分は check_entry3.py と同じ決め方）\n")
        rows, cnt, bad, _ = C.faults([("なし（正常）", None)] + OLD + NEW.get(plan, []))
        print("\n|故障|区分|見え方|12 V を切ったときの余裕|\n|---|---|---|---:|")
        for a, b, c in rows: print(f"|{a}|{b}|{c}|{'前から不許可' if not bad[a] else f'{bad[a][1]:.0f} µs'}|")
    use(PLAN_C); print("\n### C（入口で切る）での、ほかの検査（check_entry3.py と同じ波形）\n"); ok = C.basics(); use(None)
    print("外れなし" if ok else "外れあり")
