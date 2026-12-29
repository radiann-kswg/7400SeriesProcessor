"""sealed.py（109 個の形）の、電源をまたぐ印と続きの登録の印を 2 個ずつ持つ形（机上の模型。審査前、採用していない）。IC 2 個増で 111 個。

    python3 -B twin.py marks       設計側の 2026-12-30 04:00 の反例。印を 1 つだけ崩した後に、別の番地と 00h を書こうとする（109 個の形は twin.py marks 109）
    python3 -B twin.py cases|cuts|faults|rearm|latch|full|stuck      sealed.py の同じ名前の試験を、この形で

    B29 74x74    電池の側。WIP2 = WIP と同じだが、正しく書けた合図は END2_n（WIP は NEXT_n）、捨てる合図は DISC2（WIP は DISC_n）で消す。SEAL2 = SEAL と同じだが、外す線 SCL2_n を別に作る
    B30 74x74    主電源の側の半分。OWN2 = OWN と同じだが、1 にする線 OWNP2_n を別に作る。残り半分は空き（GND）
    止める側に倒す: WIP・SEAL は、2 個のどちらかが 1 なら 1（WIPX・SEALX）。OWN は、2 個とも 1 のときだけ続きの登録を許す（OWNX_n）。どれもダイオードと抵抗（IC は増えない）
"""
import sys
from copy import deepcopy
from multiprocessing import Pool
import sealed as S

C, X, W, B, R = S.C, S.X, S.W, S.B, S.R; LA, WORD, OLD, HOLD, MS = S.LA, S.WORD, S.OLD, S.HOLD, S.MS
WIRE, INIT, PLAIN, NETS0 = S.wire, S.init, "109" in sys.argv[2:], S.NETS
MOVE = [("B22", 1, "OWN_n", "OWNX_n"), ("B22", 2, "WIP_n", "WIPX_n"), ("B11", 1, "WIP_n", "WIPX_n"), ("B9", 4, "WIP", "WIPX"), ("B18", 1, "WIK_n", "WIK2_n")] + [(k, 1, "SEAL", "SEALX") for k in S.KEEP]
FROM = {"OWNX_n": (("OWN_n", "OWN2_n"), lambda a, b: a | b), "WIPX_n": (("WIP_n", "WIP2_n"), lambda a, b: a & b), "WIPX": (("WIP", "WIP2"), lambda a, b: a | b), "WIK2_n": (("WI_n", "WIP_n", "WIP2_n"), lambda w, a, b: w | 1 - (a & b)),
        "SEALX": (("SEAL", "SEAL2"), lambda a, b: a | b), "SEALD2": (("OWN2_n", "SEAL2"), lambda a, b: a | b), "END2B_n": (("END2_n", "DISC2"), lambda e, d: e & 1 - d), "OWNP2_n": (("R2_n", "Q1B"), lambda a, b: a | b), "SCL2_n": (("R2_n", "Q1B"), lambda a, b: a | b)}


def wire(was):
    def more(part):
        new = WIRE(was)(part); by = {n[0]: n[3] for n in new}
        for ref, k, a, b in MOVE: assert by[ref][f"p{k}"] == a, (ref, k); by[ref][f"p{k}"] = b
        return new + [("B29", "74x74", 14, dict(p1="END2B_n", p2="VCC", p3="HCK", p4="LOWB_n", p5="WIP2", p6="WIP2_n", p13="SCL2_n", p12="SEALD2", p11="HCK", p10="VCC", p9="SEAL2")),
                      ("B30", "74x74", 14, dict(p1="POR_n", p2="DISC2", p3="DISC_n", p4="OWNP2_n", p5="OWN2", p6="OWN2_n", p13="GND", p12="GND", p11="GND", p10="VCC"))]
    return more


def init(off=None):
    if PLAIN: return INIT(off)
    S.wire = wire; S.KEEP = (*KEEP0, "B29"); S.NETS = [n for n in NETS0 if n != "WIK_n"] + ["WIP2", "WIP2_n", "SEAL2", "OWN2", "OWN2_n", "END2_n", *FROM]
    n = R.SET; R.SET = lambda *a: (lambda k: k - 2 * (k > 100))(n(*a)); INIT(off); R.SET = n; Sim = X.Sim; put, show = Sim.put, Sim.show
    def both(s, net):
        for out, (src, f) in FROM.items():
            if net in src and all(i in s.v for i in src): put(s, out, f(*(s.v[i] for i in src)), "ext")
    def put2(s, net, x, who): put(s, net, x, who); both(s, net)
    def show2(s): show(s); both(s, "Q1B")
    Sim.put, Sim.show = put2, show2


KEEP0 = S.KEEP; W.init = X.init = C.init = S.init = init


READY = {}
def marks1(job):
    """停電した後（WIP = 1）か、35h と 00h を直してもう一度停電した後（SEAL = 1）に、線 1 本を 2 us だけ x にする。先に別の番地を LD・LC に置いておく場合（early）も見る。その後の 1 語が書けたか、35h の記録が残るか、走ったか。"""
    net, x, sealed, early, a, w = job; key = sealed, early, a, w
    if key not in READY:
        s = S.cut()
        if sealed: assert W.put1(s, LA, WORD)[0] and W.put1(s, 0, OLD)[0]; s = S.again(s)
        if early: s.switch(write=True); s.go(10 * MS); s.load(a, w); s.go(MS)
        READY[key] = s
    s = deepcopy(READY[key])
    if s.v.get(net) == x: return job, None
    C.blip(s, net, x, 2000); s.go(MS); r = W.put1(s, a, w); return job, (r[:2], (LA, WORD) in (W.kept(s), S.old(s)), X.run(s), W.kept(s), S.old(s))


def marks():
    init(); have = X.new().v; nets = [n for n in dict.fromkeys(S.NETS + ["END2_n", "DONE_n"]) if n in have]; jobs = [(n, x, z, e, a, w) for n in nets for x in (0, 1) for z in (0, 1) for e in (0, 1) for a, w in ((LA + 2, 0x4321), (0, 0x4321 if not z else OLD))]
    with Pool(4, init) as p: res = [r for r in p.map(marks1, jobs, chunksize=1) if r[1]]
    print(f"線 {len(nets)} 本、{len(res)} 通り（2 us だけ）"); tag = lambda j: f"{j[0]}={'LH'[j[1]]}（{'直しの後の再断' if j[2] else '途中で停電'}{'、語を先に置く' if j[3] else ''}）"
    for name, hit in (("37h を書けたもの", lambda j, r: j[4] and r[0][0]), ("途中で停電した後に、00h へ違う語を書けたもの", lambda j, r: not j[4] and not j[2] and r[0][0]), ("35h の記録が消えたもの", lambda j, r: not r[1]), ("走ったもの", lambda j, r: r[2])):
        print(f"- {name}: " + ("、".join(dict.fromkeys(tag(j) for j, r in res if hit(j, r))) or "なし"))


if __name__ == "__main__":
    a = sys.argv[1]
    if a == "marks": marks(); sys.exit()
    init(); X.lone(X.new()); {"cases": S.cases, "cuts": S.cuts, "faults": S.faultsall, "rearm": S.rearm, "stuck": lambda: X.faults(X.NEAR + X.MANY), "full": C.full, "latch": B.latch}[a]()
