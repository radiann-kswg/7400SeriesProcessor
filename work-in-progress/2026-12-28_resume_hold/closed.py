"""word_hold.py（100 個の形）と late_read.py（mrsb5w）を重ね、設計側の 2026-12-29 04:01 の反例を止める直しを足した形（机上の模型。審査前、採用していない）。IC 1 個増で 101 個。

    python3 -B closed.py cases      設計側の反例と、その時刻・線を広げた試験
    python3 -B closed.py wrong      最後の語が 1 bit 違うときに、線 1 本が 1 µs だけ切れる場合（4 並列）
    python3 -B closed.py quick|regress|stuck24|full|glitch|stuck|mid|latch|bits      word_hold.py・battery.py の同じ名前の試験を、この形で
    python3 -B closed.py drop <直しの記号 …> <上の名前>      直しを外して回す（試験が効いていることの確かめ。A・B・C・D・F）

    A  一致を 2 回、別の時刻に見る。数 B1 は CHK_n の終わりに取った SAME で進み、番地 LC と B10 は、その後の区間（PH3_n が L）で VEQ_n がまだ L のときだけ進む（B18 の空き）
    B  2 本目の走る許可の「STOP を見た」を、ARMED とは別の FF（U8 の空き）に持つ。ARM2 の次の値 A2D = R2 AND (ARM2 OR STOP)、RUN_SW2 = A2D AND RUN（足す IC の B20 74x08 と、B18 の空き）
    C  電源を入れた直後（POR が H の間）、FREE でない形はどれも HOLD へ戻す。HOLD_n を引く MOSFET の道を 1 本足す（POR と、Q2 か Q1B。MOSFET 3 個。IC は増えない）
    D  期待値を出す合図（WOE_n が L。記録の EEPROM へ値を書く合図と、記憶へ最後の語を書く合図）の前に、線に出ている語を電池の写しと比べる。違えば合図を出さずに異常で止まる
       （比べるのはいまある U35・U36。止めるのは番地の違いを止めている X1 の空いた入力。B17・B18・B20 の空き。D は B で空く B17 の門を使う）
    F  読み返しの窓を W0 AND W1 でなく、W1 と、W1 を UPD で 1 つ遅らせた W1D（U8 の空き）で作る。2 つの線は同時には変わらないので、短い合図が出ない
"""
import sys
from copy import deepcopy
from multiprocessing import Pool
import battery as B
import resume as X
import late_read as L
import word_hold as W

F, G, R, V, H, MS = X.F, X.G, X.R, X.V, X.H, X.MS; HOLD, FREE, LA, WORD = X.HOLD, X.FREE, X.LA, X.WORD; assert F is L.F; OFF = set(); START = W.init; WIRE = W.wire
FIX = dict(A=[("B9", 1, "PH3_n", "PV_n"), ("B18", 4, "GND", "PH3_n"), ("B18", 5, "GND", "VEQ_n"), ("B18", 6, "NC", "PV_n")],
           B=[("B18", 12, "GND", "ARM2"), ("B18", 13, "GND", "RUN_K"), ("B18", 11, "NC", "A2S"), ("B20", 1, "GND", "A2S"), ("B20", 2, "GND", "R2"), ("B20", 3, "NC", "A2D"), ("U8", 14, "GND", "A2D"), ("U8", 15, "NC", "ARM2"),
              ("B20", 4, "GND", "A2D"), ("B20", 5, "GND", "RUNREQ"), ("B20", 6, "NC", "RUN_SW2"), ("B17", 4, "RUN_SW2", "NC"), ("B17", 5, "ARMED_n", "GND"), ("B17", 6, "RUN_K", "GND")],
           D=[("U30", 1, "CMP_n", "CMPX_n"), ("B20", 9, "GND", "CMP_n"), ("B20", 10, "GND", "WOE_n"), ("B20", 8, "NC", "CMPX_n"), ("B17", 5, "GND", "WOE_n"), ("B17", 4, "NC", "WOE"), ("B20", 12, "GND", "DIFF"), ("B20", 13, "GND", "WOE"), ("B20", 11, "NC", "BADR"),
              ("B17", 11, "GND", "BADR"), ("B17", 13, "NC", "BADR_n"), ("B18", 9, "GND", "OKZ"), ("B18", 10, "GND", "WOE"), ("B18", 8, "NC", "OKZW"), ("X1", 4, "OKZ", "OKZW"), ("X1", 5, "OKZ", "BADR_n")],
           F=[("U8", 13, "GND", "W1"), ("U8", 12, "NC", "W1D"), ("N16", 12, "W0", "W1D")])


