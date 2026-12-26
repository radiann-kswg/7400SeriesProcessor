"""SRAM の案の手順で、線でなく「足 1 本」だけが外れる故障を全部の入力の足で試す（机上の模型。審査前、採用していない）。

    python3 -B accept_pin.py          全部の入力の足（4 並列）。後ろに形の名前を書くと、その形だけ
    python3 -B accept_pin.py normal   直した 2 形で、accept.py の正常な操作・押し間違い・時計の停止・線 1 本の固着（約 15 分）

accept.py stuck は線ごとの固着なので、同じ線を受ける足のうち 1 本だけが外れる場合を見ていない。設計側（Codex、設計枝 409db45 の byte_clear.md）が、
T1 の 9 番（消去の足）だけの開放で、Q22_n を見る形でも、書かずに番地が進むことを見つけた。
形 take+rd+qcd は、take+rd+qc の T1 の 1 番を REST_A でなく REST_A AND C2（U14 の空き）にしたもの。IC は増えない。watch+d は、集計に入れている形 watch に同じ直し（REST_A AND CLR_n）だけを入れたもの。
    消去の間は T1 の直列入力も L になるので、9 番が外れても P1 の 8 回（約 1 ms）で 0 が詰まる。T2 は LOG が待機中 L なので前から同じ働きがあり、T3 は T2 の 0 を受ける。
"""
import sys
from collections import Counter
from multiprocessing import Pool
import accept as A

US, MS = A.US, A.MS; seq = A.seq; base = A.parts
OUTS = {"74x164": (3, 4, 5, 6, 10, 11, 12, 13), "74x86": (3, 6, 8, 11), "74x04": (2, 4, 6, 8, 10, 12), "74x32": (3, 6, 8, 11), "74x08": (3, 6, 8, 11), "74x161": (11, 12, 13, 14, 15),
        "74x74": (5, 6, 8, 9), "74x273": (2, 5, 6, 9, 12, 15, 16, 19), "74x10": (6, 8, 12), "74x21": (6, 8)}


def parts(form):
    if form not in ("watch+d", "take+rd+qcd"): return base(form)
    ic = base({"watch+d": "watch"}.get(form, form[:-1])); u = ic["U14"][1]; assert u[9] == u[10] == "GND" and u[8] == "NC" and ic["T1"][1][1] == "REST_A"
    u.update({9: "REST_A", 10: ic["T1"][1][9], 8: "REST_C"}); ic["T1"][1][1] = "REST_C"; return ic


A.parts = parts
FORMS = tuple(a for a in sys.argv[1:] if a.startswith(("take", "watch", "alarm"))) or ("watch", "watch+d", "take+rd+q", "take+rd+qc", "take+rd+qcd")


def pins(form): return [(r, k) for r, (p, pin) in parts(form).items() if p in OUTS for k, n in sorted(pin.items()) if k not in OUTS[p] and n not in ("VCC", "GND", "NC")]


def cut(b, r, k, x):
    """足 k を線から外して x に固定する。時計の足なら、L → H の動きは立上りとして数える。"""
    pin = b.ic[r][1]; was = b.v[pin[k]]; b.fan[pin[k]].remove((r, k)); pin[k] = ("GND", "VCC")[x]
    if was != x: b.eval(r, (k if x else -k,))


def word2(job):
    """1 語めの途中（mid ns 後）か始めから足を外し、gap 後にもう 1 語。返すのは（書いた数、進んだ数、印）。"""
    form, r, k, x, seed, mid = job; b = A.bench(form, seed)
    if mid is None: cut(b, r, k, x); b.go(MS); b.key(); b.go(60 * MS)
    else: b.key(); b.go(mid); cut(b, r, k, x); b.go(60 * MS)
    one = b.writes, b.ups, A.alarm(b); b.key(); b.go(60 * MS); return job, one, (b.writes, b.ups, A.alarm(b))


def kind(one, two):
    w, u, a = two
    if a: return "異常の印（番地が書いた数より進む）" if u > w else "異常の印"
    if u > w: return "**書かずに番地が進む（印なし）**"
    if (w, u) == (2, 2): return "2 語とも正しい"
    return "書いた数より番地が進まない（印なし）" if w > u else "書かない・進まない語がある（印なし）"


def quick(job):
    """T1〜T3 の 9 番を外した後、消去の合図から us 後に次の WI。"""
    form, r, us, seed = job; b = A.bench(form, seed); b.key(); b.go(5 * MS); cut(b, r, 9, 1); A.L.until(b, "LOCK", 1); A.L.until(b, "LOCK", 0); b.go(us * US); b.key(); b.go(60 * MS)
    return job, (b.writes, b.ups, A.alarm(b))


def main(pool):
    for form in FORMS:
        ps = pins(form); print(f"\n## {form}: 入力の足 {len(ps)} 本 × L・H", flush=True)
        for name, mids in (("始めから（種 1〜3）", [(s, None) for s in (1, 2, 3)]), ("途中から（種 1〜4 × 1・5・9・14 ms 後）", [(s, m * MS) for s in (1, 2, 3, 4) for m in (1, 5, 9, 14)])):
            got = {}
            for (_, r, k, x, *_), one, two in pool.map(word2, [(form, r, k, x, s, m) for r, k in ps for x in (0, 1) for s, m in mids], chunksize=8): got.setdefault(kind(one, two), Counter())[f"{r}.{k}={'LH'[x]}"] += 1
            print(f"\n{name}", flush=True)
            for k, c in sorted(got.items(), key=lambda a: -len(a[1])): print(f"- {k}: {len(c)} 通り・{sum(c.values())} 回" + (f"（{'、'.join(f'{n} {m}' for n, m in c.items())}）" if len(c) < 60 else ""), flush=True)
    print("\n## 消去の足だけが外れ、灯が消えてすぐ次の WI（種 1〜8。書いた数・進んだ数・印）", flush=True)
    got = {}
    for (f, r, us, _), z in pool.map(quick, [(f, r, us, s) for f in FORMS if f != "watch" for r in ("T1", "T2", "T3") for us in (0, 300, 600, 1000, 3000, 6836, 8000, 14600) for s in range(1, 9)], chunksize=4): got.setdefault((f, r, us), Counter())[z] += 1
    for k, c in got.items(): print("-", *k, "us", dict(c), flush=True)


if __name__ == "__main__":
    if "normal" in sys.argv: A.FORMS = ("watch+d", "take+rd+qcd")
    with Pool(4) as pool: (lambda p: (A.main(p), A.main_stuck(p)))(pool) if "normal" in sys.argv else main(pool)
