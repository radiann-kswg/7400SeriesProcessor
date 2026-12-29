"""closed.py（101 個の形）に、停電した語の記録を別に残す部分を足した形（机上の模型。審査前、採用していない）。IC 8 個増で 109 個。

    python3 -B sealed.py cases      設計側の 2026-12-29 16:07 の反例と、直しの動き
    python3 -B sealed.py cuts       直しの途中（35h・00h・ほかの語）で、もう一度停電する。語 3 つ × 時刻 12 点（4 並列）
    python3 -B sealed.py faults [0 1 2]  線 1 本を固着させ（0 始めからずっと、1 停電の後から、2 停電の前だけ）、停電の後に、違う値・違う番地を書こうとする（4 並列）
    python3 -B sealed.py rearm      停電の後に、線 1 本を 2 us だけ、または固着させ、別の番地を 2 つ続けて書こうとする（設計側の 2026-12-29 22:08 の反例。4 並列）
    python3 -B sealed.py regress|full|stuck|mid|wrong|glitch|latch      closed.py の同じ名前の試験を、この形で

    B21 74x74    電池の側。WIP = 書き始めた語がまだ終わっていない（写しを取った合図 HCK で 1、語が正しく書けた NEXT_n で 0）。SEAL = 下の組に封をした。解除して FREE になるまで 0 に戻らない（SEALD = OWN_n OR SEAL、ダイオード 1 個と抵抗 1 本）
                 OWN を 1 にする線 OWNP_n と、SEAL を 0 にする線 SCL_n は、どちらも R2_n OR Q1B（ダイオードと抵抗を 1 組ずつ）。R2_n の側だけの一瞬の L では、どちらも動かない
                 WIP の間と、書込みを受けない間（WX = H）は、写し M1〜M3 を取り直さない（NOCAP = WIP OR WX、B9 の空いた門）。電源をまたいでも残るので、停電の後は、写しと同じ語だけが書ける
                 写しを取る合図の入口 WIK_n = WI_n OR (WIP_n の反転)。反転は MOSFET 1 個と引上げ、OR はダイオード 1 個と直列の抵抗 1 本（IC は増えない）。WIP か NOCAP の線が L に固着しても、WIP の間は写しを取り直さない
                 電池が下限を切ると、電圧監視 IC（B15 と同じ 3 本足の品をもう 1 個）の出力 LOWB_n が WIP を 1 にする。印がでたらめに 0 になって、00h を印なしで書けることを防ぐ
    B26〜B28 74x377  電池の側。M1〜M3 の 1 つ前の語を受ける。停電の後の最初の 1 回（停電した語が M1〜M3 から移る）で SEAL が 1 になり、解除まで替わらない
    B22 74x10    ALW = 走ってよい状態から始めた（OWN）か、WIP か、番地が照合の数 E と同じ（B23）。ALW が L の間は、書込みの合図を受けない
                 E は書き始めると 0 に戻る（いままでは WRITE の位置にすると 0）。だから停電の後に書けるのは、①停電した語 ②照合で止まった番地 ③そのほかの直しの後の 00h だけ
                 HOLD であることは Q2W = Q2 AND (Q2B の反転) で受ける。Q2 から抵抗 1 本、Q2B で引く MOSFET 1 個（IC は増えない）。Q2 だけで受けると、Q2B の H・FREE2_n の L の固着で、HOLD を覚えられないまま書込みの合図が出る
    B23〜B25 74x688  番地（LA = E）と語（CQ = LD、上の桁から）をもう 1 組で比べる。番地を進める側の数 B10 は、こちらの結果 FCV2_n で進む
    押しボタン DISCARD（2 接点）: DISC_n の L が WIP を消し、戻る瞬間に DISC2 も H なら OWN を 1 にする。DISC2 は RC で遅らせて離す。DISC_n だけの一瞬の L では、続きの登録は始まらない（電池が切れて写しが不確かなとき。または、語の切れ目で電源を切った登録の続き）
"""
import sys
from copy import deepcopy
from multiprocessing import Pool
import closed as C

