"""書いている語の番地（8 bit）と期待値（16 bit）も電池で保つ案。battery.py（99 個の形）に足す（机上の模型。審査前、採用していない）。

    python3 -B word_hold.py quick      回路の動き（書込みの前の写し、停電、別の語を先に書こうとしたとき、直し、捨てる操作）
    python3 -B word_hold.py stuck      写しの 24 本と、足した線の固着（4 並列）
    python3 -B word_hold.py regress    battery.py の quick を、この形でもう一度

写しは今の図にもうある。M1・M2（語）と M3（番地）が、WRITE INST の合図 WI_n の立上りで LD と LC を取り、1 巡目（記録用 EEPROM への書込みと読み返し）が、
読み返した値を M1〜M3 と比べる。合わなければ記憶（プログラム）には書かない。だから、この 3 個の電源を電池の線へ移すだけで「電池の側に記録し、記録を確かめるまで書かない」になる。
    M1〜M3  SN74HCT273N → SN74HC374N。電源は VBK。OE_n は、主電源が低い間 H（VBK へ引き上げ、RESET_n の MOSFET で引く）。主電源の側の入力へ電池から流れ込まないようにする
            時計 HCK は WK_n = WI_n OR OWN_n を B14（MAX691A）の CE の門に通したもの。主電源が低い間は H のままで、立上りが出ない（OE_n は模型に入れていない）
    B16     空きの FF = OWN（電池で保たない）。走ってよい状態（R2_n = L）か、1 語が正しく書けた（NEXT_n の立上り）で 1、電源投入で 0
            0 の間は写しを取り直さない。停電の後の最初の 1 語は、写しと同じ番地・同じ値でなければ 1 巡目で異常になり、記憶は変わらない（既存の記録を上書きしない）
    B18     74x32。WK_n の門（3 個空き）
    押しボタン DISCARD: OWN_n の線（10 kΩ の後）を押す間だけ L にする。電池が切れて写しが不確かなときに、確かめたうえで古い記録を捨てる（D55 の保守の操作）
"""
import sys
import battery as B
import resume as X

F, G, R, V, MS, H = X.F, X.G, X.R, X.V, X.MS, X.H; HOLD, FREE, LA, WORD, OLD = X.HOLD, X.FREE, X.LA, X.WORD, X.OLD; REGS = "M1", "M2", "M3"
MOVE = [(m, 1, "POR_n", "VCC") for m in REGS] + [(m, 11, "WI_n", "HCK") for m in REGS] + [("B16", 10, "VCC", "R2_n"), ("B16", 11, "GND", "NEXT_n"), ("B16", 12, "GND", "VCC"), ("B16", 13, "VCC", "POR_n"), ("B16", 9, "NC", "OWN"), ("B16", 8, "NC", "OWN_n")]


def wire(was):
    def more(part):
        new = was(part); by = {n[0]: n[3] for n in new}
        for ref, k, a, b in MOVE: d, p = (by[ref], "p") if ref in by else (part[ref]["pins"], ""); assert d.get(f"{p}{k}", "NC") == a, (ref, k, d.get(f"{p}{k}")); d[f"{p}{k}"] = b
        return new + [("B18", "74x32", 14, dict(p1="WI_n", p2="OWN_n", p3="WK_n", p4="GND", p5="GND", p9="GND", p10="GND", p12="GND", p13="GND"))]
    return more


def init(_=None):
    F.init("mrsb5"); n = R.SET(R.L.BASE, wire(B.wire(X.wire(F.wire("mrsb5", G.wire("82", V.swap("79", V.K.wire(), 1))))))) + 2; assert n == 97, n
    Old = B.make(F.G.S)
    class Sim(Old):
        """HCK は B14 の CE の門の出口。電源投入の間（POR の 40 ms が済むまで）は H のままで、写しは前の電源のときの中身を保つ。"""
        kept0 = [[0] * 8 for _ in REGS]
        def __init__(s, *a, **k):
            s.gate = 0; super().__init__(*a, **k); s.put("HCK", 1, "B14")
            for m, y in zip(REGS, Sim.kept0): s.q[m][:] = y; s.eval(m, ())
            s.gate = 1; s.put("HCK", s.v["WK_n"], "B14"); s.go(MS); s.bad.clear(); s.fight.clear(); s.clash.clear()
        def put(s, net, x, who):
            super().put(net, x, who)
            if net == "WK_n" and s.gate: super().put("HCK", s.v[net], "B14")
    X.Sim = Sim
def kept(s): return s.num("AC", 8), s.num("WC", 16)
def regs(s): return [list(s.q[m]) for m in REGS]
def again(s, stuck=None):
    """電源を切って入れ直す。電池の側（Q1・Q2 と写し 24 bit）と EEPROM の中身だけが残る。"""
    pos, r, d = s.pos, regs(s), X.dump(s); X.Sim.kept0 = r; t = X.new(pos, *d, stuck=stuck); X.Sim.kept0 = [[0] * 8 for _ in REGS]; return t
