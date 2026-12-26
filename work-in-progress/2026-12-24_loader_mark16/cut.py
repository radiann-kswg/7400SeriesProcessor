"""62 個の形＋受付の禁止（joint.py の j62）に、個別の停止を 4 個に分ける形・PD の切離し・書込み中の語の保持を、実在の部品で足して試す（机上の模型。審査前、採用していない）。

    python3 -B cut.py            待機中の二重故障、正常な 1 語、書込みの途中で出力 1 本が切れる故障（4 並列で約 7 分）
    python3 -B cut.py boot       電源を入れてリセットが終わった時点の異常の印（遅れと初期値の組 200 通り）と、書込みの長さの数えが 15 になった直後に LOCK が切れる故障。約 10 分
    python3 -B cut.py ops        正常な操作と、片側が書けない 256 通りを、4 個＋切離し＋保持の形で（約 5 分）
    LAST_LOG=記録 python3 -B cut.py all   最後の読み返しの間に、全部の線を 1 本ずつ固定する（last_step.py と同じ試し方。4 個＋切離し＋保持の形、約 1 時間）

設計側（Codex、2026-12-26 03:59、設計枝 622794a の pd_cut.md）の案の確かめ。設計側は切離しと保持を理想の素子で置いたので、ここでは IC に置き換えた。
    4      個別の停止の 74x32 を 4 個に: MOE1_n・MOE_n / UOE_n / WOE_n / MOE2_n。N1 と U19 の許可が別の IC になる
    cut    Z1・Z2 74x541。語と印を出す 7 個の出力をローダの中の線 PDI0〜15 に集め、LOCK_n と LBUF_n が両方 L の間だけ PD へ出す。読み返し・比較・表示は PD のまま
    boot   書込み中の長さの数え N17 はリセットで 0 にならないので、電源を入れたとき値が 15 だと異常の印が出る。それを止める配線（この道具の形には "or" を入れる）
           "or"    CLEAR_n = NAND(POR OR REQ, POR OR OKW)。個別の停止の 74x32 S1 の空き 2 回路を使い、リセットの間も N17（と N8・N9）を消す。IC は増えない
           "lock"  N16 の 12 番を LONG から LOCK へ（2026-12-26 朝の案。取り下げ）。数えが 15 になった直後に LOCK が切れると、異常を隠す（設計側の反例、設計枝 1a1ec32 の deadline.md）
           ""      もとの配線
    hold   H1・H2 74x573 を記憶の側に置く。入力と出力を同じ PD の線につなぎ、実際の WE の下がりで取り込んで、L の間は自分でも同じ値を出す
"""
import sys
from collections import Counter
from copy import deepcopy
from multiprocessing import Pool
import joint as J
from joint import E, MS, OLD, R, WI, WORD

E.WAYS["4"] = (("MOE1_n", "MOE_n"), ("UOE_n",), ("WOE_n",), ("MOE2_n",))          # この道具の中だけ
SRC = ("U19", "U20", "U31", "U32", "U33", "U34", "N1")
_logic, CHIPS = R.K.logic, J.Key.chips


def logic(part, g, q, up):
    if part != "74x573": return _logic(part, g, q, up)
    if g(11): q[:] = [g(k) for k in range(2, 10)]
    return {19 - i: None if g(1) else q[i] for i in range(8)}


R.K.logic = logic                                                           # mark16.set_form が sim_loader.logic へ入れるもの


def chips(s):
    CHIPS(s)
    if "H1" in s.ics and s.v.get("WEJ_n") != s.we: s.put("WEJ_n", s.we, "pmem")


J.Key.chips = R.Sim.chips = chips