X, W, B, R, V, F, G, H, MS = C.X, C.W, C.B, C.R, C.V, C.F, C.G, C.H, C.MS; HOLD, FREE, LA, WORD, OLD = C.HOLD, C.FREE, C.LA, C.WORD, C.X.OLD; KEEP = "B26", "B27", "B28"
BACK = {"M1": "B26", "M2": "B27", "M3": "B28"}; START = C.init; MORE = C.wire
MOVE = [("B18", 1, "WI_n", "WIK_n"), ("B18", 2, "OWN_n", "NOCAP"), ("B16", 11, "NEXT_n", "DISC_n"), ("B16", 12, "VCC", "DISC2"), ("B16", 10, "R2_n", "OWNP_n"), ("B9", 4, "Q2B", "WIP"), ("B9", 5, "ERRX", "WX"), ("B9", 6, "WX", "NOCAP"), ("B9", 12, "EC1", "POR"), ("B9", 13, "R2", "ECY"), ("B11", 1, "RDM", "WIP_n"), ("B18", 5, "VEQ_n", "FCV2_n")]
_logic = R.K.logic


def logic(part, g, q, up):
    if part == "74x377": return _logic("74x273", lambda n: 1 if n == 1 else g(n), q, () if g(1) else up)
    return _logic(part, g, q, up)


def wire(was):
    def more(part):
        new = MORE(was)(part); by = {n[0]: n[3] for n in new}
        for ref, k, a, b in MOVE: d, p = (by[ref], "p") if ref in by else (part[ref]["pins"], ""); assert d.get(f"{p}{k}", "NC") == a, (ref, k, d.get(f"{p}{k}")); d[f"{p}{k}"] = b
        eq = lambda a, b, base: {f"p{x}": f"{a}{base + i}" for i, (x, _) in enumerate(X.EQP)} | {f"p{y}": f"{b}{base + i}" for i, (_, y) in enumerate(X.EQP)}
        d_q = ((3, 2), (4, 5), (7, 6), (8, 9), (13, 12), (14, 15), (17, 16), (18, 19))
        for m, k in BACK.items():                       # K の D は M の Q
            q = [by[m][f"p{y}"] if m in by else part[m]["pins"][str(y)] for _, y in d_q]; new.append((k, "74x377", 20, {"p1": "SEAL", "p11": "HCK"} | {f"p{d}": n for (d, _), n in zip(d_q, q)} | {f"p{y}": "K" + n for (_, y), n in zip(d_q, q)}))
        return new + [("B21", "74x74", 14, dict(p1="NEXTB_n", p2="VCC", p3="HCK", p4="LOWB_n", p5="WIP", p6="WIP_n", p13="SCL_n", p12="SEALD", p11="HCK", p10="VCC", p9="SEAL")),
                      ("B22", "74x10", 14, dict(p1="OWN_n", p2="WIP_n", p13="EQE_n", p12="ALW", p3="Q2W", p4="ERRX_n", p5="ALW", p6="WX", p9="R2_n", p10="ERRX_n", p11="LOCK_n", p8="ECY")),
                      ("B23", "74x688", 20, dict(p1="GND", p19="EQE_n") | eq("LA", "E", 0)), ("B24", "74x688", 20, dict(p1="EQE_n", p19="FCV1_n") | eq("CQ", "LD", 8)), ("B25", "74x688", 20, dict(p1="FCV1_n", p19="FCV2_n") | eq("CQ", "LD", 0))]
    return more


