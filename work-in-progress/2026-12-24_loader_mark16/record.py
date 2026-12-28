"""書く前に、番地ごとの語を別の EEPROM 2 個へ記録する形（EEPROM の案の「復旧記録」）を、hold_copy.py の 71 個の形に実際に配線して足す（机上の模型。審査前、採用していない）。

    python3 -B record.py          正常な語、記録が書けない故障、書込みの途中の停電（4 並列で約 5 分）
    python3 -B record.py stuck    線 1 本の固着（始めから・途中から）。hold_copy.py と同じ試し方（約 10 分）
    python3 -B record.py ops      正常な操作と、片側が書けない 256 通り、電源投入 200 通り

足すもの（5 個）:
    M5・M6 AT28C64B  記録専用。番地は LA（A8〜A12 は pmem と同じく LA0・LA1 へ）。書く語と同じ番地に、同じ語を持つ
    M7・M8 74x541    PD を受けて RQ へ出す。比べる IC（U35・U36・U37・N3・N4）は全部、PD でなく RQ を見る
    M9 74x00         GY0 = REC_n の反転、EOE_n = 記録を読み返す間だけ L（その間 M7・M8 は止める）、R0_n = 記録の組が済んでいない（A4 の 12 番 → EQA → 完了の条件）
手順: U21 の始めの値を 1 組目から 0 組目に替え（5 番を GND へ）、0 組目で語を記録へ書いて読み返す。合わなければ 1 組目（00 番地の印）へ進まない。
    「記録の組」の合図は 2 本ある。GY0_n は U26 の 4 番、REC_n は G0 OR G1 OR LOCK_n（S2 の空き 2 回路）。1 本だけだと、それが L に固着したとき、記録だけを書いて記録だけを読み、記憶に何も書かないまま次の番地へ進む
    書込みの合図は S3 の空き 2 回路で分ける: PWE_n（J12 へ）= PWE0_n OR GY0、PWER_n（記録へ）= PWE0_n OR GY0_n
    長さの数え N17 は 15 回で異常なので、4 組 16 回では足りない。時計を UPD（128 Hz）から U1（4060）の 15 番（64 Hz）に替える（上限は約 117 → 約 234 ms）
"""
import sys
from collections import Counter
from multiprocessing import Pool
import hold_copy as H
from hold_copy import OLD, R
from joint import MS, WI
from sim_loader import Eeprom, cell

SEVEN, ODD = H.SEVEN, H.ODD; LA, WORD = 0x35, 0xA55A


def wire(rec=1):
    def more(part):
        new = H.wire(1, 1)(part); by = {n[0]: n[3] for n in new}
        def put(ref, k, was, now): d, p = (by[ref], "p") if ref in by else (part[ref]["pins"], ""); assert d[f"{p}{k}"] == was, (ref, k, d[f"{p}{k}"]); d[f"{p}{k}"] = now
        for r in ("U35", "U36", "U37", "N3", "N4"):
            d, p = (by[r], "p") if r in by else (part[r]["pins"], "")
            for k in SEVEN: assert d[f"{p}{k}"].startswith("PD"), (r, k, d[f"{p}{k}"]); d[f"{p}{k}"] = "RQ" + d[f"{p}{k}"][2:]
        put("U21", 5, "VCC", "GND"); put("U26", 4, "NC", "GY0_n"); put("U24", 10, "LOCK", "GY0_n"); put("N6", 9, "G1", "GY0")
        put("U25", 5, "PWE_n", "PWE0_n"); put("N5", 12, "PWE_n", "PWE0_n"); s = by["S3"]; s |= dict(p9="PWE0_n", p10="GY0", p8="PWE_n", p12="PWE0_n", p13="GY0_n", p11="PWER_n")
        put("N8", 4, "NC", "R0L"); put("N9", 4, "NC", "R0H"); put("A4", 12, "EQA_n", "R0_n"); put("N17", 2, "UPD", "CK64")
        by["S2"] |= dict(p9="G0", p10="G1", p8="G_ANY", p12="G_ANY", p13="LOCK_n", p11="REC_n")
        for h in (0, 1): new.append((f"M{7 + h}", "74x541", 20, dict(p1="GND", p19="TOFF") | {f"p{i + 2}": f"PD{8 * h + i}" for i in range(8)} | {f"p{18 - i}": f"RQ{8 * h + i}" for i in range(8)}))
        new.append(("M9", "74x00", 14, dict(p1="REC_n", p2="REC_n", p3="GY0", p4="GY0", p5="LBUF_n", p6="EOE_n", p9="EOE_n", p10="EOE_n", p8="TOFF", p12="R0L", p13="R0H", p11="R0_n")))
        return new
    return more


