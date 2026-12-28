"""12 V 入口の第 3 案に D2（stop_gate.py。止める線が切れても止まる形）を入れた図で、動いている間は気づけない故障の仕分けの材料を作る（ngspice 42）。

    python -B stop_gate.py all    先に走らせる。故障を 1 つずつ入れた一覧 → stop_gate_faults.md
    python -B triage.py see       故障ごとに、どの試験で見えるか（fault65.py の 9 つの試験と、足した 4 つ）→ triage_see.csv
    python -B triage.py ones      故障 1 つずつで、組 A・組 B が別々に、いつ止めるか → triage_ones.csv
    python -B triage.py pairs     気づけない故障が 2 つ残った組の全部（ones から見て止まらない見込みの組が先）→ triage_pairs.csv
    python -B triage.py both      D2 と D3（stop_gate.py。2 本の道を別々の監視で動かす形）で、故障 1 つずつのとき、左の 5 V が下がったまま・J21 が抜けたままの起動で 5 V が止まるか → triage_both.csv
    python -B triage.py report    2 つの表を合わせて数える → triage.md
JOBS で並べる数を変えられる（どれも、もう終わっている行は飛ばす）。PLAN=D3b を付けると D3b の図で同じことをする（出力は triage_d3b_*.csv・triage_d3b.md。先に stop_gate.py all D3b）。

「気づけない」には、faults.md の区分の「気づけない」と「余裕が減る」の両方を入れる。「余裕が減る」故障も、左の故障や 12 V の遮断が起きるまでは
正常な個体と同じに見えるため。「安全側」は許可が出なくなって分かるので入れない。
図・check_entry3.py・faults.md・fault65.py は変えない。部品は公称（「悪い側」と書いた出来事は check_entry3.py の BAD）。模型は簡単なもので、実物の試験の代わりにはならない。
"""
import concurrent.futures as cf, csv, itertools, os, re, sys
from pathlib import Path
import stop_gate as G                                                           # 先に読む（並べる数を JOBS に合わせる）
import fault65 as T
S, HERE = G.S, Path(__file__).resolve().parent
PLAN = os.environ.get("PLAN", "D2"); TAG = "" if PLAN == "D2" else "_" + PLAN.lower(); OUT = lambda w: HERE / f"triage{TAG}{w}"
C = T.C = S.C; S.use(G.PLANS[PLAN]); T.FAULT = dict(G.names(PLAN))
MD = (HERE / f"stop_gate_faults{TAG}.md").read_text(encoding="utf-8")
KIND = {m[1]: m[2] for m in re.finditer(r"^\|([^|]+)\|(気づけない|余裕が減る)\|", MD, re.M)}; ALL = [n for n in KIND if n in T.FAULT]      # 名前の重なり（R32 の開放の短い名前）は G.names が長いほうに寄せている

