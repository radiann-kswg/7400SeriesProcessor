"""書く瞬間にも番地を比べ、合わなければ書込みの合図を止めて異常の印を出す（机上の模型。審査前、採用していない）。

    python3 -B guard.py [71|72|79|81 ...]       設計側（Codex）の 2026-12-27 の反例: 番地の切替の足 1 本が、書く間だけ切れて戻る（4 並列）
    python3 -B guard.py ops 72|81               正常な操作、片側が書けない 256 通り、電源投入 200 通り
    python3 -B guard.py all 71|72|79|81 FILE    全部の入力の足を、2 つの区間で L・H に切って戻す（前の中身は書く語と同じ。結果は FILE〔jsonl〕へ足し、続きから走れる）
    python3 -B guard.py seeds 73 FILE 1,3,16 [U25.2]   同じ試験を、遅れの種を替えて流す（all は種 7 だけ、1 区間）。足を書けば、その足だけ
    python3 -B guard.py edge 71|72|79|81        書込みの合図が下がる前後の数十 ns に番地が変わる場合
    python3 -B guard.py open 72|81 FILE         全部の入力の足を外したままにする（pin_open.py と同じ時刻と見方。2 語続けて試す）
    python3 -B guard.py stuck 72|81             線 1 本の固着（shut.py stuck と同じ時刻と見方）
    python3 -B guard.py power 79|82             書込みの途中の停電（record.py と同じ時刻と見方。書いている番地と 00 番地のほかが変わっていないかも見る）

知らない形の番号は断る。FILE（jsonl）は UTF-8 で書く。
見ていない（設計側〈Codex〉の 2026-12-27 09:40 の指摘）: look は中身と番地だけを見る。前の中身が書く語と同じときに、書込みのパルスそのものが欠けても、短くても、正しく書けたと数える。

形の番号: 72 = 71 ＋ 番 1 個、81 = 79 ＋ 番 2 個。73・82 は、それぞれに灯の 74HC14 を足し、その空きで「P0 が L の間は合図を出さない」を加えた形（どの命令でも使える）。
"""
import json, sys
from collections import Counter
from multiprocessing import Pool
from pathlib import Path
FORMS = ("71", "72", "73", "79", "81", "82")
import pin_open as P
import shut as V
from joint import MS, WI

H, R = V.H, V.R; OLD, LA, WORD = V.OLD, 0x35, 0xA55A
_logic = R.K.logic


def logic(part, g, q, up):
    if part == "74x10": return {y: 1 - (g(a) & g(b) & g(c)) for a, b, c, y in ((1, 2, 13, 12), (3, 4, 5, 6), (9, 10, 11, 8))}
    return _logic(part, g, q, up)


R.K.logic = logic


def wire(name, was):
    lamp, name = name in ("73", "82"), {"73": "72", "82": "81"}.get(name, name); raw = "PWR_n" if name == "72" else "PWE0_n"
    def more(part):
        new = was(part); by = {n[0]: n[3] for n in new}
        def put(ref, k, a, b): d, p = (by[ref], "p") if ref in by else (part[ref]["pins"], ""); assert d.get(f"{p}{k}", "NC") == a, (ref, k, d.get(f"{p}{k}")); d[f"{p}{k}"] = b
        put("N11", 1, "EN1_n", "GY1_n"); put("N5", 10, "GY1_n", "LA00_n"); put("N5", 8, "EN1_n", "EN3_n"); put("N3", 1, "LA00_n", "EN3_n"); put("M4", 1, "GND", "G1_n"); put("N5", 13, "OKZ", "OKZ2")
        if name == "72": put("U25", 5, "PWE_n", raw); put("N5", 12, "PWE_n", raw); by["S3"] |= dict(p9=raw, p10="NOKZ", p8="PWE_n")
        else:
            put("U25", 5, raw, "PWR_n"); put("N5", 12, raw, "PWR_n")
            new.append(("X2", "74x32", 14, dict(p1="PWR_n", p2="NOKZ", p3=raw, p4="GND", p5="GND", p9="GND", p10="GND", p12="GND", p13="GND")))
        new.append(("X1", "74x10", 14, dict(p1="LA00_n", p2="EQA_n", p13="IDX3", p12="BADA_n", p3="BADA_n", p4="OKZ", p5="OKZ", p6="NOKZ", p9="NOKZ", p10="NOKZ", p11="NOKZ", p8="OKZ2")))
        if lamp:                                        # 灯を延ばす 74HC14（RC は無いものとして置く）と、その空きの反転で作る「P0 が L の間は合図を出さない」
            new.append(("X3", "74x14", 14, dict(p1="LOCK", p2="LX", p3="LX", p4="LAMP", p5="P0", p6="P0_n", p9="GND", p11="GND", p13="GND")))
            if name == "72": by["S3"] |= dict(p12=raw, p13="P0_n", p11="PWP_n", p9="PWP_n")
            else: next(n[3] for n in new if n[0] == "X2").update(p4="PWR_n", p5="P0_n", p6="PWP_n", p1="PWP_n")
        return new
    return more