def init(off=None):
    R.K.logic = logic; C.wire = wire; n = R.SET; R.SET = lambda *a: (lambda k: k - 8 * (k > 100))(n(*a)); START(off); R.SET = n; Old = X.Sim; home = next(c for c in Old.__mro__ if "kept0" in vars(c))
    class Sim(Old):
        """電源をまたいで残るもの（K の 24 bit と WIP・SEAL）を足す。"""
        keep = None
        def show(s): super().show(); s.put("Q2W", s.v["Q2"] & 1 - s.v["Q2B"], "ext"); s.free()
        def free(s):
            """FREE（R2_n も Q1B も L）のときだけ L になる線を、OWN と SEAL へ別々に 1 本ずつ。"""
            if "R2_n" in s.v and "Q1B" in s.v: [super(Sim, s).put(n, s.v["R2_n"] | s.v["Q1B"], "ext") for n in ("OWNP_n", "SCL_n")]
        def put(s, net, x, who):
            super().put(net, x, who)
            if net == "R2_n": s.free()
            if net in ("OWN_n", "SEAL") and "OWN_n" in s.v and "SEAL" in s.v: super().put("SEALD", s.v["OWN_n"] | s.v["SEAL"], "ext")
            if net in ("NEXT_n", "DISC_n") and "DISC_n" in s.v and "NEXT_n" in s.v: super().put("NEXTB_n", s.v["NEXT_n"] & s.v["DISC_n"], "ext")
            if net in ("WI_n", "WIP_n") and "WIP_n" in s.v and "WI_n" in s.v: super().put("WIK_n", s.v["WI_n"] | 1 - s.v["WIP_n"], "ext")
        def __init__(s, *a, **k):
            home.kept0 = Sim.kept0; super().__init__(*a, **k); s.put("DISC2", 0, "ext"); s.go(MS); s.put("DISC_n", 1, "ext"); s.put("LOWB_n", 1, "ext"); m = Sim.keep or {r: [0] * 8 for r in KEEP} | {"B21": [0, 0]}
            for r, y in m.items(): s.q[r][:] = y; s.eval(r, ())
            s.go(MS); s.bad.clear(); s.fight.clear(); s.clash.clear()
    X.Sim = Sim


W.init = X.init = C.init = init


def old(s): return s.num("KAC", 8), s.num("KWC", 16)
def flags(s): return s.v["WIP"], s.v["SEAL"]
AGAIN = W.again
def again(s, stuck=None):
    X.Sim.keep = {r: list(s.q[r]) for r in (*KEEP, "B21")}; t = AGAIN(s, stuck); X.Sim.keep = None; return t
W.again = C.W.again = again


def press(s): s.put("DISC2", 1, "ext"); s.go(MS); s.put("DISC_n", 0, "ext"); s.go(20 * MS); s.put("DISC_n", 1, "ext"); s.go(MS); s.put("DISC2", 0, "ext"); s.go(MS)
def begin(s, a, w, ms): s.switch(write=True); s.go(10 * MS); s.load(a, w); s.set_keys({X.WI}); s.go(ms * MS); return again(s, dict(s.stuck) or None)      # 固着は停電の後も続く
def cut(ms=100, stuck=None): return begin(X.new(stuck=stuck), LA, WORD, ms)
def check(s, a, w): s.switch(write=False); s.go(5 * MS); s.load(a, w); X.key(s, X.CHK); return X.count(s)
def tally():
    out = []
    def say(what, got, want): out.append(got == want); print(f"- {'○' if got == want else '×'} {what}: {got}" + ("" if got == want else f"（求めた値 {want}）"), flush=True)
    return out, say