JIG = C.add("Rjig sense_r jig 100\nVjig jig 0 5.14")
RAMP0 = T.TESTS["5 V を下げる"][3]; BACK0 = T.TESTS["5 V を下げて戻す"][3]
T.TESTS.update({
    # J24 の 7 番（SENSE_R）を J10 から外し、別の 5.14 V で支える。J10 の監視を働かせずに、コイルの手前の監視だけを見る
    "SENSE_R を支えて 5 V を下げる": (C.ON, "240m", [("A", 1, "V", T.when("A", "vcc", "pwr_a", "FALL")), ("B", 1, "V", T.when("B", "vcc", "pwr_b", "FALL"))], C.both(RAMP0, JIG), ("SENSE_R",)),
    "SENSE_R を支えて 5 V を下げて戻す": (C.ON, "250m", [("A の戻り幅", 1, "back", T.width("Ar", "vcc", "pwr_a", "RISE", "140m")), ("B の戻り幅", 1, "back", T.width("Br", "vcc", "pwr_b", "RISE", "140m"))], C.both(BACK0, JIG), ("SENSE_R",)),
    "許可の灯": (C.ON, "240m", [("灯（ふだん）", 1, "logic", ".meas tran led0 FIND V(pwr_led) AT=39m"), ("灯（5 V を下げた後）", 1, "logic", ".meas tran led1 FIND V(pwr_led) AT=239m")], RAMP0, ()),
    # 止める道は 2 つあるので、J21 を抜いたまま電源を入れて、3 番の線と FET の後ろを別々に測る
    "J21 を抜いたまま電源を入れる": (C.ON, "40m", [("3 番の線", 2, "logic3", ".meas tran en3 FIND V(en) AT=39m"), ("FET の後ろ", 2, "logic", ".meas tran vsw FIND V(vsw) AT=39m"), ("ゲート", 2, "logic", ".meas tran vfg FIND V(fg) AT=39m"), ("VCC の山", 1, "logic", ".meas tran vccm MAX V(vcc)")], None, ("VCC", "SENSE_L", "LOOP")),
})
T.TOL["logic3"] = .3                                                            # 3 番の線は開放で 1.5 V、止めるとき 0.3 V 以下
GUARD = {"5 V が下がる": 25, "左が下がる": 40, "12 V が切れる": 60, "12 V が切れる（悪い側）": 60, "降圧器だけ止まる（悪い側）": 15}      # 見込みの誤差の分だけ、広めに拾う（mV か µs）
fall = lambda name, what="V(pwr)", at="2.5": f".meas tran {name} WHEN {what}={at} FALL=1 TD=40m"
at = lambda name, v: f".meas tran {name} FIND V({v}) WHEN V(pwr)=2.5 FALL=1 TD=40m"
PB = ".meas tran pb FIND V(pwr) AT=39.9m"
RAMP = T.sw(r"^RRV1 trim_w 0 \S+$", f"RRV1 trim_w 0 R='68625/(V(ramp)-2.5)-6490-{T.R3}'\nVramp ramp 0 PWL(0 5.14 40m 5.14 90m 4.95)")
LEFT = T.sw(r"^Rj21 vcc left \S+$", "Rj21 vcc left R='0.055+V(ramp)'\nVramp ramp 0 PWL(0 0 40m 0 90m 0.30)")
TIME = [PB, fall("tp"), fall("t5", "V(j10)", "5.0")]
EV = {  # 出来事: (準備, 終わり, 測るもの, 刻み, 回路の書き換え, 開く線, 部品)
    "5 V が下がる": (C.ON, "95m", [PB, at("x", "j10")], "10u", RAMP, (), {}),
    "左が下がる": (C.ON, "95m", [PB, at("x", "left")], "10u", LEFT, (), {}),
    "J21 が抜けている": (C.ON, "60m", [".meas tran x MAX V(pwr)"], "10u", None, ("VCC", "SENSE_L", "LOOP"), {}),
    "12 V が切れる": (C.D["BACK"], "44m", TIME, "2u", None, (), {}),
    "12 V が切れる（悪い側）": (C.D["BACK"], "44m", TIME, "2u", None, (), C.BAD),
    "降圧器だけ止まる（悪い側）": (C.ON + C.hold["STOP"], "40.4m", TIME, "0.5u", None, (), C.BAD)}

def put(t, names):
    for n in names:
        f = T.FAULT[n]
        if callable(f): t = f(t)
    return t
def one(names, ev):
    """(区分, 値)。区分: 止まる / 間に合わない / 止まらない / 前から不許可 / 入れられない（同じ行を 2 回書き換える組）。値は mV か µs の余裕。"""
    setup, stop, meas, step, edit, contact, k = EV[ev]
    t = C.net(setup, stop, meas, step=step, contact=set(contact), **k)
    try:
        if k: t = low(names)(t)
        t = put(edit(t) if edit else t, names)
    except AssertionError: return "入れられない", None
    try: g = C.sim(t)
    except RuntimeError: return "解けない", None
    if ev == "J21 が抜けている": return ("止まらない" if g["x"] > 2.5 else "止まる"), None
    if g["pb"] < 2.5: return "前から不許可", None
    if ev in ("5 V が下がる", "左が下がる"):
        if g.get("x") is None: return "止まらない", None
        m = 1e3 * (g["x"] - (5.0 if ev[0] == "5" else 4.75)); return ("止まる" if m >= 0 else "間に合わない"), m
    if g.get("tp") is None: return ("止まらない", None) if g.get("t5") else ("止まる", None)
    m = 1e6 * (g.get("t5", 9) - g["tp"]); return ("止まる" if m >= .83 else "間に合わない"), min(m, 1e5)
def low(names): return C.both(*(C.setr(r, C.LOW) for r in ("R45", "R65") if not any(n.startswith(r) for n in names)))
def job(a): return a, {e: one(a, e) for e in EV}