def init(name):
    """71・79 は shut.py の直した配線（new = 2）のまま。72・81 はそれに番地の番を足した形。73・82 はさらに灯の 74HC14 と、P0 の門を足した形。"""
    global S, WAIT, REC
    if name not in FORMS: raise SystemExit(f"知らない形: {name}（{' '.join(FORMS)}）")
    REC = name in ("79", "81", "82")
    base = {"72": "71", "81": "79", "73": "71", "82": "79"}.get(name, name); V.init(base, 2); S, WAIT = V.S, V.WAIT
    if name != base:
        w, extra = (V.K.wire(), 2) if base == "79" else (H.wire(*H.FORMS["71 写し＋初期化"]), 0)
        n = R.SET(R.L.BASE, wire(name, V.swap(base, w, 1))) + extra; assert n == int(name), n
    P.S, P.WAIT = S, WAIT


def heal(s, r, k, net): s.ics[r][1][k] = net; s.fan.setdefault(net, []).append((r, k)); s.eval(r, (k if s.v[net] else -k,))


def back(job):
    """押して a ms 後に足 k だけを x にし、b ms 後に元へ戻す。前の中身は書く語と同じ（same）か 2F00h。遅れの種は、書かなければ 7。"""
    r, k, x, a, b, same, *seed = job; s = S(*(seed or [7]), lambda i: WORD if same and i == LA else OLD); s.load(LA, WORD); s.switch(write=True); net = s.ics[r][1][k]; s.set_keys({WI}); s.go(a * MS); P.cut(s, r, k, x)
    s.go((b - a) * MS); heal(s, r, k, net); s.go((WAIT + 25 - b) * MS); s.set_keys(set()); s.go(35 * MS); return job, look(s)


def look(s):
    adv = s.num("LC", 8) - LA; bad = [f"{i:02X}h" for i in range(1, 256) if s.word(i) != OLD and i != LA]
    if s.word(0) != 0xF800 | LA and s.word(0) != OLD: bad.append("00h")
    done = s.word(LA) == WORD and s.word(0) == 0xF800 | LA
    kind = ("ほかの番地が変わった" if bad else "正しく書けた" if done and adv == 1 else "進まない" if not adv else "**書けていないのに進む**")
    return kind + ("・異常の印" if H.lamp(s) else "・書込み中のまま" if s.v["LOCK"] else "・印なし"), bad


def pins():
    s = S(1, lambda a: OLD); out = []
    for r, (p, pin) in s.ics.items():
        ys = P.LOGIC(p, lambda n: 1, list(s.q[r]), ())
        out += [(r, k) for k, n in sorted(pin.items()) if k not in ys and n not in ("VCC", "GND", "NC", "XI", "XO", "OSC")]
    return out


def edge(job):
    """最後の組の語を送る PWE_n の立下りから d ns 後に番地の足を切り、組の終わりで戻す。前の中身は書く語と同じ。"""
    r, k, d, seed = job; s = S(seed, lambda i: WORD if i == LA else OLD); s.load(LA, WORD); s.switch(write=True); t = s.t; n = 16 if REC else 12; w = lambda s: s.we_seen + (s.seen_r if REC else 0); w0 = w(s)
    from copy import deepcopy
    s.set_keys({WI})
    while w(s) - w0 < n - 1: s.go(20_000)
    c = deepcopy(s); c.watch, c.log = {"PWE_n"}, []; c.go(300_000); f = next(t for t, net, x in c.log if not x and t > s.t)
    s.go(f + d - s.t); net = s.ics[r][1][k]; P.cut(s, r, k, 0); s.go(5 * MS); heal(s, r, k, net); s.go(t + (WAIT + 25) * MS - s.t); s.set_keys(set()); s.go(35 * MS); return job, look(s)


