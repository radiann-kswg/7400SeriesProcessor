"""twin.py（111 個の形）で、封をした後は「WIP だから書ける」を効かせない形（机上の模型。審査前、採用していない）。IC は 111 個のまま。

    python3 -B narrow.py capture     設計側の 2026-12-30 09:59 の反例（capture.py）。写しの時計 HCK・WK_n が 2 us だけ L になった後に、鍵盤に置いた語を書こうとする（元の形は narrow.py capture 111）
    python3 -B narrow.py recover     その反例の後の戻し方。鍵盤の語が写しに入った個体で、停電した語 35h・00h を書こうとし、DISCARD の後にもう一度書く
    python3 -B narrow.py pulse       書込みの合図（記録 PWER_n・本体 PWE_n）が L の間に、線 1 本が 2 us だけ反対になると、合図が切れるか（4 並列）
    python3 -B narrow.py marks|cases|cuts|faults|rearm|latch|full|stuck      twin.py の同じ名前の試験を、この形で

    B22 の 2 番 = WIPX_n OR SEALX（WSX_n）。書いてよいのは、①ふだんの登録（OWN）②停電した語（WIP で、まだ封をしていない）③番地が照合の数 E と同じ、の 3 つ。
    停電の後に写しの時計が余分に立ち上がると、停電した語が K へ移って封が閉じる。鍵盤の語が写しに入って WIP が 1 でも、②が効かないので、E と違う番地は書けない。
    作り方の案: WIPX_n を作るダイオード 2 個の共通の線を、SEAL_n・SEAL2_n（B21・B29 の 8 番。いまは空き）をゲートにした MOSFET 2 個の直列で切り、引上げで H にする。
"""
import sys
from copy import deepcopy
from multiprocessing import Pool
OLDFORM = "111" in sys.argv[2:]
import twin as T
S, C, X, W, MS = T.S, T.C, T.X, T.W, T.MS; LA, WORD, OLD = T.LA, T.WORD, T.OLD
if not OLDFORM: T.MOVE.append(("B22", 2, "WIPX_n", "WSX_n")); T.FROM["WSX_n"] = (("WIP_n", "WIP2_n", "SEAL", "SEAL2"), lambda a, b, c, d: a & b | c | d)


def capture():
    """停電した後と、35h・00h を直してもう一度停電した後に、語を鍵盤に置いてから HCK か WK_n を 2 us だけ L にし、WRITE INST を 1 回押す。続けて同じ語をもう 1 回、入れ直してもう 1 回。"""
    T.init(); base = S.cut(); X.lone(X.new()); bad = n = 0
    for sealed in (0, 1):
        if sealed: assert W.put1(base, LA, WORD)[0] and W.put1(base, 0, OLD)[0]; base = S.again(base)
        for net in ("HCK", "WK_n"):
            for a, w in ((LA + 2, 0x4321), (LA, WORD ^ 1), (LA, WORD), (0, OLD), (0, 0x5555)):
                s = deepcopy(base); s.switch(write=True); s.go(10 * MS); s.load(a, w); s.go(MS); was = X.dump(s); C.blip(s, net, 0, 2000); s.go(MS); c = s.seen_r, s.we_seen
                r = [W.put1(s, a, w)[:2]]; d = s.seen_r - c[0], s.we_seen - c[1]; same = X.dump(s) == was; r.append(W.put1(s, a, w)[:2]); t = S.again(s); r.append(W.put1(t, a, w)[:2]); kept = (LA, WORD) in (W.kept(t), S.old(t)); run = X.run(t); hit = a and any(k[0] for k in r) and (a, w) != (LA, WORD); n += 1; bad += bool(hit or not kept or run)
                print(f"- {'直しの後の再断' if sealed else '途中で停電'}、{net}、{a:02X}h←{w:04X}h: 書けたか {[k[0] for k in r]}、異常の印 {[k[1] for k in r]}、最初の合図（記録／本体）{d}、記憶と記録は前のまま {same}、35h の記録 {kept}、走った {run}", flush=True)
    print(f"外れ（00h と停電した語のほかを書けた・35h の記録が消えた・走った）: {bad}/{n}")