class Sim(H.Sim):
    """M5・M6 は部品表の外に置き、sim_loader の Eeprom をそのまま使う（CE_n = GY0_n）。"""
    CE = "GY0_n"
    def __init__(s, seed, old=None, **k):
        s.rec = [Eeprom({cell(i): 0xFF for i in range(256)}) for _ in (0, 8)]; s.rbusy = [0, 0]; s.flip = 0; s.seen_r = 0; s.rwe = 1; super().__init__(seed, old, **k); s.seen_r = 0
    def put(s, net, x, who):
        super().put(net, x, who)
        if net in ("PWER_n", "EOE_n", s.CE) or net[:2] in ("RQ", "LA") and net[2:].isdigit(): s.record()
    def record(s):
        v = s.v; we, oe, ce = v["PWER_n"], v["EOE_n"], v[s.CE]; adr = cell(s.num("LA", 8)); t = s.t / 1000; s.seen_r += s.rwe and not we; s.rwe = we
        for i, m in enumerate(s.rec):
            if m.load and t - m.last > 150: m.finish(); s.rbusy[i] = int(m.last * 1000) + 10_150_000; s.after(max(0, s.rbusy[i] - s.t) + 1, ("mem",))
            if m.busy and s.t > s.rbusy[i]: m.busy = False
            n = len(m.load); m.step(t, adr, sum(v[f"RQ{8 * i + b}"] << b for b in range(8)), we, oe, ce)
            if len(m.load) > n: s.after(150_001, ("mem",))
            x = m.cells.get(adr, 255) ^ (0xC0 if m.busy else 0)
            for b in range(8): H.Sim.put(s, f"RQ{8 * i + b}", None if oe or ce or not we else x >> b & 1, "rec")
    def chips(s):
        super().chips()
        if "PWER_n" in s.v: s.record()
    def rword(s, a): return s.rec[0].cells[cell(a)] | s.rec[1].cells[cell(a)] << 8


GO = R.Sim.go


def go(s, d):
    """64 Hz の時計を足して、もとの go を呼ぶ。"""
    end = s.t + d + (Sim.wait if d == 140_000_000 else 0)
    while (k := getattr(s, "next64", s.t + 3_000_000)) <= end:
        GO(s, k - s.t); s.flip ^= 1; s.next64 = k + 7_812_500; s.put("CK64", s.flip, "ext")
    s.next64 = k; GO(s, end - s.t)


Sim.go = go; Sim.wait = 0


def stuck(job):
    """check_loader の stuck は WI から 185 ms で見る。時間切れの上限（約 234 ms）より短いので、書込み中のままなら 200 ms 足して見直す。"""
    r = H.stuck(job)
    if "書込み中のまま" in r[0]: Sim.wait = 200_000_000; r = H.stuck(job); Sim.wait = 0
    return r


def set_form(name="76"): n = R.SET(R.L.BASE, wire()) + 2; R.L.Sim = R.K.Sim = R.I.CL.Sim = Sim; return n


def start(seed, la=LA, word=WORD): s = Sim(seed, lambda a: OLD ^ a); s.load(la, word); s.switch(write=True); return s
def write(s, ms=165): s.set_keys({WI}); s.go(ms * MS); s.set_keys(set()); s.go(35 * MS)
def state(s): return H.lamp(s), s.we_seen, s.seen_r, s.num("LC", 8), {f"{a:02X}h": f"{s.word(a):04X}h" for a in range(256) if s.word(a) != OLD ^ a}, {f"{a:02X}h": f"{s.rword(a):04X}h" for a in range(256) if s.rword(a) != 0xFFFF}


def words(job):
    """番地 a に v を書き、続けて次の番地へもう 1 語。記録・記憶・番地がすべて期待どおりか。"""
    seed, a, v, old = job; s = Sim(seed, lambda i: old if old is not None else OLD ^ i); s.load(a, v); s.switch(write=True); want = {i: s.word(i) for i in range(256)}
    rec = {}
    for k in (0, 1):
        x = a + k & 255; write(s); want[0] = 0xF800 | x; want[x] = v; rec[x] = v
    ok = want == {i: s.word(i) for i in range(256)} and all(s.rword(i) == rec.get(i, 0xFFFF) for i in range(256)) and (H.lamp(s), s.v["LOCK"], s.we_seen, s.seen_r, s.num("LC", 8)) == (0, 0, 24, 8, a + 2 & 255)
    return job, ok, max(s.fight.values(), default=0)