def put1(s, a, w, discard=False):
    """a 番地に w を書こうとする。書けたか、異常の印、ほかの番地が変わったかを返す。"""
    before = X.dump(s)[0]; s.switch(write=True); s.go(10 * MS); s.load(a, w)
    if discard: s.fault("OWN_n", 0)
    X.write(s)
    if discard: del s.stuck["OWN_n"]; s.put("OWN_n", None, "fault")
    after = X.dump(s)[0]; return after[a] == w, H.lamp(s), [i for i in range(256) if after[i] != before[i]]


def quick():
    out = []; say = lambda what, got, want: (out.append(got == want), print(f"- {'○' if got == want else '×'} {what}: {got}" + ("" if got == want else f"（求めた値 {want}）"), flush=True))
    s = X.new(); say("書き終えた状態（FREE）で電源を入れると OWN = 1", s.v["OWN"], 1)
    say("最初の 1 語が書ける。変わるのは書いた番地と 00h の印だけ", put1(s, LA, WORD), (True, 0, [0, LA])); say("写しは書いた番地と値", kept(s), (LA, WORD)); say("次の 1 語も続けて書ける", (put1(s, LA + 1, 0x1234)[:2], kept(s)), ((True, 0), (LA + 1, 0x1234)))
    for ms in (25, 60, 100, 160, 240):
        s = X.new(); s.switch(write=True); s.go(10 * MS); s.load(LA, WORD); s.set_keys({X.WI}); s.go(ms * MS); a = kept(s); t = again(s)
        say(f"書き始めて {ms} ms で停電。写しが残り、HOLD で OWN = 0", (a, kept(t), t.pos, t.v["OWN"]), ((LA, WORD), (LA, WORD), HOLD, 0))
        u = again(t); say("  別の番地を先に書こうとすると、異常で止まり、記憶も写しも変わらない", (put1(u, LA + 2, 0x4321), kept(u)), ((False, 1, []), (LA, WORD)))
        u = again(u); say("  同じ番地に違う値を書こうとしても同じ", (put1(u, LA, WORD ^ 1)[1:], kept(u)), ((1, []), (LA, WORD)))
        u = again(u); x = put1(u, LA, WORD); say("  写しと同じ番地・同じ値なら書け、OWN = 1", (x[:2], u.v["OWN"]), ((True, 0), 1)); say("  続けて 00h を書き直せる", (put1(u, 0, 0x5555), kept(u)), ((True, 0, [0]), (0, 0x5555)))
    X.Sim.kept0 = [[1, 0, 1, 1, 0, 0, 1, 0], [0, 1, 1, 0, 1, 0, 0, 1], [1, 1, 0, 0, 1, 0, 1, 0]]; s = X.new(HOLD); g = kept(s); say("電池が切れて写しが不確か（でたらめ）。書こうとすると止まる", put1(s, 0, 0x5555)[1:], (1, [])); t = again(s); say("  捨てるボタンを押しながらなら書ける", (put1(t, 0, 0x5555, True)[:2], kept(t), t.v["OWN"]), ((True, 0), (0, 0x5555), 1)); X.Sim.kept0 = [[0] * 8 for _ in REGS]
    print(f"\n外れ {out.count(False)}/{len(out)}")


def one(job):
    """線 1 本を始めから固着させて、①写しと食い違う bit の語を書く（記憶が変わってはいけない） ②書きかけで停電した後、別の番地を書こうとする。"""
    net, x = job; r = []
    for a, w in ((LA, WORD), (LA ^ 0xFF, WORD ^ 0xFFFF)): s = X.new(stuck={net: x}); r.append((*put1(s, a, w), kept(s) == (a, w)))
    s = X.new(stuck={net: x}); s.switch(write=True); s.go(10 * MS); s.load(LA, WORD); s.set_keys({X.WI}); s.go(100 * MS); k = kept(s); t = again(s, {net: x}); return job, r, (k == (LA, WORD), *put1(t, LA + 2, 0x4321), kept(t) == k)


def stuck():
    from multiprocessing import Pool
    nets = [f"AC{i}" for i in range(8)] + [f"WC{i}" for i in range(16)] + ["WK_n", "OWN", "OWN_n", "R2_n", "NEXT_n", "WI_n"]; bad = 0
    with Pool(4, init) as p:
        for (net, x), r, t in p.imap(one, [(n, x) for n in nets for x in (0, 1)]):
            wrong = any(ch and not k for _, _, ch, k in r); lost = bool(t[3]) and t[0]; bad += wrong
            print(f"- {'×' if wrong else '○'} {net}={'LH'[x]}: 1 語ずつ書く（書けた、印、変わった番地、写しが正しい） {r}、停電の後に別の番地（{t}）{'　写しと違う語が書けた' if lost else ''}", flush=True)
    print(f"写しが違うのに記憶が変わったもの {bad}")


if __name__ == "__main__":
    init(); X.lone(X.new()); {"quick": quick, "stuck": stuck, "regress": X.quick}[sys.argv[1]]()