def recover():
    T.init(); base = S.cut(); out, say = S.tally()
    for net in ("HCK", "WK_n"):
        s = deepcopy(base); s.switch(write=True); s.go(10 * MS); s.load(LA + 2, 0x4321); s.go(MS); C.blip(s, net, 0, 2000); s.go(MS); s = S.again(s); say(f"{net} の余分な立上りの後、もう一度停電。写し・封をした語・印（WIP・SEAL）", (W.kept(s), S.old(s), S.flags(s)), ((LA + 2, 0x4321), (LA, WORD), (1, 1)))
        was = X.dump(s); r = [W.put1(deepcopy(s), a, w)[:2] for a, w in ((LA, WORD), (0, OLD))]; say("  35h と 00h を書こうとする（書けたか、異常の印）", r, [(False, 0), (False, 1)])
        S.press(s); say("  DISCARD の後も、記憶・記録・封をした語は前のまま", (X.dump(s) == was, S.old(s), S.flags(s)), (True, (LA, WORD), (0, 1)))
        say("  35h → 00h を書き直せる。封をした語は残る", (W.put1(s, LA, WORD)[:2], W.put1(s, 0, OLD)[:2], S.old(s)), ((True, 0), (True, 0), (LA, WORD))); say("  照合の前に走るか", X.run(s), 0)
    print(f"外れ {out.count(False)}/{len(out)}")


AT = {}
def lows(s, ms=100):
    """この先 ms の間に PWER_n と PWE_n が L になった区間（始まりの時刻, 幅 ns）。"""
    out, since, put, t0 = {"PWER_n": [], "PWE_n": []}, {}, s.put, s.t
    def watch(n, x, who):
        a = s.v.get(n); put(n, x, who); b = s.v.get(n)
        if n in out and a != b:
            if b == 0: since[n] = s.t
            elif n in since: out[n].append((since[n] - t0, s.t - since[n]))
    s.put = watch; s.go(ms * MS); del s.put; return out
def ready():
    s = X.new(); s.switch(write=True); s.go(10 * MS); s.load(LA, WORD); s.set_keys({X.WI}); return s
def pulse1(job):
    port, net, x = job
    if not AT:
        t = lows(ready())
        for k in t: s = ready(); s.go(t[k][0][0] + 10_000); assert s.v[k] == 0; AT[k] = s
    s = deepcopy(AT[port])
    if s.v.get(net) == x: return job, None
    u = deepcopy(s); C.blip(s, net, x, 2000); now = s.v[port]; w = []
    for k in (u, s):
        n = 0
        while k.v[port] == 0 and n < 200: k.go(500); n += 1
        w.append(n / 2)
    return job, (now, w[0], w[1] + 2)
def pulse():
    T.init(); have = X.new().v; nets = [n for n in dict.fromkeys(S.NETS + ["END2_n", "DONE_n"]) if n in have and n not in ("PWER_n", "PWE_n")]
    with Pool(4, T.init) as p: res = [r for r in p.map(pulse1, [(k, n, x) for k in ("PWER_n", "PWE_n") for n in nets for x in (0, 1)], chunksize=4) if r[1]]
    print(f"線 {len(nets)} 本、{len(res)} 通り。合図の始まりから 10 us の所で 2 us だけ反対にする")
    for k in ("PWER_n", "PWE_n"): print(f"- {k}: 途中で切れた、または長さが 1 us より大きく変わったもの: " + ("、".join(f"{j[1]}={'LH'[j[2]]}（崩した直後の合図 {'LH'[r[0]]}、残り {r[1]:.1f} → {r[2]:.1f} us）" for j, r in res if j[0] == k and (r[0] or abs(r[1] - r[2]) > 1)) or "なし"))


if __name__ == "__main__":
    a = sys.argv[1]
    if a == "capture": capture()
    elif a == "pulse": pulse()
    elif a == "recover": recover()
    elif a == "marks": T.marks()
    else: T.init(); X.lone(X.new()); {"cases": S.cases, "cuts": S.cuts, "faults": S.faultsall, "rearm": S.rearm, "stuck": lambda: X.faults(X.NEAR + X.MANY), "full": C.full, "latch": T.B.latch}[a]()