def wire(was):
    def more(part):
        new = WIRE(was)(part) + [("B20", "74x08", 14, {f"p{k}": "GND" for k in (1, 2, 4, 5, 9, 10, 12, 13)})]; by = {n[0]: n[3] for n in new}
        for k, moves in FIX.items():
            for ref, pin, a, b in moves if k not in OFF else (): d, p = (by[ref], "p") if ref in by else (part[ref]["pins"], ""); assert d.get(f"{p}{pin}", "NC") == a, (ref, pin, d.get(f"{p}{pin}")); d[f"{p}{pin}"] = b
        return new
    return more


def init(off=None):
    if off: OFF.update(off)
    if "B" in OFF: OFF.add("D")
    F.wire = lambda form, was: L.late(L.BASE(form, was)); W.wire = wire; n = R.SET; R.SET = lambda *a: (lambda k: k - (k == 96))(n(*a))      # word_hold.py の数の検査（95 ＋ 2）は、足した B20 を除いて見る
    START(); R.SET = n; put = X.Sim.put; X.Sim.fold = 0
    def fold(s, net, x, who):
        """C: POR が H の間、FREE（Q1 = H・Q2 = L）でなければ HOLD_n を L に引く。word_hold.py の again が X.Sim に写しを置くので、クラスは替えずに put だけ包む。"""
        put(s, net, 0 if s.fold and net == "HOLD_n" and who == "pull" else x, who); v = s.v
        if "C" in OFF or not s.since or "Q2B" not in v or "POR" not in v: return
        f = int(v["POR"] and (v["Q2"] or v["Q1B"]))
        if f != s.fold: s.fold = f; put(s, "HOLD_n", 0 if f else 1 - s.since["HOLD_n"][0], "pull")
    X.Sim.put = fold


W.init = X.init = init
X.NEAR += "PV_n ARM2 A2S A2D BADR BADR_n WOE WOE_n CMPX_n OKZW DIFF W1D EOE_n".split()


def blip(s, net, x, ns=1000): s.fault(net, x); s.go(ns); del s.stuck[net]; s.put(net, None, "fault")


def last(at, net, x, ns=1000, bit=1, seed=7):
    """255 語まで済み、最後の語が 1 bit 違う。照合キーを押して at ns 後に、線を ns だけ x にする。解除して走ってしまうか。"""
    s = X.new(HOLD, seed=seed); X.setcount(s, 255); s.load(255, s.word(255) ^ bit); s.set_keys({X.CHK}); s.go(at); blip(s, net, x, ns); s.go(40 * MS - at - ns); s.set_keys(set()); s.go(35 * MS); n = X.count(s), s.v["DONE"], s.v["DONE2"]; X.key(s, X.REL); return n, s.pos, X.run(s)