def wire(way, cut, hold, boot="or"):
    def more(part):
        new = J.wire("j62", way)(part); by = {n[0]: n[3] for n in new}
        if boot == "lock": assert by["N16"]["p12"] == by["N16"]["p13"] == "LONG"; by["N16"]["p12"] = "LOCK"
        if boot == "or":
            a, s = by["A2"], by["S1"]; assert (a["p9"], a["p10"], a["p8"], by["N17"]["p1"]) == ("REQ", "OKW", "CLEAR_n", "CLEAR_n") and all(s[f"p{k}"] == "GND" for k in (9, 10, 12, 13))
            s |= dict(p9="POR", p10="REQ", p8="REQ_P", p12="POR", p13="OKW", p11="OKW_P"); a |= dict(p9="REQ_P", p10="OKW_P")
        if cut:
            for r in SRC:
                pins, p = (by[r], "p") if r in by else (part[r]["pins"], "")
                for k in range(11, 19): assert pins[f"{p}{k}"].startswith("PD"); pins[f"{p}{k}"] = "PDI" + pins[f"{p}{k}"][2:]
            new += [(f"Z{h + 1}", "74x541", 20, dict(p1="LOCK_n", p19="LBUF_n") | {f"p{i + 2}": f"PDI{8 * h + i}" for i in range(8)} | {f"p{18 - i}": f"PD{8 * h + i}" for i in range(8)}) for h in (0, 1)]
        if hold: new += [(f"H{h + 1}", "74x573", 20, dict(p1="WEJ_n", p11="WEJ_n") | {f"p{i + 2}": f"PD{8 * h + i}" for i in range(8)} | {f"p{19 - i}": f"PD{8 * h + i}" for i in range(8)}) for h in (0, 1)]
        return new
    return more


def set_form(form): return R.SET(R.L.BASE, wire(*form))


def start(form, seed):
    set_form(form); s = J.Key(seed, lambda a: OLD); s.load(0x35, WORD); s.switch(write=True); s.take(); return s


def cells(s): return {f"{a:02X}h": f"{s.word(a):04X}h" for a in range(256) if s.word(a) != OLD}


def idle(job):
    form, seed, nets = job; s = start(form, seed)
    for n in nets: s.fault(n, 0)
    s.go(200 * MS); a = s.take(); s.set_keys({WI}); s.go(165 * MS); s.set_keys(set()); s.go(35 * MS); return job, a, s.take(), (s.v["ERR"], s.we_seen, len(cells(s)))


def boot(job):
    form, seed = job; set_form(form); s = J.Key(seed, lambda a: OLD); return s.v["ERR"], s.q["N17"][0]


def late(job):
    """35h への 1 語の途中で RCO を L に固定し、数え N17 が 15 になる UPD の dt ns 後に LOCK を L、1 us 後に発振も止める。8 ms 後の異常の印。電源投入で印が出る組は None。"""
    form, seed = job; set_form(form); s = J.Key(seed, lambda a: OLD)
    if s.v["ERR"]: return None
    s.load(0x35, WORD); s.switch(write=True); s.set_keys({WI})
    while s.we_seen < 4: s.go(MS); assert s.t < 200 * MS
    s.fault("RCO", 0); s.watch, s.log = {"UPD"}, []; r = deepcopy(s); r.go(130 * MS); up = [t for t, _, x in r.log if x]; out = []
    for t in up:
        s.go(t - 1 - s.t); r = deepcopy(s); r.go(400)
        if r.q["N17"][0] == 15: break
    else: raise AssertionError(job)
    for dt in (0, 5, 20, 60, 120, 300): r = deepcopy(s); r.go(1 + dt); r.fault("LOCK", 0); r.go(1000); r.fault("OSC", r.v["OSC"]); r.go(8 * MS); assert r.num("LC", 8) == 0x35; out.append(r.v["ERR"])
    return out


def normal(job):
    form, seed, word = job; s = start(form, seed); s.load(0x35, word); s.one.clear(); s.set_keys({WI}); s.go(165 * MS); s.set_keys(set()); s.go(35 * MS)
    ok = (s.v["ERR"], s.we_seen, s.word(0x35), s.num("LC", 8)) == (0, 12, word, 0x36); inner = max([0, *(t for w, t in s.one.items() if not w & {"mem", "pmem"})]); outer = max([0, *(t for w, t in s.one.items() if w & {"mem", "pmem"})]); return ok, inner, outer


