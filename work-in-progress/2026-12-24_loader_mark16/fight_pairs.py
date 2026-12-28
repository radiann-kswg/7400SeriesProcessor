"""fight_cut.py の二重故障の一巡を、kernel.py（C。GPU か CPU 4 本）で回す。1 つ目も 2 つ目も絞らない、全部の組まで広げられる。

    python3 -B fight_pairs.py same 形 種 FILE.pkl     fight_cut.py sweep の記録と、1 組ずつ全部の値を比べる
    python3 -B fight_pairs.py sweep 形 種,種…         fight_cut.py と同じ組（1 つ目 = FIRST）を、種を替えて
    python3 -B fight_pairs.py all 形 種,種… [--late]   制御の線の L・H と IC 1 個の全出力の L・H を、2 つずつ全部の組で。--late は、10 ms で止まっている組も時間切れの後（約 246 ms）まで見る
    python3 -B fight_pairs.py times 形 種 始:終:刻み  故障が始まる時刻（押してからの ms）を刻んで、1 か所だけの全部と、sweep の組を時間切れの後まで。時刻ごとの最長を出す
    python3 -B fight_pairs.py one 形 stuck|all|open FILE   fight_cut.py one と同じ故障 1 か所の一巡と、同じ形の記録（2 つの形の差は fight_cut.py diff で出す）

結果の並びは fight_cut.py と同じ（組、ぶつかりの相手、いちばん長い線の合計 ns、異常の印、ERR）。同じ線を 2 通りに固める組は、fight_cut.py と同じく 2 つ目の値にする。
"""
import pickle, sys, time
from collections import Counter
from itertools import combinations
import numpy as np
import kernel as K
import fight_cut as F
from joint import MS, WI
BATCH = 65536


def start(form, seed, run):
    F.init(form); s = F.G.S(seed, lambda a: F.OLD); s.load(F.LA, F.WORD); s.switch(write=not run)
    if run: s.switch(run=1); assert s.v["RUN"] == 1
    return s


def sweep(form, seed, pairs, late=False, note=True):
    """pairs = (時刻, 1 つ目, 2 つ目) の並び。"""
    base = {r: start(form, seed, r) for r in (0, 1)}; whens = list(F.WHEN); s0 = base[0]; no = {n: i for i, n in enumerate(sorted(s0.v))}
    bases = [base[int(w == "実行中")] for w in whens]; warm = [[K.KEY(1), K.GO(w)] if isinstance(w, int) else [] for w in whens]; made = {}
    def nets(a):
        if a not in made: made[a] = dict(F.expand(s0, a) if a else [])
        return made[a]
    tail = [(8,), K.GO(10), (9, 2000), K.GO(6), (9, 2000)] + ([] if late else [(10,)]) + [K.GO(F.LATE), (9, 2000), K.GO(6), (9, 2000)]; out, lost, ev, t = [], 0, 0, time.time()
    for i in range(0, len(pairs), BATCH):
        part = pairs[i:i + BATCH]; v, n = K.simulate(bases, [(whens.index(w), [(5, no[k], 0, x) for k, x in {**nets(a), **nets(b)}.items()] + tail) for w, a, b in part], warm=warm); ev += n
        for (w, a, b), x in zip(part, v):
            job = (form, seed, w, a, b)
            if x is None: lost += 1; out.append(F.sweep_one(job, late)); continue
            y = x.x; c = Counter()
            for j in range(32):
                if y["on"] >> j & 1: c["RQ: 記録と写し" if j > 15 else "PD: 記憶とローダ" if y["ext"][no[f"PD{j}"]] != 2 else "PD: ローダどうし"] += 1
            out.append((job, tuple(sorted(c.items())), int(y["acc"].max()), int(F.H.lamp(x)), x.v["ERR"]))
        if note: print(f"  {i + len(part):,}/{len(pairs):,}、{time.time() - t:.0f} 秒", file=sys.stderr, flush=True)
    print(f"## {form}、種 {seed}{'、時間切れの後まで' if late else ''}: {len(pairs):,} 組（事象 {ev:,}、Python へ回した組 {lost}、{time.time() - t:.0f} 秒、{'GPU' if K.GPU else 'CPU 4 本'}）", flush=True); return out


class Still:
    """終わった 1 組を、check_loader の stuck の手順どおりに読み直させる。始めの番地と入力語だけは控えから、ほかは終わりの状態から返す。"""
    def __init__(s, x): s.x, s.v, s.first = x, x.v, {"LA": x.snap[0][0], "LD": x.snap[0][1]}
    def __getattr__(s, k): return getattr(s.x, k)
    def load(s, *a, **k): pass
    switch = set_keys = go = fault = load
    def num(s, name, w): return s.first.pop(name) if name in s.first else s.x.num(name, w)