def power(seed):
    """1 回の書込みを 1 ms ずつ進め、その時刻で電源が落ちたときに残るものを record.py の left で見る。書いている番地（35h）と 00 番地のほかも見る。"""
    Q = V.K.Q; assert S is Q.Sim; s = Q.start(seed); s.set_keys({WI}); s.go(12 * MS); out = []
    for ms in range(12, 160):
        other = [i for i in range(256) if i not in (0, LA) and s.word(i) != Q.OLD ^ i] + [i for i in range(256) if i != LA and s.rword(i) != 0xFFFF]
        out.append((ms, Q.left(s) + (f"、ほかの番地も変わった {other[:4]}" if other else ""))); s.go(MS)
    return out


if __name__ == "__main__":
    names = [a for a in sys.argv[1:] if a.isdigit()] if "seeds" not in sys.argv else sys.argv[2:3]; name = names[0] if names else "72"; [init(n) for n in names[1:]]; init(name)
    if "ops" in sys.argv:
        with Pool(4, init, (name,)) as pool: print(f"形 {name}: 電源投入の直後に異常の印 {sum(pool.map(H.boot, range(1, 201), chunksize=5))}/200", flush=True)
        if REC: R.I.CL.done = V.Q.settled
        R.K.set_form = lambda f: init(name); sys.argv = ["mark16.py", R.L.BASE]; R.K.main(); sys.exit()
    if "power" in sys.argv:
        with Pool(4, init, (name,)) as pool: g = sum(pool.map(power, (7, 12, 3, 16), chunksize=1), [])
        t = {}; [t.setdefault(r, []).append(ms) for ms, r in g]; print(f"## {name} 個の形、書込みの途中の停電（種 7・12・3・16 × 12〜159 ms、1 ms おき、{len(g)} 通り）"); [print(f"- {k}: {len(x)} 回（{min(x)}〜{max(x)} ms）") for k, x in sorted(t.items(), key=lambda a: min(a[1]))]; sys.exit()
    if "seeds" in sys.argv:
        f, ss, only = Path(sys.argv[3]), [int(s) for s in sys.argv[4].split(",")], sys.argv[5:]; P.same(f, f"guard seeds {name}"); a, b = (71, 111) if REC else (40, 80)
        jobs = [(r, k, x, a, b, 1, s) for s in ss for r, k in pins() if not only or f"{r}.{k}" in only for x in (0, 1)]; got = {tuple(j): o for j, o in map(json.loads, f.read_text(encoding="utf-8").splitlines())} if f.exists() else {}
        with Pool(4, init, (name,)) as pool, f.open("a", encoding="utf-8") as g:
            for j, o in pool.imap_unordered(back, [j for j in jobs if j not in got], chunksize=4): got[j] = o; g.write(json.dumps([j, o], ensure_ascii=False) + "\n"); g.flush()
        c = Counter((j[6], got[j][0]) for j in jobs); print(f"\n## 形 {name}: 種 {ss}、{len(jobs)} 通り\n\n|結果|" + "|".join(f"種 {s}" for s in ss) + "|\n|---|" + "---:|" * len(ss))
        for k in sorted({k for _, k in c}): print(f"|{k}|" + "|".join(str(c[s, k]) for s in ss) + "|")
        for j in jobs:
            if "ほかの番地" in got[j][0] or "進む" in got[j][0]: print(f"- {j[0]}.{j[1]}={'LH'[j[2]]}、種 {j[6]}: {got[j][0]} {'・'.join(got[j][1])}")
        sys.exit()
    if "all" in sys.argv:
        f = Path(sys.argv[-1]); P.same(f, f"guard all {name} 模型の種 7"); got = {tuple(j): o for j, o in map(json.loads, f.read_text(encoding="utf-8").splitlines())} if f.exists() else {}; span = ((12, 38), (71, 111)) if REC else ((12, 30), (40, 80))
        jobs = [(r, k, x, a, b, 1) for r, k in pins() for x in (0, 1) for a, b in span]
        with Pool(4, init, (name,)) as pool, f.open("a", encoding="utf-8") as g:
            for j, o in pool.imap_unordered(back, [j for j in jobs if j not in got], chunksize=4): got[j] = o; g.write(json.dumps([j, o], ensure_ascii=False) + "\n"); g.flush()
        print(f"\n## 形 {name}: 足 {len(jobs) // 4} 本、{len(jobs)} 通り\n"); c = Counter(got[j][0] for j in jobs); [print(f"- {k}: {n}", "" if n > 40 else "、".join(f"{j[0]}.{j[1]}={'LH'[j[2]]}〈{j[3]}〜{j[4]}〉{'・'.join(got[j][1])}" for j in jobs if got[j][0] == k)) for k, n in c.most_common()]; sys.exit()
    if "open" in sys.argv:
        f = Path(sys.argv[-1]); P.same(f, f"guard open {name} 時刻の種 1 模型の種 7"); rnd = P.random.Random(1); jobs = [(r, k, x, at, 7) for r, k in pins() for x in (1, 0) for at in (None, rnd.randint(14, 120) * MS)]
        got = {tuple(j): c for c, j in map(json.loads, f.read_text(encoding="utf-8").splitlines())} if f.exists() else {}
        with Pool(4, init, (name,)) as pool, f.open("a", encoding="utf-8") as g:
            for c, j in pool.imap_unordered(P.one, [j for j in jobs if j not in got], chunksize=2): got[j] = c; g.write(json.dumps([c, j], ensure_ascii=False) + "\n"); g.flush()
        print(f"\n## 形 {name}: 足 {len(jobs) // 4} 本、外したまま {len(jobs)} 通り\n"); c = Counter(got[j] for j in jobs)
        [print(f"- {k}: {n}", "" if n > 60 else "、".join(f"{'始' if j[3] is None else '途'} {j[0]}.{j[1]}={'LH'[j[2]]}" for j in jobs if got[j] == k)) for k, n in c.most_common()]; sys.exit()
    if "stuck" in sys.argv:
        nets = R.I.netlist(); f = V.Q.stuck if REC else H.stuck
        with Pool(4, init, (name,)) as pool: got = {(a, x, t is None): k for k, (a, x, t, _) in pool.imap_unordered(f, R.I.table(nets), chunksize=4)}
        print(f"\n## 形 {name}: 線 {len(nets)} 本、固着 {len(got)} 通り\n"); [print(f"- {k}: {c}") for k, c in Counter(got.values()).most_common()]
        for q, w in (("印が出ないもの", lambda a, k: not any(m in k for m in H.MARKED)), ("足した線", lambda a, k: a in ("BADA_n", "NOKZ", "OKZ2", "PWR_n", "PWE0_n", "PWE_n"))):
            print(f"{q}:", "、".join(f"{'始' if b else '途'} {a}={'LH'[x]}〔{k}〕" for (a, x, b), k in sorted(got.items(), key=str) if w(a, k)) or "無い", flush=True)
        sys.exit()
    if "edge" in sys.argv:
        jobs = [(r, k, d, seed) for seed in range(1, 9) for r, k in (("U27", 8), ("U28", 2)) for d in range(-300, 301, 20)]; print(f"\n## 形 {name}: {len(jobs)} 通り\n")
        with Pool(4, init, (name,)) as pool: res = pool.map(edge, jobs, chunksize=8)
        for k, n in Counter(o[0] for _, o in res).most_common(): d = [j[2] for j, o in res if o[0] == k]; print(f"- {k}: {n}（立下りから {min(d)}〜{max(d)} ns）", flush=True)
        sys.exit()
    for name in names or ["71", "72", "79", "81"]:
        init(name); rec = name in ("79", "81", "82"); jobs = [(r, k, 0, a, b, same) for r, k in (("U27", 8), ("U28", 2)) for same in (0, 1) for a, b in (((71, 111),) if rec else ((40, 80), (72, 80), (72, 102)))]
        with Pool(4, init, (name,)) as pool:
            print(f"\n## 形 {name}\n"); [print("-", *j[:2], f"{j[3]}〜{j[4]} ms", "同じ値" if j[5] else "違う値", "→", *o, flush=True) for j, o in pool.imap(back, jobs)]