def broken(job):
    """n 回目の書込みの合図が始まって us の後に、PD の bit を出している IC の出力 1 本が切れる（以後、その IC はその線に何も出さない）。"""
    form, seed, bit, n, us = job; s = start(form, seed); s.set_keys({WI}); w0 = s.we_seen
    while s.we_seen - w0 < n: s.go(200); assert s.t < 200 * MS
    s.go(us * 1000); s.go(0); net = ("PDI" if form[1] else "PD") + str(bit); who = [r for r, x in s.drv[net].items() if x is not None and r in SRC]
    if form[1]: net, who = f"PD{bit}", ["Z1" if bit < 8 else "Z2"]
    assert len(who) == 1, who; put = s.put; r = who[0]
    s.put = lambda a, x, w: put(a, None if (a, w) == (net, r) else x, w); s.put(net, None, r); s.go(200 * MS - s.t % 1); s.set_keys(set()); s.go(35 * MS)
    return job, r, (s.v["ERR"], s.we_seen - w0, f"{s.num('LC', 8):02X}h", str(cells(s)))


if __name__ == "__main__":
    if "all" in sys.argv:
        L = R.L; R.set_form("r62"); L.Sim = J.Key; L.FORMS += ("70",); L.set_form = lambda f: set_form(("4", 1, 1)); L.run("70", None, [(0xF935, 7)]); sys.exit()
    if "ops" in sys.argv: R.set_form("r62"); R.K.set_form = lambda f: set_form(("4", 1, 1)); sys.argv = ["mark16.py", R.L.BASE]; R.K.main(); sys.exit()
    forms = [("3", 0, 0), ("3", 1, 0), ("4", 0, 0), ("4", 1, 0), ("4", 1, 1)]; name = lambda f: f"{f[0]} 個" + "＋切離し" * f[1] + "＋保持" * f[2] + f"（IC {set_form(f)} 個）"
    with Pool(4) as pool:
        if "boot" in sys.argv:
            for b, what in (("", "もとの配線"), ("lock", "N16 の 12 番を LOCK へ"), ("or", "リセットでも N17 を消す（74x32 の空き）")):
                for way in "234": f = (way, 0, 0, b); g = pool.map(boot, [(f, s) for s in range(1, 201)], chunksize=5); print(f"- {what}、個別の停止 {way} 個（IC {set_form(f)} 個）: リセットの後に異常の印 {sum(e for e, _ in g)}/200（N17 の値 {min(q for _, q in g)}〜{max(q for _, q in g)}）", flush=True)
                g = [x for x in pool.map(late, [(("3", 0, 0, b), s) for s in range(1, 25)], chunksize=1) if x]; print(f"  数えが 15 になった直後に LOCK と発振が止まる: 印が出ない {sum(not e for x in g for e in x)}/{6 * len(g)}", flush=True)
            sys.exit()
        print("## 正常な 1 語（語 4 × 種 6）: 全部正しいか、IC どうしのぶつかりの最長（ローダの中 ns、J12 の先と ns）", flush=True)
        for f in forms: g = pool.map(normal, [(f, s, w) for s in range(1, 7) for w in (WORD, 0x5AA5, 0, 0xFFFF)], chunksize=2); print(f"- {name(f)}: {all(x[0] for x in g)}、{max(x[1] for x in g)}、{max(x[2] for x in g)}", flush=True)
        print("\n## 待機中の二重故障（種 7・12）: 200 ms のぶつかり｜続けて WI を押した 200 ms｜（印・書込みの合図・変わった番地の数）", flush=True)
        for f in forms:
            sets = [("BUF_SAFE_n", *(f"S_{x}" for x in g)) for g in E.WAYS[f[0]]]; sets += [("LBUF_n", *x[1:]) for x in sets] + [("LOCK_n", *x[1:]) for x in sets]
            print(f"\n{name(f)}", flush=True)
            for c, n in Counter((q[2], *r) for q, *r in pool.map(idle, [(f, s, x) for x in sets for s in (7, 12)], chunksize=1)).items(): print(f"- {'・'.join(c[0])}: {c[1]}｜{c[2]}｜{c[3]} × {n}", flush=True)
        print("\n## 書込みの途中で出力 1 本が切れる（00h の終わりの印を書く 4 回目、種 7・12）: 切れた IC、（印・書込みの合図・送り先・変わった番地）", flush=True)
        for f in forms:
            print(f"\n{name(f)}", flush=True); c = Counter()
            for q, r, x in pool.map(broken, [(f, s, b, 4, us) for b in range(16) for s in (7, 12) for us in (1, 25)], chunksize=2): c[r, *x] += 1
            for k, n in sorted(c.items(), key=str): print("-", *k, "×", n, flush=True)