def norec(job):
    """記録の片側（または両方）が書けない。"""
    seed, side, v = job; s = start(seed, LA, v)
    for i in side: st = s.rec[i].step; s.rec[i].step = lambda t, adr, dq, we, oe, ce, st=st: st(t, adr, dq, 1, oe, ce)
    write(s); return job, ("記憶は元のまま" if all(s.word(i) == OLD ^ i for i in range(256)) else "記憶が変わった", "印あり" if H.lamp(s) else "印なし", f"記憶への合図 {s.we_seen}")


def cutoff(job):
    """WI を押してから us の後に電源が落ちたとき、記憶と記録に残っているもの。内部で書いている最中の 1 語は不定として扱う。"""
    seed, us = job; s = start(seed); s.set_keys({WI}); s.go(us * 1000); return job, left(s)


def left(s):
    main, rec = {i: s.word(i) for i in range(256)}, s.rword(LA); wm = any(m.busy or m.load for m in s.mem); wr = any(m.busy or m.load for m in s.rec)
    new = [i for i in range(256) if main[i] != OLD ^ i]; good = rec == WORD and not wr
    if wm: return "記憶を書いている最中、記録は" + ("正しい" if good else "不定")
    if not new: return "記憶は元のまま、記録は" + ("書いている最中" if wr else "正しい" if good else "書く前")
    return f"00h は印 {main[0]:04X}h、記録は" + ("正しい" if good else "不定") + ("、35h も正しい" if main[LA] == WORD else "、35h は書きかけの印" if LA in new else "、35h は元のまま")


DONE = R.I.CL.done


def settled(s):
    """番地は、書込み中の灯が消えてから約 31 µs 後（次の UPD）に進む（65〜76 個のどの形も同じ）。その間に番地を読むと外れに見えるので、100 µs 待ってから比べる。"""
    ok = DONE(s); s.go(100_000); return ok


def init(): set_form()


if __name__ == "__main__":
    n = set_form()
    if "ops" in sys.argv:
        with Pool(4, init) as pool: print(f"IC {n} 個（記録の EEPROM 2 個を含む）: 電源投入の直後に異常の印 {sum(pool.map(H.boot, range(1, 201), chunksize=5))}/200", flush=True)
        R.I.CL.done = settled; R.K.set_form = lambda f: set_form(); sys.argv = ["mark16.py", R.L.BASE]; R.K.main(); sys.exit()
    with Pool(4, init) as pool:
        if "stuck" in sys.argv:
            nets = R.I.netlist(); got = {(a, x, t is None): k for k, (a, x, t, _) in pool.imap_unordered(stuck, R.I.table(nets), chunksize=4)}
            bad = {f"{'始' if b else '途'} {a}={'LH'[x]}": k for (a, x, b), k in got.items() if not any(w in k for w in H.MARKED)}
            print(f"IC {n} 個: 線 {len(nets)} 本、固着 {len(got)} 通り、印が出ないまま誤る {len(bad)} 通り"); [print(f"- {k}: {c}") for k, c in Counter(got.values()).most_common()]
            print("印が出ないもの:", "、".join(f"{a}〔{k}〕" for a, k in sorted(bad.items())) or "無い"); sys.exit()
        jobs = [(s, a, v, o) for s in (7, 12, 23) for a in (0x35, 0x00, 0xFF, 0x55, 0xAA) for v in (WORD, 0xF835, 0xF935, 0xF800, 0xFF00, 0x0000, 0xFFFF) for o in (None, 0xF835, 0xF935)]
        g = pool.map(words, jobs, chunksize=4); print(f"## 正常な 2 語ずつ（種 3 × 番地 5 × 語 7 × 元の中身 3 = {len(jobs)} 組、IC {n} 個）: 外れ {[j for j, ok, _ in g if not ok]}、IC どうしのぶつかりの最長 {max(f for *_, f in g)} ns", flush=True)
        g = pool.map(norec, [(s, side, v) for s in (7, 12) for side in ((0,), (1,), (0, 1)) for v in (WORD, 0xF835, 0x0000, 0x5AA5)], chunksize=2); print("\n## 記録の下位・上位・両方が書けない（24 通り）"); [print(f"- {'、'.join(k)}: {c}") for k, c in Counter(r for _, r in g).items()]
        g = pool.map(cutoff, [(s, us) for s in (7, 12) for us in range(12_000, 160_000, 1000)], chunksize=4); print("\n## 書込みの途中の停電（種 7・12 × 12〜159 ms、1 ms おき）", flush=True)
        t = {}; [t.setdefault(r, []).append(us // 1000) for (_, us), r in g]; [print(f"- {k}: {len(x)} 回（{min(x)}〜{max(x)} ms）") for k, x in sorted(t.items(), key=lambda a: min(a[1]))]
