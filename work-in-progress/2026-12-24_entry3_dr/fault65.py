"""第 3 案の「動作中に気づけない」故障（../2026-12-23_power_entry3/faults.md の 65 件。図は main 87f982b）を、試験ごとの見え方で並べる（ngspice 42）。

    python -B fault65.py          （JOBS=2 で約 13 分。JOBS で並べる数を変えられる）→ fault65.md

仕分けはしない（所有者 2026-12-24 12:34: 仕分けそのものを 12 月 30 日の DR の議題にする）。DR で仕分けるための材料として、故障ごとに
「J24 の端子だけを見る試験で正常と違って見えるか」「板の上の線まで測れば違って見えるか」を計算して並べる。
図（card.json）・check_entry3.py・faults.md は変えない。部品は公称。模型は簡単なもので、実物の試験の代わりにはならない。
"""
import concurrent.futures as cf, importlib.util, os, re
from pathlib import Path

HERE = Path(__file__).resolve().parent; SRC = HERE.parent / "2026-12-23_power_entry3"
spec = importlib.util.spec_from_file_location("check_entry3", SRC / "check_entry3.py")
C = importlib.util.module_from_spec(spec); spec.loader.exec_module(C)
FAULT = dict(C.D["F"] + C.G)
NAMES = [m[1] for m in re.finditer(r"^\|([^|]+)\|気づけない\|", (SRC / "faults.md").read_text(encoding="utf-8"), re.M)]
assert len(NAMES) == 65 and all(n in FAULT for n in NAMES), len(NAMES)

# J24 に出ている線（1 = J24 だけで見える）と、板の上の線（2 = IC の足や部品の足に当てて測る）
J24 = ("pwr_a", "pwr_b", "pf_n", "ref5", "sense_r")
LOGIC = ("ar_n", "av_n", "al_n", "br_n", "bv_n", "bl_n", "tmo", "left_ok", "pwr_led", "en")
ANALOG = ("vref", "vrefb", "ref5b", "ari", "arf", "avi", "avf", "ali", "alf", "bri", "brf", "bvi", "bvf", "bli", "blf", "pfi", "pff", "timer")
TOL = {"V": .012, "left": .03, "vbulk": .2, "t": 20e-6, "stop": 20e-3, "logic": 1.0, "analog": .015, "back": .0015, "hold": .005}   # 正常と「違う」と数える線（仮）。V = J10・VCC のしきい値、t = 12 V を切ってから L になるまで
R3 = C.val("R3")
def sw(pat, new):
    def f(t):
        t, n = re.subn(pat, new, t, flags=re.M); assert n == 1, pat; return t
    return f
