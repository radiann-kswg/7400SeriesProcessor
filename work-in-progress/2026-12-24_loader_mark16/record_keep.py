"""record.py（復旧記録まで配線した 76 個の形）で、記録を読み返す間の電流を減らす配線（枠の担当の 8.7 節の ①＋②）を実際に入れて試す（机上の模型。審査前、採用していない）。

    python3 -B record_keep.py          正常な語、記録が書けない故障、停電、読み返しの間の線の持ち主、分け方の故障
    python3 -B record_keep.py stuck    線 1 本の固着（始めから・途中から）
    python3 -B record_keep.py ops      正常な操作と、片側が書けない 256 通り、電源投入 200 通り

足すもの（3 個、計 79 個）と、つなぎ替え:
    M10・M11 74x541  RQ を受けて CQ へ出す（いつも許可）。比べる IC（U35・U36・U37・N3・N4）は RQ でなく CQ を見る（①）
    M12 74x08        LOE_n（J12 へ）= LOEW_n AND REC_n、WSB_n = WSAFE_n AND REC_n、IDXW = IDX3 AND EOE_n、CMP_n = LBUF AND EOE_n
    U23 の 11 番を LOEW_n（送る 2 区間だけ L。もとの LOE_n）と名前を分け、番地の切替（U27）・書込みの合図（U38 の 5 番）・記録の許可（M9 の 5 番）はこれを見る。
    J12 の LOE_n とローダの出力の許可（U25 の 15 番、U30 の 9 番、U39 の 1 番）は、記録の組の間ずっと L になり、記憶は PD へ出ない（②）
    IDXW: 記録を読み返す間は、ローダは語でなく解錠の型を PD へ出す。語を出したままだと、記録を読む切替（EOE_n・TOFF）が壊れたとき、自分の語どうしを比べて「合」になる
    CMP_n: 入力語との比較の許可（U30 の 1 番。もとは LBUF）。LBUF のままだと、ローダが PD を持つ間は比較が止まり、正常でも異常の印になる。「記憶が PD を持つか、記録が RQ を持つ」ときに比べる
    V2 の空き 74x132: BUSY_n = NAND(LOCK, ERR_n)。REC_n の材料を LOCK_n からこれへ替え、記録の許可（CE_n）も GY0_n から REC_n へ替える。record.py の形は、記録の組で異常になって止まると、記録の 2 個が許可されたまま残る
"""
import sys
from collections import Counter
from multiprocessing import Pool
import record as Q
from record import H, LA, OLD, R, WORD


def wire(rec=1):
    def more(part):
        new = OLDWIRE(1)(part); by = {n[0]: n[3] for n in new}
        def put(ref, k, was, now): d, p = (by[ref], "p") if ref in by else (part[ref]["pins"], ""); assert d.get(f"{p}{k}", "NC") == was, (ref, k, d.get(f"{p}{k}")); d[f"{p}{k}"] = now
        for r in ("U35", "U36", "U37", "N3", "N4"):
            d, p = (by[r], "p") if r in by else (part[r]["pins"], "")
            for k in Q.SEVEN: assert d[f"{p}{k}"].startswith("RQ"); d[f"{p}{k}"] = "C" + d[f"{p}{k}"][1:]
        for r, k in (("U23", 11), ("U27", 2), ("U38", 5)): put(r, k, "LOE_n", "LOEW_n")
        put("M9", 5, "LBUF_n", "LOEW_n"); put("U38", 9, "WSAFE_n", "WSB_n"); put("U39", 13, "WSAFE_n", "WSB_n"); put("U25", 13, "IDX3", "IDXW"); put("U30", 10, "IDX3", "IDXW")
        put("U30", 1, "LBUF", "CMP_n"); put("V2", 11, "NC", "BUSY_n"); put("V2", 12, "VCC", "LOCK"); put("V2", 13, "VCC", "ERR_n"); put("S2", 13, "LOCK_n", "BUSY_n")
        for h in (0, 1): new.append((f"M{10 + h}", "74x541", 20, dict(p1="GND", p19="GND") | {f"p{i + 2}": f"RQ{8 * h + i}" for i in range(8)} | {f"p{18 - i}": f"CQ{8 * h + i}" for i in range(8)}))
        new.append(("M12", "74x08", 14, dict(p1="LOEW_n", p2="REC_n", p3="LOE_n", p4="WSAFE_n", p5="REC_n", p6="WSB_n", p9="IDX3", p10="EOE_n", p8="IDXW", p12="LBUF", p13="EOE_n", p11="CMP_n")))
        return new
    return more


OLDWIRE = Q.wire


class Sim(Q.Sim): CE = "REC_n"


Q.wire, Q.Sim = wire, Sim


def init(): return Q.set_form()


