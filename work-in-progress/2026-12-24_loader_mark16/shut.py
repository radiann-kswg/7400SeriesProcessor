"""個別の停止を、LOCK_n でなく「書込み中でない、または異常の印が出ている」で閉じる形を、配線済みの 65・71・79 個の形で試す（机上の模型。審査前、採用していない）。

    python3 -B shut.py [65|71|79] [2]    正常な 2 語と、U25 の全出力 L の重なり（待機中・押し直し・書込み中）を、元の配線と比べる（4 並列）
    python3 -B shut.py stuck [65|71|79] [2]    線 1 本の固着（始めから・途中から。既定は 79）
    LAST_LOG=記録 python3 -B shut.py all 71|79 [2]    最後の読み返しの間に、全部の線を 1 本ずつ固定する（last_step.py・cut.py all と同じ時刻と場面。約 45 分と 80 分、続きから走れる。
                                              異常の印は 2 つ目の灯も数え、ほかの番地・00 番地・記録の変化も見る。記録は形と配線ごとに別のファイルにする）

枠の担当の案（../2026-12-22_slot_budget/README.md 8.14 節、dr1_rows.py 閉じる。52 個の形に個別の停止だけを足した模型）を、ほかの条件も配線した形へ移したもの。
信号の作り方は形で替わる。IC はどれも増えない:
    65  S3 の空き（12・13 → 11 番）の 74x32 で SHUT = LOCK_n OR ERR
    71  V2 の空き（12・13 → 11 番）の 74x132 で BUSY_n = NAND(LOCK, ERR_n)。74x32 の空きも残るが、79 個の形とそろえた
    79  BUSY_n が record_keep.py にもうあるので、S1〜S3 の入力 5 本をつなぎ替えるだけ
2 を付けると（new = 2）、U23（送る区間と比べる区間を作る 74x138）も直す: 5 番 ERR → 上の信号、6 番 LOCK → S1。S1 を 3 番と 6 番の 2 本で受けるので、どちらか 1 本が外れても、
送る区間が 2 回にならない（pin_open.py で見つけた、U23 の 3 番だけが外れると、印が出ないまま 55h・AAh が化ける故障の直し）。IC は増えない
"""
import sys
from collections import Counter
from multiprocessing import Pool
import hold_copy as H
import record as Q
import record_keep as K
from joint import MS, WI
from record import LA, OLD, R, WORD

STOPS = ("S1", "S2", "S3"); GATES = ((1, 2, 3), (4, 5, 6), (9, 10, 8), (12, 13, 11))


def swap(name, was, once=0):
    def more(part):
        new = was(part); by = {n[0]: n[3] for n in new}; net = "BUSY_n"
        if name == "65": net = "SHUT"; s = by["S3"]; assert s["p12"] == s["p13"] == "GND" and "p11" not in s; s |= dict(p12="LOCK_n", p13="ERR", p11=net)
        if name == "71": s = by["V2"]; assert s["p12"] == s["p13"] == "VCC" and "p11" not in s; s |= dict(p12="LOCK", p13="ERR_n", p11=net)
        n = 0
        for r in STOPS:
            for a, b, y in GATES:
                if by[r].get(f"p{y}", "").startswith("S_"): assert by[r][f"p{b}"] == "LOCK_n"; by[r][f"p{b}"] = net; n += 1
        assert n == 5 and any(net in p.values() for p in by.values())
        if once: u = part["U23"]["pins"]; assert (u["3"], u["5"], u["6"]) == ("S1", "ERR", "LOCK"); u["5"], u["6"] = net, "S1"
        return new
    return more


def init(name, new=1):
    global S, WAIT
    if name == "79": S, WAIT, w, extra = K.Sim, 165, K.wire(), 2
    else: S, WAIT, w, extra = H.Sim, 140, H.wire(*H.FORMS[{"65": "65", "71": "71 写し＋初期化"}[name]]), 0
    n = R.SET(R.L.BASE, swap(name, w, new == 2) if new else w) + extra; R.L.Sim = R.K.Sim = R.I.CL.Sim = S; return n


def longest(s): return max([x for a, x in s.fight.items() if a.startswith("PD")] + [s.t - t for a, t in s.bump.items() if a.startswith("PD")] + [0])


def inner(s):
    """いまローダの IC どうしが向き合っている PD の線の数。"""
    return sum(len({x for w, x in s.drv[f"PD{i}"].items() if x is not None and w not in ("mem", "pmem")}) > 1 for i in range(16))


def press(s): s.set_keys({WI}); s.go((WAIT + 25) * MS); s.set_keys(set()); s.go(35 * MS)


def good(job):
    name, new, seed, word, old = job; init(name, new); s = S(seed, lambda a: old); s.load(LA, word); s.switch(write=True); press(s); press(s)
    return name, new, [s.word(LA), s.word(LA + 1)] == [word] * 2 and s.num("LC", 8) == LA + 2 and not H.lamp(s), longest(s)