def cases():
    out, say = tally(); OK2, NO, ERR = (True, 0), (False, 0, []), (False, 1, [])
    s = X.new(); say("ふだん: 続けて 3 語書ける", [W.put1(s, a, w)[:2] for a, w in ((LA, WORD), (LA + 1, 0x1234), (0, 0x5555))], [OK2] * 3); say("  写しと 1 つ前の語、WIP と SEAL", (W.kept(s), old(s), flags(s)), ((0, 0x5555), (LA + 1, 0x1234), (0, 0)))
    p = cut(); say("35h の途中で停電。写しと WIP が残る", (W.kept(p), flags(p), p.pos), ((LA, WORD), (1, 0), HOLD))
    for a, w in ((LA, WORD ^ 1), (LA, WORD ^ 0x8000), (LA + 2, WORD), (0, OLD)): u = deepcopy(p); was = X.dump(u); say(f"  始めに {a:02X}h へ {w:04X}h: 止まり、記憶・記録・写しは前のまま", (W.put1(u, a, w), X.dump(u) == was, W.kept(u), flags(u)[0]), (ERR, True, (LA, WORD), 1))
    s = p; say("  35h を書き直す", (W.put1(s, LA, WORD), flags(s)), ((True, 0, [LA]), (0, 0))); was = X.dump(s)
    say("  続けて 37h は受けない", (W.put1(s, LA + 2, 0x4321), X.dump(s) == was, W.kept(s)), (NO, True, (LA, WORD)))
    say("  00h の照合は合わない（停止の命令が残っている）", check(s, 0, OLD), 0); say("  00h を原本の値に直せる。停電した語は K に残る", (W.put1(s, 0, OLD), W.kept(s), old(s), flags(s)), ((True, 0, [0]), (0, OLD), (LA, WORD), (0, 1)))
    book = [OLD ^ a for a in range(256)]; book[LA] = WORD; s.mem_bad = 3; n = [check(s, a, book[a] ^ (a == 3)) for a in range(4)]; say("  00h から照合し、03h の原本が記憶と違うとき、03h で止まる", n, [1, 2, 3, 3])
    say("  03h は直せる（照合で止まった番地）。04h・35h は受けない", ([W.put1(deepcopy(s), a, 0x1111) for a in (4, LA)], W.put1(s, 3, 0x1111)[:2]), ([NO, NO], OK2)); say("  00h をもう一度直す。封をした記録は替わらない", (W.put1(s, 0, OLD)[:2], W.kept(s), old(s), flags(s)), (OK2, (0, OLD), (LA, WORD), (0, 1)))
    say("  直しの後は、照合の数が両方とも 0", (X.count(s), s.q["B10"][0] + 16 * s.q["B10"][1]), (0, 0)); say("  照合の前に解除して走るか", (X.key(s, X.REL), X.run(s))[1], 0)
    t = again(s); say("語の切れ目で停電（WIP = 0）: 04h は受けない", (W.put1(t, 4, 0x1111), old(t)), (NO, (LA, WORD))); press(t); say("  DISCARD を押すと、続きの登録ができる", [W.put1(t, a, w)[:2] for a, w in ((4, 0x1111), (5, 0x2222))], [OK2] * 2)
    X.Sim.kept0 = [[1, 0, 1, 1, 0, 0, 1, 0], [0, 1, 1, 0, 1, 0, 0, 1], [1, 1, 0, 0, 1, 0, 1, 0]]; X.Sim.keep = {k: [1, 0, 0, 1, 1, 0, 1, 0] for k in KEEP} | {"B21": [1, 1]}; t = X.new(HOLD); X.Sim.kept0 = [[0] * 8] * 3; X.Sim.keep = None
    say("電池が切れて写しが不確か（WIP = 1）。書こうとすると止まる", W.put1(deepcopy(t), 0, 0x5555), ERR); press(t); say("  DISCARD を押した後は書ける", (W.put1(t, 0, 0x5555)[:2], W.kept(t)), (OK2, (0, 0x5555)))
    X.Sim.kept0 = [[1, 0, 1, 1, 0, 0, 1, 0], [0, 1, 1, 0, 1, 0, 0, 1], [1, 1, 0, 0, 1, 0, 1, 0]]; X.Sim.keep = {k: [1, 0, 0, 1, 1, 0, 1, 0] for k in KEEP} | {"B21": [0, 0]}; t = X.new(HOLD); X.Sim.kept0 = [[0] * 8] * 3; X.Sim.keep = None
    t.put("LOWB_n", 0, "ext"); t.go(MS); t.put("LOWB_n", 1, "ext"); t.go(MS); say("電池が下限を切ると、でたらめな印が WIP = 0 でも 1 になる。書こうとすると止まる", (flags(t)[0], W.put1(deepcopy(t), 0, 0x5555)), (1, ERR)); press(t); say("  DISCARD を押した後は書ける", W.put1(t, 0, 0x5555)[:2], OK2)
    for at in (254, 255):
        for net in ("VEQ_n", "VL_n", "VA_n", "FCV2_n", "FCV1_n", "EQE_n"):
            s = X.new(HOLD); X.setcount(s, 255); s.load(at, s.word(at) ^ (at == 255)); s.set_keys({X.CHK}); s.go(9_515_500); C.blip(s, net, 0, 12 * MS); s.go(40 * MS - 21_515_500); s.set_keys(set()); s.go(35 * MS); d = s.v["DONE"], s.v["DONE2"]; X.key(s, X.REL); r = X.run(s)
            say(f"最後の語を {'1 bit 違う値' if at == 255 else 'FFh でなく FEh'} で照合し、{net} が 12 ms だけ L。走ったか（DONE・DONE2 = {d}）", r, 0)
    print(f"\n外れ {out.count(False)}/{len(out)}")