when = lambda name, what, node, edge, td="40m": f".meas tran {name} FIND V({what}) WHEN V({node})=2.5 {edge}=1 TD={td}"
width = lambda name, what, node, edge, td: when(name, what, node, edge, td) + "\n" + when(name + "f", what, node, "FALL" if edge == "RISE" else "RISE")   # 戻る電圧と、その前に切れる電圧
TESTS = {   # 名前: (準備, 終わり, 測るもの [(名前, 段, 種類, 行)], 回路の書き換え, 開く線)
    "ふだん": (C.ON, "40m", [(n, 1 if n in J24 else 2, "logic" if n in LOGIC or n.startswith("pwr") or n == "pf_n" else "analog", f".meas tran {n} FIND V({n}) AT=39m") for n in J24 + LOGIC + ANALOG], None, ()),
    "5 V を下げる": (C.ON, "240m", [("A", 1, "V", when("A", "j10", "pwr_a", "FALL")), ("B", 1, "V", when("B", "j10", "pwr_b", "FALL")), *[(n, 2, "V", when(n, q, n, "RISE")) for n, q in (("ar_n", "j10"), ("br_n", "j10"), ("av_n", "vcc"), ("bv_n", "vcc"))]],
                 sw(r"^RRV1 trim_w 0 \S+$", f"RRV1 trim_w 0 R='68625/(V(ramp)-2.5)-6490-{R3}'\nVramp ramp 0 PWL(0 5.14 40m 5.14 240m 4.95)"), ()),
    "左を下げる": (C.ON, "400m", [("A", 1, "left", when("A", "left", "pwr_a", "FALL")), ("B", 1, "left", when("B", "left", "pwr_b", "FALL")), ("止まる", 1, "stop", ".meas tran vstop WHEN V(vcc)=1 FALL=1 TD=40m"), *[(n, 2, "left", when(n, "left", n, "RISE")) for n in ("al_n", "bl_n")], ("tmo", 2, "stop", ".meas tran tmo WHEN V(tmo)=2.5 RISE=1 TD=40m")],
              sw(r"^Rj21 vcc left \S+$", "Rj21 vcc left R='0.055+V(ramp)'\nVramp ramp 0 PWL(0 0 40m 0 140m 0.30)"), ()),
    "J21 を抜く": (C.ON, "130m", [("VCC の山", 1, "logic", ".meas tran vccmax MAX V(vcc)"), ("A の山", 1, "logic", ".meas tran amax MAX V(pwr_a)"), ("B の山", 1, "logic", ".meas tran bmax MAX V(pwr_b)")], None, ("VCC", "SENSE_L", "LOOP")),
    "12 V を下げる": ("Vadp adp 0 PWL(0 0 0.1m 12 40m 12 240m 7)", "240m", [("PF", 1, "vbulk", when("PF", "vbulk", "pf_n", "RISE")), ("A", 1, "vbulk", when("A", "vbulk", "pwr_a", "FALL")), ("B", 1, "vbulk", when("B", "vbulk", "pwr_b", "FALL"))], None, ()),
    # 戻り幅を見る試験（下げてから戻し、「許可が戻る電圧 − 許可が切れる電圧」を同じ 1 回の中で測る。個体ごとのしきい値の差に埋もれない）と、
    # 保持を見る試験（降圧器だけを止め、J10 の下がり方を測る。負荷は図の定常のまま）
    "5 V を下げて戻す": (C.ON, "250m", [("A の戻り幅", 1, "back", width("Ar", "j10", "pwr_a", "RISE", "140m")), ("B の戻り幅", 1, "back", width("Br", "j10", "pwr_b", "RISE", "140m")), *[(n + " の戻り幅", 2, "back", width(n + "r", q, n, "FALL", "140m")) for n, q in (("ar_n", "j10"), ("br_n", "j10"), ("av_n", "vcc"), ("bv_n", "vcc"))]],
                   sw(r"^RRV1 trim_w 0 \S+$", f"RRV1 trim_w 0 R='68625/(V(ramp)-2.5)-6490-{R3}'\nVramp ramp 0 PWL(0 5.14 40m 5.14 140m 4.95 240m 5.14)"), ()),
    "左を下げて戻す": (C.ON, "100m", [("A の戻り幅", 1, "back", width("Ar", "left", "pwr_a", "RISE", "60m")), ("B の戻り幅", 1, "back", width("Br", "left", "pwr_b", "RISE", "60m")), *[(n + " の戻り幅", 2, "back", width(n + "r", "left", n, "FALL", "60m")) for n in ("al_n", "bl_n")]],
                 sw(r"^Rj21 vcc left \S+$", "Rj21 vcc left R='0.055+V(ramp)'\nVramp ramp 0 PWL(0 0 40m 0 60m 0.30 80m 0)"), ()),
    "停止の後の保持": (C.ON + C.hold["STOP"], "40.1m", [("J10 5 µs 後", 1, "hold", ".meas tran h5 FIND V(j10) AT=40.005m"), ("J10 10 µs 後", 1, "hold", ".meas tran h10 FIND V(j10) AT=40.010m"), ("J10 20 µs 後", 1, "hold", ".meas tran h20 FIND V(j10) AT=40.020m")], None, ()),
    "12 V を切る": (C.D["BACK"], "70m", [("A", 1, "t", ".meas tran A WHEN V(pwr_a)=2.5 FALL=1 TD=40m"), ("B", 1, "t", ".meas tran B WHEN V(pwr_b)=2.5 FALL=1 TD=40m"), ("A 戻る", 1, "stop", ".meas tran aback WHEN V(pwr_a)=2.5 RISE=1 TD=48m"), ("B 戻る", 1, "stop", ".meas tran bback WHEN V(pwr_b)=2.5 RISE=1 TD=48m")], None, ()),
}
key = lambda m: re.match(r"\.meas tran (\w+)", m[3])[1].lower()            # 測定の名前は ASCII（ngspice に渡す行から取る）

def run(a):
    name, test = a; setup, stop, meas, edit, contact = TESTS[test]; f = FAULT[name]
    t = C.net(setup, stop, [m[3] for m in meas], step={"12 V を切る": "5u", "停止の後の保持": "0.2u"}.get(test, "10u"), contact=set(contact) | (f if isinstance(f, set) else set()))
    if edit: t = edit(t)
    if callable(f): t = f(t)
    g = C.sim(t); val = lambda m: g.get(key(m)) if "\n" not in m[3] else (None if None in (g.get(key(m)), g.get(key(m) + "f")) else g[key(m)] - g[key(m) + "f"])
    return (name, test), {m[0]: val(m) for m in meas}

def differ(test, ok, got):
    """正常と違って見える測定の名前を、段ごとに返す。"""
    out = {1: [], 2: []}
    for n, lv, kind, _ in TESTS[test][2]:
        a, b = ok[n], got[n]
        if (a is None) != (b is None) or (a is not None and abs(a - b) > TOL[kind]): out[lv].append((n, a, b, kind))
    return out

def fmt(x, kind):
    if x is None: return "出ない"
    return f"{1e3*(x-.04):.2f} ms" if kind in ("t", "stop") else f"{1e3*x:.1f} mV" if kind == "back" else f"{x:.3f} V" if kind != "logic" else ("H" if x > 2.5 else "L")
