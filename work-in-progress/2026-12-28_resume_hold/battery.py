"""resume.py の止める印を、保持形リレーの代わりに、電池で保つ FF 2 個に持たせる形（机上の模型。審査前、採用していない）。

二者 DR の 2026-12-28 16:32 の答え（問い 13: D107・D37 の改訂は認めない。仮枠 500 mA の内に収まる別の形を探す）への案。
    python3 -B battery.py quick|full|glitch|stuck|mid|bits     resume.py の同じ名前の試験（glitch・stuck・mid は 4 並列）
    python3 -B battery.py latch                                B12 の足と 3 本の線の一瞬の短絡、B12 の全部の出力の固着

RL1 と巻線の駆動を外して、次に替える（IC は 93 → 99 個）。ほかの配線は resume.py と同じ。
    B12  SN74HC132N（シュミット入力の NAND 4 個）。電源は電池で保つ線。2 個ずつ組んで、走ってよい（Q1 と反転 Q1B）と、書いてよい（Q2 と反転 Q2B）を、逆の向きに覚える
         HOLD_n が L: Q1 = 0・Q2 = 1。FREE1_n が L: Q1 = 1。FREE2_n が L: Q2 = 0。どれも、約 5 ms の RC を通したゲートの N チャネル MOSFET で引き、電池の線へ引き上げる
         HOLD_n は SETC で引く。FREE1_n と FREE2_n は、別々の解除の道で引く（故障 1 か所では、片方しか動かない）
           1 の道: REL2（キーの走査で受けた解除キー、B6）と DONE（B1 の 256 語）→ Q1 = 1
           2 の道: REL3（解除キーの 2 つ目の接点 CB_n を B13 の空く門で整え、押した瞬間に DONE2 を B16 が取る）と DONE2（B10 の 256 語）と Q1 → Q2 = 0。Q1 を足したのは、片方だけ解除した状態を残さないため
    B13  SN74AHCT132N（主電源の側）。FR = NOT Q2、R2 = FR AND ERR_n、CB = NOT CB_n
    B16  SN74HC74N。REL3。R2 が H になるか、書く位置・異常・電源投入（EC1）で消える
    B17  SN74AHCT02N。W = NOT(Q2B OR ERRX OR Q1)、RUN_SW2 = ARMED AND NOT RUN_K、R3CLR_n = NOT(EC1 OR R2)。Q2B OR ERRX は B9（74x32）の空き 4〜6 番
         W は 2 つの記憶が両方とも HOLD のときだけ H。片方だけ動いた形（Q1・Q2 が同じ値）では、書くことも走ることもできない
    B14  MAX691A。主電源と電池の切替と、主電源が低い間に FREE1_n・FREE2_n を引かせない RESET_n（模型には入れていない）
    B15  MCP111-240。電池の線が 2.26〜2.38 V を下回ると HOLD_n を L に引く（模型には入れていない。battery_side.py）
走る許可は 2 本。RUN_SW（今の線。RUNMK = RUNREQ AND Q1 と ARMED から M12・U14 を通る）と、RUN_SW2（新しい線。ARMED と RUN のキーから B17 を通る）。本体は両方が H のときだけ走る。
    ARMED は、R2 が H の間に STOP を見た印で、R2 が L なら消える。本体の側の受け方（別々の IC で受けること）は、この模型には無い。
"""
import sys
import resume as X

F, G, R, V, MS = X.F, X.G, X.R, X.V, X.MS; HOLD, FREE = X.HOLD, X.FREE; WARE = 5 * MS; PULL = {"HOLD_n": ("SETC",), "FREE1_n": ("REL2", "DONE"), "FREE2_n": ("REL3", "DONE2", "Q1")}; CONTACT = 10 * MS; LATCH = ("Q1", "Q1B", "Q2", "Q2B")
MOVE = (("B9", 4, "GND", "Q2B"), ("B9", 5, "GND", "ERRX"), ("B9", 6, "NC", "WX"), ("B5", 8, "NC", "ARMED_n"), ("B9", 13, "R", "R2"), ("B5", 13, "FREE", "R2"), ("B11", 12, "FREE", "R2"), ("B8", 9, "R", "RUNREQ"), ("B8", 10, "R2", "Q1"), ("B8", 8, "FREE", "RUNMK"), ("M12", 1, "RUNREQ", "RUNMK"))


def wire(was):
    def more(part):
        new = was(part); by = {n[0]: n[3] for n in new}
        for ref, k, a, b in MOVE: d, p = (by[ref], "p") if ref in by else (part[ref]["pins"], ""); assert d.get(f"{p}{k}", "NC") == a, (ref, k); d[f"{p}{k}"] = b
        return new + [("B13", "74x132", 14, dict(p1="Q2", p2="Q2", p3="FR", p4="FR", p5="ERR_n", p6="R2_n", p9="R2_n", p10="R2_n", p8="R2", p12="CB_n", p13="CB_n", p11="CB")),
                      ("B16", "74x74", 14, dict(p1="R3CLR_n", p2="DONE2", p3="CB", p4="VCC", p5="REL3", p10="VCC", p11="GND", p12="GND", p13="VCC")),
                      ("B17", "74x02", 14, dict(p2="WX", p3="Q1", p1="W", p5="ARMED_n", p6="RUN_K", p4="RUN_SW2", p8="EC1", p9="R2", p10="R3CLR_n", p11="GND", p12="GND"))]
    return more