def holder(job):
    """記録を読み返す間（EOE_n が L）に、PD の線を記憶が出していた時間と、誰も出していない時間、RQ・PD でぶつかった時間（µs）。"""
    seed, v = job; s = Q.start(seed, LA, v); s.set_keys({Q.WI}); n = Counter(); last = s.t; end = s.t + 60 * Q.MS
    while s.t < end:
        s.go(2_000); d = (s.t - last) / 1000; last = s.t
        if s.v["EOE_n"]: continue
        n["読み返す間"] += d; w = [set(k for k, x in s.drv.get(f"PD{i}", {}).items() if x is not None) for i in range(16)]
        n["記憶が PD を持つ"] += d * any("mem" in x for x in w); n["PD を誰も出さない"] += d * any(not x for x in w)
    return job, {k: round(x / 1000, 2) for k, x in n.items()}


def split(job):
    """記録を読む切替の故障（始めから）と、記録が書けない故障を重ねる。印が出れば、切替の故障は記録の確かめを素通りさせていない。"""
    seed, net, x, v = job; s = Q.start(seed, LA, v)
    for m in s.rec: st = m.step; m.step = lambda t, adr, dq, we, oe, ce, st=st: st(t, adr, dq, 1, oe, ce)
    if net: s.fault(net, x)
    Q.write(s); return (f"{net}={'LH'[x]}" if net else "切替は正常"), ("印あり" if H.lamp(s) else "印なし"), ("記憶は元のまま" if all(s.word(i) == OLD ^ i for i in range(256)) else "記憶が変わった")


if __name__ == "__main__":
    n = init()
    if "ops" in sys.argv:
        with Pool(4, init) as pool: print(f"IC {n} 個（記録の EEPROM 2 個を含む）: 電源投入の直後に異常の印 {sum(pool.map(H.boot, range(1, 201), chunksize=5))}/200", flush=True)
        R.I.CL.done = Q.settled; R.K.set_form = lambda f: init(); sys.argv = ["mark16.py", R.L.BASE]; R.K.main(); sys.exit()
    with Pool(4, init) as pool:
        if "stuck" in sys.argv:
            nets = R.I.netlist(); got = {(a, x, t is None): k for k, (a, x, t, _) in pool.imap_unordered(Q.stuck, R.I.table(nets), chunksize=4)}
            bad = {f"{'始' if b else '途'} {a}={'LH'[x]}": k for (a, x, b), k in got.items() if not any(w in k for w in H.MARKED)}
            print(f"IC {n} 個: 線 {len(nets)} 本、固着 {len(got)} 通り、印が出ないまま誤る {len(bad)} 通り"); [print(f"- {k}: {c}") for k, c in Counter(got.values()).most_common()]
            print("印が出ないもの:", "、".join(f"{a}〔{k}〕" for a, k in sorted(bad.items())) or "無い"); sys.exit()
        jobs = [(s, a, v, o) for s in (7, 12, 23) for a in (0x35, 0x00, 0xFF, 0x55, 0xAA) for v in (WORD, 0xF835, 0xF935, 0xF800, 0xFF00, 0x0000, 0xFFFF) for o in (None, 0xF835, 0xF935)]
        g = pool.map(Q.words, jobs, chunksize=4); print(f"## 正常な 2 語ずつ（{len(jobs)} 組、IC {n} 個）: 外れ {[j for j, ok, _ in g if not ok]}、IC どうしのぶつかりの最長 {max(f for *_, f in g)} ns", flush=True)
        print("\n## 記録を読み返す間の PD（ms）"); [print(f"- 種 {j[0]}・語 {j[1]:04X}h: {r}") for j, r in pool.map(holder, [(s, v) for s in (7, 12, 23) for v in (WORD, 0xFFFF)])]
        g = pool.map(Q.norec, [(s, side, v) for s in (7, 12) for side in ((0,), (1,), (0, 1)) for v in (WORD, 0xF835, 0x0000, 0x5AA5)], chunksize=2); print("\n## 記録の下位・上位・両方が書けない（24 通り）"); [print(f"- {'、'.join(k)}: {c}") for k, c in Counter(r for _, r in g).items()]
        g = pool.map(split, [(s, a, x, v) for a, x in ((None, 0), ("EOE_n", 1), ("EOE_n", 0), ("TOFF", 0), ("TOFF", 1), ("LOEW_n", 1), ("LOEW_n", 0), ("IDXW", 1)) for s in (7, 12) for v in (WORD, 0x0000, 0xFFFF)]); print("\n## 記録が書けず、記録を読む切替も固着（2 つ重ね、種 2 × 語 3）", flush=True); [print(f"- {'、'.join(k)}: {c}") for k, c in Counter(g).items()]
        g = pool.map(Q.cutoff, [(s, us) for s in (7, 12) for us in range(12_000, 160_000, 1000)], chunksize=4); print("\n## 書込みの途中の停電（種 7・12 × 12〜159 ms、1 ms おき）", flush=True)
        t = {}; [t.setdefault(r, []).append(us // 1000) for (_, us), r in g]; [print(f"- {k}: {len(x)} 回（{min(x)}〜{max(x)} ms）") for k, x in sorted(t.items(), key=lambda a: min(a[1]))]
