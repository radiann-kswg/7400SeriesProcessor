"""resume.py の止める印を、保持形リレーの代わりに、電池で保つ FF 2 個に持たせる形（机上の模型。審査前、採用していない）。

二者 DR の 2026-12-28 16:32 の答え（問い 13: D107・D37 の改訂は認めない。仮枠 500 mA の内に収まる別の形を探す）への案。
    python3 -B battery.py quick|full|glitch|stuck|mid|bits     resume.py の同じ名前の試験（glitch・stuck・mid は 4 並列）

RL1 と巻線の駆動を外して、次に替える（IC は 93 → 96 個）。ほかの配線は resume.py と同じ。
    B12  SN74HC74N。電源は電池で保つ線。FF1 = 走ってよい（Q1）、FF2 = 書いてよい（Q2）。クリアとプリセットだけを使い、逆の向きに覚える
         HOLD_n が L: Q1 = 0・Q2 = 1。FREE1_n が L: Q1 = 1。FREE2_n が L: Q2 = 0。どれも、約 1 ms の RC を通したゲートの N チャネル MOSFET で引き、電池の線へ引き上げる
         HOLD_n は SETC で引く。FREE1_n・FREE2_n は、それぞれ REL2（解除の合図）と DONE（256 語を数えた）の MOSFET を直列にして別々に引く。解除の合図が壊れて出たままでも、線の片方が GND に落ちても、走れるようにはならない
    B13  SN74AHCT00N（主電源の側）。FR = NAND(Q2, FREE2_n)、R2 = FR AND ERR_n、W = NOT(FR OR ERRX)。FR OR ERRX は B9（74x32）の空き 4〜6 番。FREE2_n が L のままなら書けない
    B14  MAX691A。主電源と電池の切替と、主電源が低い間に FREE1_n・FREE2_n を引かせない RESET_n（模型には入れていない）
走ってよいのは、RUNMK = RUNREQ AND Q1（B8 の空く門）と、ARMED（R2 が H の間に STOP を見た。R2 が L なら消える）が両方 H のときだけ。
"""
import sys
import resume as X

F, G, R, V, MS = X.F, X.G, X.R, X.V, X.MS; HOLD, FREE = X.HOLD, X.FREE; WARE = 1 * MS; PULL = {"HOLD_n": ("SETC",), "FREE1_n": ("REL2", "DONE"), "FREE2_n": ("REL2", "DONE")}
MOVE = (("B9", 4, "GND", "FR"), ("B9", 5, "GND", "ERRX"), ("B9", 6, "NC", "WX"), ("B9", 13, "R", "R2"), ("B5", 13, "FREE", "R2"), ("B11", 12, "FREE", "R2"), ("B8", 9, "R", "RUNREQ"), ("B8", 10, "R2", "Q1"), ("B8", 8, "FREE", "RUNMK"), ("M12", 1, "RUNREQ", "RUNMK"))


def wire(was):
    def more(part):
        new = was(part); by = {n[0]: n[3] for n in new}
        for ref, k, a, b in MOVE: d, p = (by[ref], "p") if ref in by else (part[ref]["pins"], ""); assert d.get(f"{p}{k}", "NC") == a, (ref, k); d[f"{p}{k}"] = b
        return new + [("B13", "74x00", 14, dict(p1="Q2", p2="FREE2_n", p3="FR", p4="FR", p5="ERR_n", p6="R2_n", p9="R2_n", p10="R2_n", p8="R2", p12="WX", p13="WX", p11="W"))]
    return more


def make(S):
    class Sim(S):
        """FF の中身 mark = [Q1, Q2] は電源をまたいで残る。since は、MOSFET のゲートの元の値と、変わった時刻。"""
        pos0 = HOLD
        def __init__(s, seed, old=None, pos=None, stuck=None):
            pos = Sim.pos0 if pos is None else pos; s.mark = list(pos) if isinstance(pos, tuple) else [int(pos == FREE), int(pos == HOLD)]; s.since = {}; s.fix = dict(stuck or {}); super().__init__(seed, old); X.reset(s)
        stuck = property(lambda s: s.fix, lambda s, x: None)                    # 始めからの固着を、電源投入の前から効かせる
        pos = property(lambda s: {(0, 1): HOLD, (1, 0): FREE}.get(tuple(s.mark), tuple(s.mark)))
        def show(s):
            """クリアとプリセットの L が効いた後の Q1・Q2。両方が L の FF は Q が H（SN74HC74 の表）。FF1 はクリアが HOLD_n・プリセットが FREE1_n、FF2 はプリセットが HOLD_n・クリアが FREE2_n。"""
            h, a, b = (s.v[n] == 0 for n in PULL); s.mark = [1 if a else 0 if h else s.mark[0], 1 if h else 0 if b else s.mark[1]]
            for n, x in zip(("Q1", "Q2"), s.mark): S.put(s, n, x, "B12")
        def put(s, net, x, who):
            super().put(net, x, who)
            if not s.since:
                if net != "POR_RC": return
                for n in PULL: super().put(n, 1, "pull"); s.since[n] = 0, s.t
                s.show()
            if "DONE" not in s.v or "REL2" not in s.v: return
            for n, on in PULL.items():
                y = int(all(s.v[a] for a in on))
                if s.since[n][0] != y: s.since[n] = y, s.t
            if net in PULL: s.show()
        def tick(s):
            for n, (y, t) in s.since.items():
                if s.t - t >= WARE and s.v[n] == y: s.put(n, 1 - y, "pull")
        def go(s, d):
            end = s.t + d
            while s.t < end: super().go(min(MS, end - s.t)); s.tick()
    return Sim


def init(_=None):
    F.init("mrsb5"); n = R.SET(R.L.BASE, wire(X.wire(F.wire("mrsb5", G.wire("82", V.swap("79", V.K.wire(), 1)))))) + 2; assert n == 94, n; X.Sim = make(F.G.S)    # 94 は B12・B14 を除いた数


X.init = init; X.NEAR = [n for n in X.NEAR if n not in ("R", "FREE")] + "Q1 Q2 HOLD_n FREE1_n FREE2_n FR R2_n WX RUNMK".split()
if __name__ == "__main__":
    init(); X.lone(X.new())
    if sys.argv[1] == "stuck": X.faults(X.NEAR + X.MANY)
    else: {"quick": X.quick, "full": X.full, "glitch": X.glitches, "bits": X.bits, "mid": X.mids}[sys.argv[1]]()