def make(S):
    class Sim(S):
        """FF の中身 mark = [Q1, Q2] は電源をまたいで残る。since は、MOSFET のゲートの元の値と、変わった時刻。"""
        pos0 = HOLD
        def __init__(s, seed, old=None, pos=None, stuck=None):
            pos = Sim.pos0 if pos is None else pos; s.mark = list(pos) if isinstance(pos, tuple) else [int(pos == FREE), int(pos == HOLD)]; s.since = {}; s.near = None; s._run = 0; s.fix = dict(stuck or {}); super().__init__(seed, old); X.reset(s)
        stuck = property(lambda s: s.fix, lambda s, x: None)                    # 始めからの固着を、電源投入の前から効かせる
        pos = property(lambda s: {(0, 1): HOLD, (1, 0): FREE}.get(tuple(s.mark), tuple(s.mark)))
        def _go(s, x): s._run = int(x and s.v.get("RUN_SW2", 0))
        run = property(lambda s: s._run, _go)                                   # 本体。両方の許可が H のときだけ走る（受けるのは今の模型と同じ 0.2〜0.3 ms ごと）
        def set_keys(s, keys):
            super().set_keys(keys); s.near = int(X.REL not in s.keys), s.t      # 解除キーの 2 つ目の接点。CONTACT（10 kΩ と 1 µF の RC）遅れて動く
        def show(s):
            """B12 の 4 つの門。固着や一瞬の短絡は、覚えている中身にも効く（出力の足から次の門へ戻すため）。"""
            v = s.v
            for _ in range(3):
                for y, a, b in (("Q1", "FREE1_n", "Q1B"), ("Q1B", "HOLD_n", "Q1"), ("Q2", "HOLD_n", "Q2B"), ("Q2B", "FREE2_n", "Q2")): S.put(s, y, 1 - (v[a] & v[b]), "B12")
            s.mark = [v["Q1"], v["Q2"]]
        def put(s, net, x, who):
            super().put(net, x, who)
            if not s.since:
                if net != "POR_RC": return
                super().put("CB_n", 1, "ext")
                for n in PULL: super().put(n, 1, "pull"); s.since[n] = 0, s.t
                for n, x in zip(LATCH, (s.mark[0], 1 - s.mark[0], s.mark[1], 1 - s.mark[1])): S.put(s, n, x, "B12")
                s.show()
            if not all(a in s.v for on in PULL.values() for a in on): return
            for n, on in PULL.items():
                y = int(all(s.v[a] for a in on))
                if s.since[n][0] != y: s.since[n] = y, s.t
            if net in PULL or net in LATCH: s.show()
        def tick(s):
            if s.near and s.t - s.near[1] >= CONTACT: s.put("CB_n", s.near[0], "ext"); s.near = None
            if s.run and not s.v["RUN_SW2"]: s.run = 0; s.put("RUN", 0, "ext"); s.pmem("RUN")
            for n, (y, t) in s.since.items():
                if s.t - t >= WARE and s.v[n] == y: s.put(n, 1 - y, "pull")
        def go(s, d):
            end = s.t + d
            while s.t < end: super().go(min(MS, end - s.t)); s.tick()
    return Sim


def init(_=None):
    F.init("mrsb5"); n = R.SET(R.L.BASE, wire(X.wire(F.wire("mrsb5", G.wire("82", V.swap("79", V.K.wire(), 1)))))) + 2; assert n == 96, n; X.Sim = make(F.G.S)    # 96 は B12・B14・B15 を除いた数


def latch():
    """線 1 本を 1 µs だけ x にした後と、B12 の出力を全部 x に固着させた後に、RUN、照合なしの解除、RUN。HOLD から始めて走ってはいけない。"""
    bad = 0
    for x in (0, 1):
        for what in [(n,) for n in (*LATCH, *PULL)] + [LATCH]:
            for pos in (HOLD, FREE):
                s = X.new(pos)
                for n in what: s.fault(n, x)
                s.go(1000)
                if len(what) == 1: del s.stuck[what[0]]; s.put(what[0], None, "fault")
                s.go(5 * MS); a, s0, w = X.run(s), s.mark, s.v["W"]; X.key(s, X.REL); b = X.run(s); no = pos == HOLD and a | b; bad += no
                print(f"- {'×' if no else '○'} {'B12 の全出力' if len(what) > 1 else what[0]}={'LH'[x]}、{'HOLD' if pos == HOLD else 'FREE'} から: (Q1, Q2) {tuple(s0)}、走った {a}、W {w}、照合なしの解除の後に走った {b}", flush=True)
    print(f"HOLD から走ったもの {bad}")


X.init = init; X.CHATS = (); X.NEAR = [n for n in X.NEAR if n not in ("R", "FREE")] + "Q1 Q1B Q2 Q2B HOLD_n FREE1_n FREE2_n FR R2_n WX RUNMK CB_n CB REL3 R3CLR_n ARMED_n RUN_SW2".split()
if __name__ == "__main__":
    init(); X.lone(X.new())
    if sys.argv[1] == "stuck": X.faults(X.NEAR + X.MANY)
    else: {"quick": X.quick, "full": X.full, "glitch": X.glitches, "bits": X.bits, "mid": X.mids, "latch": latch}[sys.argv[1]]()