def cases():
    out = []; say = lambda what, got, want: (out.append(got == want), print(f"- {'○' if got == want else '×'} {what}: {got}" + ("" if got == want else f"（求めた値 {want}）"), flush=True))
    s = X.new(HOLD); X.setcount(s, 255); s.load(255, s.word(255) ^ 1); e = edge(s); hits = [d for d in range(-3000, 3001, 250) if last(e + d, "VEQ_n", 0)[2]]; say(f"最後の語が 1 bit 違い、取る瞬間（押して {e} ns）の前後 3 µs で VEQ_n が 1 µs だけ L。走った時刻", hits, [])
    for net, both in (("FREE1_n", (0, 0)), ("FREE2_n", (1, 1)), ("FREE1_n", (1, 1)), ("FREE2_n", (0, 0)), ("FREE1_n", HOLD), ("FREE2_n", HOLD)):
        s = X.new(both); a = s.pos; blip(s, net, 0); s.go(10 * MS); say(f"(Q1, Q2) = {both if both else '(0, 1)'} で電源が切れ、入れ直した後に {net} が 1 µs だけ L。走ったか", X.run(s), 0)
    s = X.new(HOLD); X.setcount(s, 256); s.set_keys({X.REL}); s.go(37 * MS); m = tuple(s.mark); t = W.again(s); say(f"解除の途中（{m}）で停電し、入れ直した後", (t.pos, X.run(t)), (HOLD, 0))
    for net, x in (("", 0), ("APRE_n", 0), ("ARMED", 1), ("ARMED_n", 0), ("ARM2", 1), ("A2S", 1), ("A2D", 1), ("RUN_SW2", 1), ("RUN_SW", 1)):
        s = X.new(HOLD); X.setcount(s, 256)
        if net: s.fault(net, x)
        say(f"解除の直後に RUN のまま（{net or '正常'}{'=' + 'LH'[x] if net else ''}）。STOP の前に走ったか", X.early(s)[3], 0)
    s = X.new(); s.switch(write=True); s.go(10 * MS); s.load(LA, WORD); s.set_keys({X.WI}); s.go(100 * MS)
    for w in (WORD ^ 1, WORD ^ 0x8000, WORD ^ 0xFFFF): u = W.again(s); was = X.dump(u); r = W.put1(u, LA, w); say(f"停電の後、同じ番地に違う値 {w:04X}h。書けたか・印・変わった番地、記憶と記録が前のまま、写し", (r, X.dump(u) == was, W.kept(u)), ((False, 1, []), True, (LA, WORD)))
    u = W.again(s); was = X.dump(u); r = W.put1(u, LA + 2, 0x4321); say("  違う番地", (r, X.dump(u) == was), ((False, 1, []), True)); u = W.again(s); say("  同じ番地・同じ値なら書ける（00h には、停電の前の印がある）", (X.dump(u)[0][0] == 0xF800 | LA, W.put1(u, LA, WORD)), (True, (True, 0, [LA])))      # 00h の印 F8aa は、停電の前に書けている
    for seed in (7, 12, 23, 1, 2, 3):
        s = X.new(seed=seed); log = []; put = s.put
        def watch(n, x, who, s=s, put=put, log=log): a = s.v.get(n); put(n, x, who); n in ("PWER_n", "EOE_n") and s.v.get(n) != a and log.append((s.t, n, s.v[n]))
        s.put = watch; r = W.put1(s, LA, WORD); end = max([t for t, n, x in log if n == "PWER_n"] or [0]); on = [round((t - end) / 1e6, 2) for t, n, x in log if n == "EOE_n" and x == 0 and t > end]; say(f"種 {seed}: 1 語書く。最後の合図から読み返しの始まりまで（ms）と回数、合図の数", (r, len(on), min(on or [0]) > 10.15, s.seen_r, s.we_seen), ((True, 0, [0, LA]), 1, True, 4, 12)); print("  ", on)
    print(f"\n外れ {out.count(False)}/{len(out)}")


def edge(base):
    """照合キーを押してから、結果を取る瞬間（CHK_n の立上り）までの時間。走査の位相で変わるので、模型ごとに測る。"""
    s = deepcopy(base); t0 = s.t; got = []; put = s.put
    def watch(n, x, who): a = s.v.get(n); put(n, x, who); a == 0 and n == "CHK_n" and s.v[n] == 1 and got.append(s.t - t0)
    s.put = watch; s.set_keys({X.CHK}); s.go(40 * MS); return got[0]