def resay(s):
    """停電の後の決まった直し。35h → 00h（停止の命令を消す）。書けたか、印、変わった番地、写し、封をした語。"""
    return W.put1(s, LA, WORD), W.put1(s, 0, OLD), W.kept(s), old(s), flags(s)


def cuts1(job):
    """直しの途中でもう一度停電する。①停電した語 35h の直し、②00h の直し、③照合で止まった 03h の直し。停電の後、違う語では何も変わらず、同じ語は書け、封をした語が残るか。
    書き終えた後（WIP = 0）の 00h は、直しのためにいつでも書けるので、数えない。"""
    what, ms = job; p = cut()
    if what == "35h": a, w, seal = LA, WORD, (0, 0)
    else: assert W.put1(p, LA, WORD)[0]; a, w, seal = 0, OLD, (LA, WORD)
    if what == "03h":
        assert W.put1(p, 0, OLD)[0]; p.mem_bad = 3; [check(p, i, (OLD ^ i) ^ (i == 3)) for i in range(4)]; a, w = 3, 0x1111
    t = begin(p, a, w, ms); keep = W.kept(t), old(t), flags(t); was = X.dump(t); started = flags(t)[0]
    bad = [W.put1(u := deepcopy(t), x, y) + (X.dump(u) == was,) for x, y in ((a, w ^ 1), (a ^ 2, w), (LA, WORD))[:3 if a != LA else 2]]; r = W.put1(t, a, w); run = X.run(t)
    ok = keep[0] == (a, w) if started else True
    return job, started, all(b[2] == [] and b[3] for b, x in zip(bad, (a, a ^ 2, LA)) if started or x), r[0] and r[1] == 0 or not started, ok, seal[0] == 0 or old(t)[0] == LA, run, keep, bad, r


def cuts():
    with Pool(4, init) as p: res = p.map(cuts1, [(w, ms) for w in ("35h", "00h", "03h") for ms in (17, 18, 20, 25, 40, 60, 100, 140, 160, 200, 240, 300)], chunksize=1)
    for r in res: print("- " + ("○" if all(r[2:6]) and not r[6] else "×"), f"{r[0][0]} の直しの {r[0][1]} ms で停電: 書き始めていた {r[1]}、違う語では何も変わらない {r[2]}、同じ語は書ける {r[3]}、写し {r[4]}、封 {r[5]}、走った {r[6]}" + ("" if all(r[2:6]) and not r[6] else f"　{r[7:]}"), flush=True)
    print(f"外れ {sum(not (all(r[2:6]) and not r[6]) for r in res)}/{len(res)}")


NETS = "LOWB_n Q2W OWNP_n SCL_n SEALD Q1B WIP WIP_n WIK_n SEAL ALW WX NOCAP ECY ECLR EQE_n NEXTB_n NEXT_n DISC_n DISC2 OWN OWN_n HCK WK_n WI_n FCV1_n FCV2_n R2 R2_n FR W Q1 Q2 Q2B BADR BADR_n DIFF ERRX ERRX_n LOCK LOCK_n POR POR_n CLR2 R3CLR_n WOE WOE_n".split()
def fault1(job):
    """線 1 本を固着させる（0: 始めからずっと、1: 停電の後から、2: 停電の前だけ）。35h の途中で停電した後、違う値・違う番地を書こうとする。記憶が変わったか、印、走ったか、停電した語 35h の値が記録（写しか、封をした組）に残っているか。"""
    net, x, late = job; r = []
    for a, w in ((LA, WORD ^ 1), (LA + 2, 0x4321), (0, 0x5555)):
        s = cut(stuck=None if late == 1 else {net: x}); wip = s.q["B21"][0] or (LA, WORD) == W.kept(s)
        if late == 1: s.fault(net, x)
        if late == 2: s = again(s)
        was = X.dump(s); b = W.put1(s, a, w); r.append((X.dump(s)[0] != was[0], b[1], b[2], X.run(s), wip, (LA, WORD) in (W.kept(s), old(s))))
    return job, r