def split(n, ev):
    """組 A・組 B の余裕（mV か µs。止まらなければ −1e6、始めから不許可なら 1e6）"""
    setup, stop, _, step, edit, contact, k = EV[ev]; m = []; v = {"5": "j10", "左": "left"}.get(ev[0]); names = (n,) if n else ()
    for c in "ab":
        m += [f".meas tran p{c} FIND V(pwr_{c}) AT=39.9m", f".meas tran x{c} FIND V({v}) WHEN V(pwr_{c})=2.5 FALL=1 TD=40m" if v else fall(f"t{c}", f"V(pwr_{c})")]
    t = C.net(setup, stop, m + ([] if v else [fall("t5", "V(j10)", "5.0")]), step=step, contact=set(contact), **k)
    try:
        if k: t = low(names)(t)
        g = C.sim(put(edit(t) if edit else t, names))
    except (AssertionError, RuntimeError): return [None, None]
    if v: return [1e6 if g[f"p{c}"] < 2.5 else -1e6 if g.get(f"x{c}") is None else 1e3 * (g[f"x{c}"] - (5.0 if v == "j10" else 4.75)) for c in "ab"]
    return [1e6 if g[f"p{c}"] < 2.5 else -1e6 if g.get(f"t{c}") is None else 1e6 * (g.get("t5", 9) - g[f"t{c}"]) for c in "ab"]
def ones(): return {n: r for n, _, *r in csv.reader(open(OUT("_ones.csv"), encoding="utf-8"))}
def expect():
    """ones の余裕の差を足して、組の余裕を見込む。J21 の抜けは、3 番の線と FET の両方が効かない組。返すのは (止まらない見込みの組, 残り)"""
    raw = ones(); raw.pop("故障"); v = {n: [None if x == "" else float(x) for x in r] for n, r in raw.items()}; b = v[""]; evs = list(GUARD); hot, cold = [], []
    see = {(n, t): d for n, t, _, d in list(csv.reader(open(OUT("_see.csv"), encoding="utf-8")))[1:]}; J = "J21 を抜いたまま電源を入れる"
    en, fet = ({n for n in ALL if any(w in see.get((n, J), "") for w in ws)} for ws in (("3 番の線",), ("FET の後ろ", "ゲート")))
    for a, c in itertools.combinations(ALL, 2):
        x = (a in en and c in fet) or (c in en and a in fet)
        for i, e in enumerate(evs):
            m = []
            for ch in (2 * i, 2 * i + 1):
                p, q = v[a][ch], v[c][ch]
                m.append(None if p is None or q is None else min(p, q) if min(p, q) <= -1e6 or max(p, q) >= 1e6 else p + q - b[ch])
            x |= None in m or max(m) < (.83 if "V が切" in e or "降圧" in e else 0) + GUARD[e]
        (hot if x else cold).append((a, c))
    return hot, cold