def hit(job):
    name, new, when, word, old = job; init(name, new); s = S(7, lambda a: old); s.load(LA, word); s.switch(write=True); r, pin = s.ics["U25"]
    nets = ["BUF_SAFE_n"] + [n for k, n in pin.items() if k in (4, 5, 6, 7, 9, 10, 11, 12) and n != "NC"]
    if isinstance(when, int): s.set_keys({WI}); s.go(when * MS)
    s.fight.clear(); w0 = s.we_seen
    for n in nets: s.fault(n, 0)
    if when == "押し直し": s.go(200 * MS); s.fight.clear(); s.bump = {a: s.t for a in s.bump}; press(s)
    else: s.go(200 * MS)
    return job[:3], longest(s) / MS, inner(s), H.lamp(s), s.we_seen - w0


def after(s, net, x, ms, v, a=LA):
    """last_step.py の after と同じ見方に、2 つ目の灯と、ほかの番地・00 番地の印・記録の語を足したもの。"""
    r = AFTER(s, net, x, ms, v, a); more = []
    if H.lamp(s) and not s.v["ERR"]: r = r.split("・")[0] + "・異常の印（2 つ目の灯だけ）"
    if any(s.word(i) != 0x2F00 for i in range(1, 256) if i != a): more.append("ほかの番地も変わった")
    if s.word(0) != 0xF800 | a: more.append("00 番地が元の印と違う" + ("（HLT のまま）" if s.word(0) >> 11 == 0x1F else "（HLT でない）"))
    if hasattr(s, "rec") and s.rword(a) != v: more.append("記録の語が違う")
    return "、".join([r, *more])


AFTER = R.L.after

if __name__ == "__main__":
    if "all" in sys.argv:
        L = R.L; name = next(a for a in sys.argv if a in ("71", "79")); new = 2 if "2" in sys.argv else 1; L.after = after; L.set_form = lambda f: init(name, new); L.run(name, None, [(0xF935, 7)]); sys.exit()
    names = [a for a in sys.argv[1:] if a in ("65", "71", "79")]
    if "stuck" in sys.argv:
        for name in names or ["79"]:
            new = 2 if "2" in sys.argv else 1; n = init(name, new); nets = R.I.netlist(); f = Q.stuck if name == "79" else H.stuck
            with Pool(4, init, (name, new)) as pool: got = {(a, x, t is None): k for k, (a, x, t, _) in pool.imap_unordered(f, R.I.table(nets), chunksize=4)}
            bad = {f"{'始' if b else '途'} {a}={'LH'[x]}": k for (a, x, b), k in got.items() if not any(w in k for w in H.MARKED)}
            print(f"IC {n} 個: 線 {len(nets)} 本、固着 {len(got)} 通り、印が出ないまま誤る {len(bad)} 通り"); [print(f"- {k}: {c}") for k, c in Counter(got.values()).most_common()]
            print("印が出ないもの:", "、".join(f"{a}〔{k}〕" for a, k in sorted(bad.items())) or "無い"); q = "SHUT" if name == "65" else "BUSY_n"
            print(f"{q}:", "、".join(f"{'始' if b else '途'} {'LH'[x]}〔{k}〕" for (a, x, b), k in got.items() if a == q), flush=True)
        sys.exit()
    N = 2 if "2" in sys.argv else 1; W = [(0xA55A, 0x2F00), (0xF835, 0x0700), (0xF8FF, 0x0700), (0x0000, 0xFFFF)]
    for name in names or ["65", "71", "79"]:
        print(f"\n## {name} 個の形（つなぎ替えても IC {init(name, N)} 個）", flush=True)
        with Pool(4) as pool:
            g = pool.map(good, [(name, new, seed, *w) for new in (0, N) for seed in (7, 12, 23) for w in W], chunksize=1)
            for new in (0, N): x = [r for r in g if r[1] == new]; print(f"- {'つなぎ替え' if new else '元の配線'}、正常な 2 語: {sum(r[2] for r in x)}/{len(x)} 組が正しい、PD のぶつかりの最長 {max(r[3] for r in x)} ns")
            whens = ("待機中", "押し直し", 30, 60) + ((100,) if name == "79" else ()); g = pool.map(hit, [(name, new, w, *v) for new in (0, N) for w in whens for v in W], chunksize=1)
        print("\n|U25 の全出力 L が重なる時|配線|PD のぶつかりの最長|200 ms 後にローダの IC どうしが向き合う線|異常の印|重なりの後の書込みの合図|\n|---|---|---:|---:|---|---:|")
        for w in whens:
            for new in (0, N):
                x = [r for r in g if r[0][1:] == (new, w)]; print(f"|{f'書込み中（{w} ms）' if isinstance(w, int) else w}|{'つなぎ替え' if new else '元'}|{max(r[1] for r in x):.4g} ms|{max(r[2] for r in x)}|{sum(r[3] for r in x)}/{len(x)}|{max(r[4] for r in x)}|", flush=True)