def faultsall():
    nets, when = [n for n in NETS if n in X.new().v], [int(a) for a in sys.argv[2:]] or [0, 1, 2]
    with Pool(4, init) as p: res = p.map(fault1, [(n, x, late) for n in nets for x in (0, 1) for late in when], chunksize=1)
    print(f"線 {len(nets)} 本 × 固着 2 × {len(when)} = {len(res)} 通り、それぞれ 3 語（同じ番地の違う値・別の番地・00h）"); name = "始めからずっと", "停電の後から", "停電の前だけ"
    for late in when:
        rs = [r for r in res if r[0][2] == late]; hit = [(j, k, b) for j, r in rs for k, b in zip(("同じ番地の違う値", "別の番地", "00h"), r) if b[0]]
        print(f"- {name[late]}: 照合せずに走ったもの {[j[:2] for j, r in rs if any(b[3] for b in r)]}。35h を書き始めていたのに、35h の記録が消えたもの {sorted({j[:2] for j, r in rs if any(b[4] and not b[5] for b in r)})}")
        print(f"  - 00h 以外を書けたもの: " + ("、".join(f"{j[0]}={'LH'[j[1]]} {k}（印 {b[1]}、番地 {b[2]}）" for j, k, b in hit if k != "00h") or "なし"))
        print(f"  - 00h だけ書けたもの: 35h を書き始めていた " + ("、".join(f"{j[0]}={'LH'[j[1]]}（印 {b[1]}）" for j, k, b in hit if k == "00h" and b[4]) or "なし") + f"／書き始めていなかった {sum(k == '00h' and not b[4] for j, k, b in hit)} 通り")


def rearm1(job):
    """停電した後（WIP = 1）か、35h と 00h を直してもう一度停電した後（SEAL = 1）に、線 1 本を 2 us だけ（または、ずっと）x にして、1 ms 後に別の番地を 2 つ続けて書こうとする。"""
    net, x, blip, sealed = job; s = cut()
    if sealed: assert W.put1(s, LA, WORD)[0] and W.put1(s, 0, OLD)[0]; s = again(s)
    if s.v.get(net) == x and blip: return job, None
    if blip: C.blip(s, net, x, 2000)
    elif net: s.fault(net, x)
    s.go(MS); a = 4 if sealed else LA + 2; return job, ([W.put1(s, a + i, 0x4321 + i)[:2] for i in (0, 1)], (LA, WORD) in (W.kept(s), old(s)), X.run(s), flags(s))


def rearm():
    nets = [n for n in NETS if n in X.new().v]; jobs = [(None, 0, 0, z) for z in (0, 1)] + [(n, x, b, z) for n in nets for x in (0, 1) for b in (1, 0) for z in (0, 1)]
    with Pool(4, init) as p: res = [r for r in p.map(rearm1, jobs, chunksize=1) if r[1]]
    for blip, name in ((1, "2 us だけ"), (0, "固着（何もしない 2 通りを含む）")):
        rs = [r for r in res if r[0][2] == blip]; tag = lambda j: f"{j[0]}={'LH'[j[1]]}（{'直しの後の再断' if j[3] else '途中で停電'}）"
        print(f"- {name}: {len(rs)} 通り。別の番地を書けたもの: {'、'.join(tag(j) for j, r in rs if any(w[0] for w in r[0])) or 'なし'}／35h の記録が消えたもの: {'、'.join(tag(j) for j, r in rs if not r[1]) or 'なし'}／走ったもの: {'、'.join(tag(j) for j, r in rs if r[2]) or 'なし'}")


if __name__ == "__main__":
    a = sys.argv[1]; init(); X.lone(X.new())
    {"cases": cases, "cuts": cuts, "faults": faultsall, "rearm": rearm, "wrong": C.wrong, "regress": W.quick, "stuck": lambda: X.faults(X.NEAR + X.MANY), "full": C.full, "glitch": X.glitches, "mid": X.mids, "latch": B.latch}[a]()