def spots(e): return sorted([e - MS + k * 7 * MS // 80 for k in range(41)] + [e + d for d in range(-3500, 3501, 500)])
def ready(n, bit):
    s = X.new(HOLD); X.setcount(s, n); s.load(n, s.word(n) ^ bit); return s


def slip(job):
    """最後の語が 1 bit 違う。取る瞬間の 1 ms 前から 2.5 ms 後まで 56 の時刻に 1 µs の切れ。数と番地の 256 の印が両方そろったら、解除して走らせる。"""
    net, x = job; base = ready(255, 1); e = edge(base); base.set_keys({X.CHK}); now = 0; hit = []; half = 0
    for at in spots(e):
        base.go(at - now); now = at; s = deepcopy(base); blip(s, net, x); s.go(e + 12 * MS - at - 1000); d = s.v["DONE"], s.v["DONE2"]; half += d in ((0, 1), (1, 0))
        if d == (1, 1): s.set_keys(set()); s.go(35 * MS); X.key(s, X.REL); X.run(s) and hit.append(at - e)
    return job, hit, half


def wrong():
    with Pool(4, init, (OFF,)) as p: res = p.map(slip, [(n, x) for n in X.NEAR for x in (0, 1)], chunksize=1)
    print(f"線 {len(X.NEAR)} 本、{len(res) * 56} 回。違う最後の語のまま、解除して走ったもの {sum(len(h) for _, h, _ in res)}: " + "、".join(f"{j[0]}={'LH'[j[1]]}（取る瞬間から {h[0]} ns ほか {len(h)}）" for j, h, _ in res if h) + f"\n256 の印が片方だけ出たもの {sum(k for *_, k in res)}（{sum(k > 0 for *_, k in res)} 通り）")


def glitch(job):
    """resume.py の glitch と同じ（00h の正しい語、1 µs の切れ）。時刻を、結果を取る瞬間から数える。"""
    net, x = job; base = ready(0, 0); e = edge(base); base.set_keys({X.CHK}); now = 0; out = []
    for at in spots(e): base.go(at - now); now = at; s = deepcopy(base); blip(s, net, x); s.go(40 * MS - at - 1000); s.set_keys(set()); s.go(35 * MS); out.append((X.count(s), s.num("LC", 8), (at - e) / MS))
    return job, out


X.glitch = glitch


def full():
    """35h を書いている途中（100 ms）で停電した後の手順を通す。写しを持つ形では、停電の後の最初の 1 語は、書きかけの語（写しと同じ番地・同じ値）だけが書ける。
    だから 35h を書き直す → 照合。00h には停止の命令 F835 が残っているので 00h で 1 回止まる → 00h を書き直す → 00h から 256 語 → 解除 → RUN。一覧（原本）は 35h だけ WORD、ほかは OLD ^ 番地。"""
    book = [X.OLD ^ a for a in range(256)]; book[LA] = WORD; s = X.new(); s.switch(write=True); s.go(10 * MS); s.load(LA, WORD); s.set_keys({X.WI}); s.go(100 * MS); s = W.again(s)
    print("書きかけの語", hex(s.word(LA)), "一覧", hex(book[LA]), "00h", hex(s.word(0)), "写し", W.kept(s), "走ったか", X.run(s)); r = W.put1(s, LA, WORD); print("35h を書き直す", r); assert r[:2] == (True, 0); s.switch(write=False); s.go(5 * MS); s.load(0, book[0]); a, stops = 0, []
    while a < 256:
        s.load(s.num("LC", 8), book[a]); X.key(s, X.CHK)
        if X.count(s) == a + 1: a += 1
        else:
            print(f"{a:02X}h で止まる（数 {X.count(s)}、番地 {s.num('LC', 8):02X}h）。解除して走るか", (X.key(s, X.REL), s.pos, X.run(s))[1:], flush=True); stops.append(a); assert len(stops) < 4, stops
            s.switch(write=True); s.go(10 * MS); s.load(a, book[a]); X.write(s); s.switch(write=False); s.go(5 * MS); s.load(0, book[0]); print("書き直すと", s.word(a) == book[a], "、数は", X.count(s)); a = 0
        if a % 64 == 0 and a: print(a, s.v["DONE"], s.v["DONE2"], flush=True)
    assert stops == [0], stops
    r = X.run(s); X.key(s, X.REL); r = r, s.pos, X.run(s), X.dump(s)[0] == book; print("解除の前の RUN", r[0], "、解除の後", r[1:3], "、記憶が一覧と同じ", r[3]); assert r == (0, FREE, 1, True), r


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[0] == "drop": OFF.update(a[1:-1]); a = a[-1:]
    init(); X.lone(X.new())
    if a[0] == "stuck": X.faults(X.NEAR + X.MANY)
    else: {"cases": cases, "wrong": wrong, "quick": W.quick, "regress": X.quick, "stuck24": W.stuck, "full": full, "glitch": X.glitches, "mid": X.mids, "latch": B.latch, "bits": X.bits}[a[0]]()
