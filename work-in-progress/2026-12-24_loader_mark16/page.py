"""解錠の番地（1555h・0AAAh）を、プログラムの 256 語と重ならない所へ分ける形（机上の模型。審査待ち・未採用。README 9 章の終わり）。

    python3 -B page.py near|seeds|wide 73|82 FILE 1,2   kernel.py の同じ試験を、直した配線で（wide・near・seeds の引数は kernel.py と同じ）
    python3 -B page.py state 73|82 20                   直した配線の Python の模型と C の、終わりの状態の比べ
    python3 -B page.py line 73|82                       pmem へ渡す線そのものの故障
    python3 -B page.py guard ops|edge|stuck 73|82       guard.py の同じ試験を、直した配線で（Linux だけ。4 並列）

弱点: 記憶（AT28C64B）の A8〜A12 を PA0・PA1 から取るので、プログラムの 55h・AAh の番地が、解錠の番地 1555h・0AAAh そのものになっている。書込みの組の途中で足 1 本が切れると、
解錠の 3 バイトや語のバイトが「中身」として 55h・AAh に入る。表示・灯・35h・00h は正常なままになる。
直し: A12 = CMD AND PA0、A11 = CMD AND PA1 にする（A8〜A10 は PA0・PA1 のまま）。CMD はローダにもうある線（解錠の 3 バイトの間だけ H）で、空きの端子 1 本で pmem へ渡す。
どの試験も、引数の最後に mask と書くと、記憶の側で「A11・A12 が 1 になるのは、ローダが PD を持つ間（LBUF_n = L）だけ」にした形で流す（読むときは必ずふつうの所を見る。記録の側はローダの中なので変えない）。
AND は 1 つを抵抗 1 本とショットキー 1 本で作る（CMD ─ 抵抗 ─ A12 ─ 順方向 → PA0）。IC は増えない。プログラムの 256 語は A11 = A12 = 0 に収まり、解錠の番地とは別の所になる。
この模型は論理だけ。抵抗とショットキーの電圧・立上りは見ていない。
"""
import ast, sys
from pathlib import Path
import guard as G
import kernel as K
import record as RC
import sim_loader as L
import check_marker as M  # sim_loader が 2026-12-23_pmem_sdp を読めるようにした後

CELL, LINE, MASK, OPEN = L.cell, None, False, 0


def cell(a):
    """記憶を動かす所（模型の chips と record）から呼ばれたときだけ、その組の CMD で A11・A12 を足す。中身を調べる側は、いつも A11 = A12 = 0 の所を見る。"""
    f = sys._getframe(1); who = f.f_code.co_name
    if who not in ("chips", "record"): return CELL(a) & 0x7FF
    v = f.f_locals["s"].v; on = v["CMD"]
    if who == "chips":
        on = on if LINE is None else LINE
        if on and MASK and v["LBUF_n"]: return CELL(a) & (0x7FF | OPEN)  # OPEN: 止める部品が開放した枝（A11 = 0x800、A12 = 0x1000）
    return CELL(a) if on else CELL(a) & 0x7FF


class Form(K.Form):
    """番地を 10 bit（下位 8 bit と A11・A12）で持つ。"""
    def build(f, nn, nc, no):
        d = {k: t[0] for k, t in f.state.fields.items()}; d["load"], d["cells"] = ("u4", (4, K.LOADS)), ("u1", (4, 1024)); f.state = K.np.dtype([(k, d[k]) for k in f.state.names], align=True)
        src = f.source
        def source(*a):
            s = src(*a)
            if MASK: a_, b_ = "s->v[N_LBUF_n] : 1, adr = byte(s, N_LA)", f"s->v[N_LBUF_n] : 1, adr = with_cmd(byte (s, N_LA), s->v[{f.no['CMD']}] && !s->v[N_LBUF_n])"; assert s.count(a_) == 1; s = s.replace(a_, b_)
            for old, new, n in (("byte(s, N_LA)", f"with_cmd(byte(s, N_LA), s->v[{f.no['CMD']}])", 2 - MASK), ("TAB unsigned char UA[] = {85, 170, 85}", "TAB unsigned char UA_[] = {0}; TAB unsigned short UA[] = {597, 426, 597}; IN int with_cmd(int a, int c) { return c ? a | (a >> 1 & 1) << 8 | (a & 1) << 9 : a; }", 1)): assert s.count(old) == n, (old, s.count(old)); s = s.replace(old, new)
            return s
        f.source = source; return super().build(nn, nc, no)
    def base(f, s):
        x, *y = super().base(s); keep = x["cells"][:, :256].copy(); x["cells"] = 255; x["cells"][:, :256] = keep; return x, *y


def use():
    L.cell = RC.cell = M.cell = cell; K.Form = Form
    K.cell = lambda a: CELL(a) & 0x7FF; K.UNLOCK = [(x & 0x7FF, d) for x, d in K.UNLOCK]


def line(name):
    """pmem へ渡す CMD の線だけ（ローダの中の CMD は正常）が、L か H になったとき。始めからと、押している途中の一瞬。"""
    global LINE, OPEN
    G.init(name); a, b = K.SPAN(); end = G.WAIT + 25; print(f"形 {name}: pmem へ渡す CMD の線だけの故障（種 1）")
    for x in (0, 1):
        for t0, t1 in ((0, end), (2, 30), (a, b), (b, b + 30), (a, end), (30, 60)):
            s = G.S(1, lambda i: G.OLD); s.load(G.LA, G.WORD); s.switch(write=True); s.set_keys({G.WI}); s.go(t0 * G.MS + 1); LINE = x; s.go((t1 - t0) * G.MS)
            if t1 < end: LINE = None
            s.go((end - t1) * G.MS); s.set_keys(set()); s.go(35 * G.MS); LINE = None; print(f"  {'LH'[x]}、{t0}〜{t1 if t1 < end else '終わりまで'} ms: {G.look(s)}、書込みの合図 {s.we_seen} 回", flush=True)
    for OPEN in (0x800, 0x1000) if MASK else ():       # 35h（PA1・PA0 = 01）は A12、36h（10）は A11 だけを使う
        for la in (0x35, 0x36):
            for x in (None, 1):
                s = G.S(1, lambda i: G.OLD); s.load(la, G.WORD); s.switch(write=True); LINE = x; s.set_keys({G.WI}); s.go(end * G.MS); s.set_keys(set()); s.go(35 * G.MS); LINE = None
                print(f"  止める部品の {'A11' if OPEN == 0x800 else 'A12'} の枝が開放、{la:02X}h、線は{'正常' if x is None else ' H のまま'}: 番地 {s.num('LC', 8):02X}h、異常の印 {'あり' if G.H.lamp(s) else 'なし'}、ふつうの所の語 {s.word(la):04X}h、合図 {s.we_seen} 回", flush=True)
    OPEN = 0


if __name__ == "__main__":
    if sys.argv[-1] == "mask": MASK = True; sys.argv.pop()
    use()
    if sys.argv[1] == "line": line(sys.argv[2]); sys.exit()
    if sys.argv[1] == "guard":                         # guard.py の実行の部分を、直した配線を入れた guard の中で走らせる
        sys.argv = ["guard.py", *sys.argv[2:]]; tree = ast.parse(Path(G.__file__).read_text(encoding="utf-8")); tree.body = [n for n in tree.body if isinstance(n, ast.If)][-1].body
        exec(compile(tree, G.__file__, "exec"), vars(G))
    else: K.main()