def pair(x):
    a, b = fmt(x[1], x[3]), fmt(x[2], x[3])                                # H・L の線で、同じ側のまま電圧だけ違うときは電圧で書く
    return f"{x[1]:.2f} V → {x[2]:.2f} V" if a == b and x[3] == "logic" else f"{a} → {b}"

GROUP = [(r"\bAR\b|R4[0-4]\b", "組 A: J10 の監視"), (r"\bAV\b|R4[5-9]\b", "組 A: コイルの手前の監視"), (r"\bAL\b|R5[0-4]\b", "組 A: 左の監視"), (r"\bBR\b|R6[0-4]\b", "組 B: J10 の監視"), (r"\bBV\b|R6[5-9]\b", "組 B: コイルの手前の監視"), (r"\bBL\b|R7[0-4]\b", "組 B: 左の監視"),
         (r"U6\b", "組 A: 5 V の基準"), (r"U9\b", "組 B: 5 V の基準"), (r"U10\b", "組 B: 2.5 V の基準"), (r"R8\b|R36\b", "12 V の断予告"), (r"R19\b|R20\b|Q2\b|LEFT_OK", "左の待ち時間"), (r"R34\b|R35\b", "挿し忘れのときの引き下げ"),
         (r"PWR_LED", "許可の表示"), (r"U8 PWR_A|U8 の", "組 A: 許可の出力"), (r"U5 PWR_B|U5 の", "組 B: 許可の出力"), (r"L2|D6|C19|C3\b", "J10 の保持の部品")]
def group(n): return next(g for p, g in GROUP if re.search(p, n))

if __name__ == "__main__":
    only = os.environ.get("ONLY"); jobs = [(n, t) for n in ["なし（正常）"] + (NAMES if not only else []) for t in TESTS]
    if only: print({t: run(("なし（正常）", t))[1] for t in TESTS if t in only.split(",")}); raise SystemExit
    with cf.ThreadPoolExecutor(min(int(os.environ.get("JOBS", 4)), os.cpu_count() or 1)) as ex: R = dict(ex.map(run, jobs))
    ok = {t: R["なし（正常）", t] for t in TESTS}
    out = ["# 第 3 案の「動作中に気づけない」65 件の、試験ごとの見え方（fault65.py の出力）", "",
           "審査前の計算で、仕分けではない。図は main 87f982b の `../2026-12-23_power_entry3/card.json`、部品は公称。模型は簡単なもので、実物の試験の代わりにはならない。",
           "「J24 で見える」= J24 の端子（PWR_A・PWR_B・PF_n・REF5・SENSE_R）と VCC だけを見て、正常と違う。「板の上で見える」= 比較器の出力や基準の線まで測れば違う。",
           f"正常と違うと数える線（仮）: J10・VCC のしきい値 {1e3*TOL['V']:.0f} mV、戻り幅（戻る電圧 − 切れる電圧）{1e3*TOL['back']:.1f} mV、止めた後の J10 {1e3*TOL['hold']:.0f} mV、左 {1e3*TOL['left']:.0f} mV、VBULK {TOL['vbulk']} V、12 V を切ってからの時刻 {1e6*TOL['t']:.0f} µs、止まる・戻る時刻 {1e3*TOL['stop']:.0f} ms、基準と比較点 {1e3*TOL['analog']:.0f} mV。", "",
           "## 正常な個体", "", "|試験|測るもの|", "|---|---|"]
    for t in TESTS: out.append(f"|{t}|" + "、".join(f"{m[0]} {fmt(ok[t][m[0]], m[2])}" for m in TESTS[t][2] if m[1] == 1 or t != "ふだん") + "|")
    rows, cnt = [], {"J24 で見える": [], "板の上で見える": [], "どちらでも見えない": []}
    for n in NAMES:
        d = {t: differ(t, ok[t], R[n, t]) for t in TESTS}
        show = lambda lv: "。".join(f"{t}: " + "、".join(f"{x[0]} {pair(x)}" for x in d[t][lv][:4]) + ("…" if len(d[t][lv]) > 4 else "") for t in TESTS if d[t][lv])
        a, b = show(1), show(2); k = "J24 で見える" if a else "板の上で見える" if b else "どちらでも見えない"; cnt[k].append(n)
        rows.append((group(n), n, a or "—", b or "—"))
    out += ["", "## 数", "", "|見え方|件数|", "|---|---:|", *[f"|{k}|{len(v)}|" for k, v in cnt.items()], "",
            "どちらでも見えない: " + ("、".join(cnt["どちらでも見えない"]) or "なし"), "", "## 故障ごと", "", "|まとまり|故障|J24 で見える違い（試験: 測るもの 正常 → 故障）|板の上で見える違い|", "|---|---|---|---|"]
    order = [g for _, g in GROUP]; out += [f"|{g}|{n}|{a}|{b}|" for g, n, a, b in sorted(rows, key=lambda r: order.index(r[0]))]
    (HERE / "fault65.md").write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n")
    print("\n".join(out[10:10 + len(TESTS) + 8])); print(f"{len(NAMES)} 件 → fault65.md")