COLS = ["故障 1", "故障 2", *itertools.chain(*((e, e + " の余裕") for e in EV))]
def resume(path, cols, todo, job, row, J):
    done = {tuple(r[:2]) for r in csv.reader(open(path, encoding="utf-8"))} if path.exists() else set()
    with cf.ThreadPoolExecutor(J) as ex, open(path, "a", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        if not done: w.writerow(cols)
        for a, r in ex.map(job, [t for t in todo if (tuple(t) + ("", ""))[:2] not in done]): w.writerow(row(a, r)); f.flush()

if __name__ == "__main__":
    J = min(int(os.environ.get("JOBS", 4)), os.cpu_count() or 1); mode = sys.argv[1]
    if mode == "pairs":
        hot, cold = expect(); print("止まらない見込み", len(hot), "、残り", len(cold), flush=True); todo = [()] + [(n,) for n in ALL] + hot + cold
        resume(OUT("_pairs.csv"), COLS, todo[:int(sys.argv[2])] if len(sys.argv) > 2 else todo, job, lambda a, r: [*(list(a) + ["", ""])[:2], *itertools.chain(*((r[e][0], "" if r[e][1] is None else f"{r[e][1]:.1f}") for e in EV))], J)
    if mode == "ones": resume(OUT("_ones.csv"), ["故障", "", *(f"{e}、組 {c}" for e in GUARD for c in "AB")], [(n,) for n in ["", *ALL]], lambda a: (a, [x for e in GUARD for x in split(a[0], e)]), lambda a, r: [a[0], "", *("" if x is None else f"{x:.1f}" for x in r)], J)
    if mode == "stop":                                                          # 5 V そのものが止まるか（許可ではなく）と、止める 2 本の道（3 番の線と FET）を別々に見る試験
        P = [n for n in ALL if re.search(r"Q6|R90|R91|R32 開放|R21|D7|Q1 |R22|R33|3 番" + ("" if PLAN == "D2" else "|U11|TMO|R9[3-6]|C93|SENSE_L|LOOP|LEFT_OK|AL |BL |U3|U10|R5 |R31|R18|R19|R20|C10|Q2|R5[0-4]|R7[0-4]|C50|C70|U8|U2 |U7 "), n)]; L, U = "左を下げる", "J21 を抜いたまま電源を入れる"
        jump = C.add("Rjump vbulk vsw 0.05"); GATE = ".meas tran vfg FIND V(fg) AT=390m"
        LOOK = [("左の 5 V が下がったまま", L, None, T.TESTS[L][2][2][3]), ("同じ、Q6 のゲート（390 ms）", L, None, GATE), ("同じ、Q6 の D-S を治具でつなぐ", L, jump, T.TESTS[L][2][2][3]),
                ("J21 を抜いて起動: VCC の山", U, None, T.TESTS[U][2][3][3]), ("同じ、FET の後ろ", U, None, T.TESTS[U][2][1][3]), ("同じ、Q6 の D-S を治具でつなぐ: VCC の山", U, jump, T.TESTS[U][2][3][3])]
        def stop(a):
            r = []
            for _, t, extra, m in LOOK:
                q = T.TESTS[t]; n = C.net(q[0], q[1], [m], step="10u", contact=set(q[4])); n = q[3](n) if q[3] else n
                if extra: x = extra(n); assert x != n; n = x
                try: g = C.sim(put(n, [k for k in a if k])).get(re.search(r"tran (\S+)", m)[1])
                except AssertionError: r.append("入れられない"); continue
                except RuntimeError: r.append("解けない"); continue
                r.append(("止まらない" if g is None else f"{1e3 * (g - .04):.1f} ms で止まる") if "vstop" in m else "測れない" if g is None else f"{g:.2f} V")
            return a, r
        resume(OUT("_stop.csv"), ["故障 1", "故障 2", *(x[0] for x in LOOK)], [("", ""), *((n, "") for n in ALL), *itertools.combinations(P, 2)], stop, lambda a, r: [*a, *r], J)
    if mode == "both":
        assert PLAN == "D2", "both は D2 と D3 を比べる。ほかの形の故障 1 つずつは、stop と stop_gate.py all で見る"
        L, U = "左を下げる", "J21 を抜いたまま電源を入れる"; T.FAULT.update(dict(G.names("D3")) | {G.canon(n): f for n, f in S.OLD}); TODO = [("D2", ""), *(("D2", n) for n in ALL), ("D3", ""), *(("D3", n) for n in dict.fromkeys([*ALL, *(G.canon(n) for n, _ in S.NEW["D3"] + S.OLD)]))]
        def both(a):
            r = []
            for t, m in ((L, T.TESTS[L][2][2][3]), (U, T.TESTS[U][2][3][3])):
                q = T.TESTS[t]; n = G.PLANS[a[0]](S.NET0(q[0], q[1], [m, ".meas tran v0 FIND V(vcc) AT=39.9m"], step="10u", contact=set(q[4]))); n = q[3](n) if q[3] else n
                try: g = C.sim(put(n, [a[1]] if a[1] else []))
                except RuntimeError: r.append("解けない"); continue
                v0, g = g["v0"], g.get(re.search(r"tran (\S+)", m)[1])
                r.append("始めから 5 V が出ない" if t == L and v0 < 2.5 else ("止まらない" if g is None else f"{1e3 * (g - .04):.1f} ms で止まる") if t == L else f"{g:.2f} V")
            return a, r
        resume(HERE / "triage_both.csv", ["形", "故障", "左の 5 V が下がったまま", "J21 を抜いて起動: VCC の山"], TODO, both, lambda a, r: [*a, *r], J)
    if mode == "see":
        BASE = {t: T.run(("なし（正常）", t))[1] for t in T.TESTS}; print(BASE)
        def look(a):
            n, t = a; d = T.differ(t, BASE[t], T.run((n, t))[1])
            return a, [("1" if d[1] else "2" if d[2] else ""), "、".join(f"{x[0]} {T.pair(x) if x[3] != 'logic3' else f'{x[1]:.2f} V → {x[2]:.2f} V'}" for x in d[1] + d[2])]
        resume(OUT("_see.csv"), ["故障", "試験", "段（1 = J24 と灯、2 = 板の上）", "違い"], [(n, t) for n in ALL for t in T.TESTS], look, lambda a, r: [*a, *r], J)
    if mode == "report":
        load = lambda f: list(csv.reader(open(OUT(f), encoding="utf-8")))[1:]
        see = {}
        for n, t, lv, d in load("_see.csv"):
            if lv: see.setdefault(n, {}).setdefault(lv, []).append(f"{t}: {d}")
        res = {(a, b): dict(zip(EV, r[::2])) for a, b, *r in load("_pairs.csv")}; BAD = ("止まらない", "間に合わない")
        hot, cold = expect(); ran = list(itertools.combinations(ALL, 2)); lack = [k for k in [("", ""), *((n, "") for n in ALL), *ran] if k not in res]; assert not lack, (len(lack), lack[:3])
        gap = {(a, b): [(v, float(m) if m else None) for v, m in (r[2 * i:2 * i + 2] for i, e in enumerate(EV) if "V が切" in e or "降圧" in e)] for a, b, *r in load("_pairs.csv")}
        short = lambda k, w: any(v in BAD or (v == "止まる" and m is not None and m < w) for v, m in gap[k])       # 12 V の遮断と降圧器の停止で、許可が落ちてから J10 が 5.00 V を切るまでが w µs に足りない
        hit = lambda k: {e for e, v in res[k].items() if v in BAD}
        new = {}                                                                # 1 つずつなら止まるのに、2 つそろうと止まらない・間に合わない出来事
        for a, b in ran:
            e = hit((a, b)) - hit((a, "")) - hit((b, "")) - hit(("", ""))
            if e: new[a, b] = e
        mate = {n: sorted({x for k in new if n in k for x in k if x != n}) for n in ALL}
        stop = {(a, b): r for a, b, *r in load("_stop.csv")}; num = lambda x: float(x.split()[0]) if x[0].isdigit() else None
        def dead(k): return {w for w, x in (("左", stop[k][0] == "止まらない"), ("J21", (num(stop[k][3]) or 0) > 2.5)) if x}       # 5 V が止まらない場面
        chain = [n for n in ALL if "左" in dead((n, ""))]; lone = [n for n in ALL if "J21" in dead((n, ""))]
        five = {(a, b): e for a, b in stop if b and (e := dead((a, b)) - dead((a, "")) - dead((b, "")))}; mate5 = {n: sorted({x for k in five if n in k for x in k if x != n}) for n in ALL}
        n0 = stop["", ""]; via = {n: [w for w, bad in (("左を下げ、Q6 の D-S を治具でつなぐ: 5 V が止まらない", n not in chain and stop[n, ""][2] == "止まらない"),
                                                       ("左を下げた後の Q6 のゲート " + n0[1] + " → " + stop[n, ""][1], n not in chain and abs(num(stop[n, ""][1]) - num(n0[1])) > 1),
                                                       ("J21 を抜き、Q6 の D-S を治具でつなぐ: VCC が出る", n not in lone and num(stop[n, ""][5]) > 2.5)) if bad] for n in ALL if all(num(stop[n, ""][i]) is not None for i in (1, 3, 5))}
        G2 = [(r"Q6|R90|R91|R32|R21|D7|Q1 |R22|R33|3 番|TMO|LOOP|U11|R9[3-6]|C93", "止める道"), *T.GROUP]
        group = lambda n: next((g for q, g in G2 if re.search(q, n)), "そのほか")
        lv = lambda n: "J24 と灯で見える" if "1" in see.get(n, {}) else "板の上で見える" if "2" in see.get(n, {}) else "どの試験でも見えない"
        bad = lambda n: bool(mate[n] or mate5[n] or n in chain or n in lone or hit((n, ""))); LV = ("J24 と灯で見える", "板の上で見える", "どの試験でも見えない"); tab = {(bool(m), v): [n for n in ALL if bool(mate[n]) == m and lv(n) == v] for m in (True, False) for v in LV}
        out = [f"# 12 V 入口（第 3 案に {PLAN} を入れた図）の、気づけない故障の仕分けの材料（triage.py report の出力）", "", "審査前の計算で、仕分けの決定ではない。部品は公称（「悪い側」と書いた出来事だけ悪い側）。", "",
               f"気づけない故障 {len(ALL)} 件（区分が「気づけない」{sum(KIND[n] == '気づけない' for n in ALL)}・「余裕が減る」{sum(KIND[n] != '気づけない' for n in ALL)}）、2 つの組 {len(ALL) * (len(ALL) - 1) // 2}。組は全部計算した。",
               f"1 つずつの余裕から止まると見込んだ {len(cold)} 組のうち、見込みと違って止まらない・間に合わなかった組: " + ("、".join(f"{a} × {b}" for a, b in cold if (a, b) in new) or "0"),
               f"1 つだけで止まらない・間に合わない故障: " + ("、".join(f"{n}（{'・'.join(sorted(hit((n, ''))))}）" for n in ALL if hit((n, ""))) or "なし"),
               f"2 つそろって初めて止まらない・間に合わない組: {len(new)}。計算に入れられない組（同じ部品の 2 つの故障）: {sum('入れられない' in r.values() for r in res.values())}。解けなかった組: {sum('解けない' in r.values() for r in res.values())}", "",
               "|見え方|2 つ目が壊れると止まらない相手がある|相手が無い|", "|---|---:|---:|", *[f"|{v}|{len(tab[True, v])}|{len(tab[False, v])}|" for v in LV], "",
               "上は許可だけ。降圧器の 5 V が止まらない場合（終わりの節）と、1 つだけで止まらない場合も入れると:", "", "|見え方|1 つだけで、または 2 つ目と重なると止まらない|そういう相手が見つからない|", "|---|---:|---:|", *[f"|{v}|{sum(bad(n) for n in ALL if lv(n) == v)}|{sum(not bad(n) for n in ALL if lv(n) == v)}|" for v in LV], "",
               "## 出来事ごとの組の数", "", "|出来事|組|", "|---|---:|", *[f"|{e}|{sum(e in x for x in new.values())}|" for e in EV], "", "## 許可が落ちてから J10 が 5.00 V を切るまでの時間を、変えて数える", "", "12 V の遮断（公称・悪い側）と降圧器だけの停止（悪い側）のどれかで足りないもの。比べるための窓で、合否の線ではない（問い 16 は未決）。", "", "|窓|1 つ|2 つの組（1 つで足りないものを含む）|うち、1 つずつなら足りる組|", "|---:|---:|---:|---:|",
                *[f"|{w} µs|{sum(short((n, ''), w) for n in ALL)}|{sum(short(k, w) for k in ran)}|{sum(short(k, w) and not any(short((n, ''), w) for n in k) for k in ran)}|" for w in (.83, 31, 36)], "", "## まとまりどうしの組の数", "", "|まとまり|まとまり|組|", "|---|---|---:|"]
        cnt = {}
        for a, b in new: k = tuple(sorted((group(a), group(b)))); cnt[k] = cnt.get(k, 0) + 1
        out += [f"|{a}|{b}|{v}|" for (a, b), v in sorted(cnt.items(), key=lambda x: -x[1])]
        out += ["", "## 故障ごと", "", "|まとまり|故障|見え方|止まらなくなる相手の数|見える試験（はじめの 2 つ）|", "|---|---|---|---:|---|"]
        for n in sorted(ALL, key=lambda n: (group(n), -len(mate[n]))): w = see.get(n, {}); out.append(f"|{group(n)}|{n}|{lv(n)}|{len(mate[n])}|{'。'.join((w.get('1') or w.get('2') or ['—'])[:2])}|")
        out += ["", "## 5 V そのものが止まるか（許可とは別。triage.py stop）", "", f"上の表は許可（PWR_A・PWR_B）が落ちるかだけを見ている。ここは、左の 5 V が下がったままのときと、J21 が抜けているときに、降圧器の 5 V が止まるか。{len(ALL)} 件を 1 つずつと、止める道の部品どうしの {sum(bool(b) for _, b in stop)} 組。", "",
                f"1 つだけで、左が下がっても 5 V が止まらない故障 {len(chain)} 件: " + "、".join(chain), f"1 つだけで、J21 が抜けていても 5 V が出る故障 {len(lone)} 件: " + "、".join(lone), "", f"2 つそろって初めて止まらない組 {len(five)}:", "", "|故障|故障|止まらない場面|", "|---|---|---|", *[f"|{a}|{b}|{'・'.join(sorted(e))}|" for (a, b), e in five.items()],
                "", "計算できなかった組: " + ("、".join(f"{a} × {b}" for (a, b), r in stop.items() if "解けない" in r or "入れられない" in r) or "なし"), "", "|故障|前の試験での見え方|5 V が止まらなくなる相手の数|足す試験での見え方|", "|---|---|---:|---|", *[f"|{n}|{lv(n)}|{len(mate5[n])}|{'。'.join(via.get(n, [])) or '—'}|" for n in ALL if mate5[n] or via.get(n)]]
        OUT(".md").write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n"); print("\n".join(out[4:45]))