def stuck(jobs):
    """record.py の stuck（線 1 本の固着）を、全部の組でまとめて。書込み中のままなら 200 ms 足して見直すのも同じ。"""
    H, CL = F.H, F.R.I.CL; Real = CL.Sim; base = {}; out = {}
    for j in jobs:
        if j[3] not in base: s = Real(j[3], lambda a: F.OLD); s.load(0x35, 0xA55A); s.switch(write=True); base[j[3]] = s
    sims = list(base.values()); at = list(base); no = {n: i for i, n in enumerate(sorted(sims[0].v))}
    def run(jobs, ms):
        plan = lambda n, x, t: ([(5, no[n], 0, x), K.GO(20)] if t is None else []) + [(6,), K.KEY(1), (1, 25 * MS if t is None else t)] + ([] if t is None else [(5, no[n], 0, x)]) + [K.GO(ms), K.KEY(0), K.GO(20)]
        for j, x in zip(jobs, K.simulate(sims, [(at.index(j[3]), plan(*j[:3])) for j in jobs])[0]):
            assert x, j; y = Still(x); CL.Sim = lambda *a: y; H.Sim.last = y
            try: out[tuple(j)] = H.stuck(tuple(j))[0]
            finally: CL.Sim = Real
    run(jobs, 140); again = [j for j in jobs if "書込み中のまま" in out[tuple(j)]]
    if again: run(again, 340)
    return [(j, out[tuple(j)]) for j in jobs]


def one(form, what, f):
    """fight_cut.py one と同じ試験と、同じ形の記録。"""
    import json
    F.init(form); jobs = F.one_jobs(what); t = time.time(); js = [tuple(j) for j in jobs]
    if what == "stuck": got = stuck(js)
    if what == "all": got = [(j, k[0]) for j, k in zip(js, (x[1] for x in K.back(js)[0]))]
    if what == "open": got = [(j, k[0]) for j, k in zip(js, K.one(js)[0])]
    with open(f, "w", encoding="utf-8") as g: [g.write(json.dumps([list(j), k], ensure_ascii=False) + "\n") for j, k in got]
    print(f"## {form}、{what}: {len(jobs)} 通り（{time.time() - t:.0f} 秒、{'GPU' if K.GPU else 'CPU 4 本'}）"); [print(f"- {k}: {n}") for k, n in Counter(k for _, k in got).most_common()]


def table(got, form):
    on = [r for r in got if r[1]]; quiet = [r for r in on if not r[3]]; T = [r[2] for r in got if not r[1]]
    print(f"続く組 {len(on):,}（異常の印なし {len(quiet)}）。止まった組 {len(T):,}: 合計 16 ms 以内 {sum(x <= 16e6 for x in T):,}、16 ms を超える {sum(x > 16e6 for x in T):,}、最長 {max(T) / 1e6:.1f} ms")
    c = Counter((r[0][3], r[0][4]) for r in on); print(f"続く組の中身（時刻を分けずに {len(c)} 組）: " + "、".join(f"{a} × {b}（{n}）" for (a, b), n in c.most_common(40)))
    if quiet: print("異常の印なしで続く: " + "、".join(f"{r[0][3]} × {r[0][4]}（{r[0][2]}）" for r in quiet[:40]))
    print("長いもの: " + "、".join(f"{r[2] / 1e6:.1f} ms（{r[0][2]}、{r[0][3]} × {r[0][4]}）" for r in sorted((r for r in got if not r[1]), key=lambda r: -r[2])[:5]), flush=True)


if __name__ == "__main__":
    if sys.argv[1] == "one": one(*sys.argv[2:]); sys.exit()
    if sys.argv[1] == "times":
        form, seed, at = sys.argv[2], int(sys.argv[3]), sys.argv[4]; F.WHEN = tuple(range(*map(int, at.split(":")))); two = F.second(start(form, seed, 0)); BATCH = 65536 // len(F.WHEN) * len(F.WHEN)
        got = sweep(form, seed, [(w, a, b) for a, b in [(a, None) for a in two] + [(a, b) for a in F.FIRST for b in two] for w in F.WHEN], True); table(got, form); print("\n|始まる時刻|1 か所だけの最長|2 か所の最長|続く組|\n|---:|---|---|---:|")
        for w in F.WHEN:
            x = [[r for r in got if r[0][2] == w and (r[0][4] is None) == k] for k in (True, False)]; top = [max(y, key=lambda r: r[2]) for y in x]
            print(f"|{w} ms|{top[0][2] / 1e6:.1f} ms（{top[0][0][3]}）|{top[1][2] / 1e6:.1f} ms（{top[1][0][3]} × {top[1][0][4]}）|{sum(bool(r[1]) for y in x for r in y)}|")
        pickle.dump([r for r in got if r[1] or r[2] > 1e6], open(f"fight_times_{form}_{seed}.pkl", "wb")); sys.exit()
    late = "--late" in sys.argv; mode, form, seeds, *rest = [a for a in sys.argv[1:] if a != "--late"]
    for seed in map(int, seeds.split(",")):
        if mode == "same":
            old = pickle.load(open(rest[0], "rb")); new = sweep(form, seed, [r[0][2:] for r in old], late); bad = [(a, b) for a, b in zip(old, new) if (a[0], a[1], a[2], bool(a[3]), a[4]) != (b[0], b[1], b[2], bool(b[3]), b[4])]
            print(f"違い {len(bad)}/{len(old)}"); [print("  ", *x) for x in bad[:10]]; continue
        two = F.second(start(form, seed, 0)); pairs = [(w, a, b) for w in F.WHEN for a, b in (combinations(two, 2) if mode == "all" else ((a, b) for a in F.FIRST for b in two))]
        got = sweep(form, seed, pairs, late); table(got, form); pickle.dump([r for r in got if r[1] or r[2] > 16e6], open(f"fight_{mode}_{form}_{seed}{'_late' if late else ''}.pkl", "wb"))
