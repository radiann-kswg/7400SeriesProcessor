"""SRAM の案の手順に、個別の停止と待機中の見張りを足す（机上の模型。審査前、採用していない）。

    python3 -B watch.py           正常な語、待機中の線の故障、二重故障（LBUF_n の L と IC 1 個の全出力 L）。4 並列で約 13 分
    python3 -B watch.py stuck     seq.py の試験（正常な 1 語 400 回、手順の線 1 本の固着）に通す。約 12 分

所有者 2026-12-25 17:31（個別の停止を 2 案とも集計に入れる）と 18:07（二重故障では、書込みが止まって異常の印が出ること）に、SRAM の案で答えるためのもの。
足す IC は 2 個。足の番号は模型の中の割り当て。
    S1 74x32  S_WOE_n = LOE_n OR LOCK_n（U19・U20 の 1 番へ。LOE_n は J12 へもそのまま出す）、BUSY = LOCK OR LOCKQ、ALM_n = BUSY OR ALLH
    S2 74x21  ALLH = LOE_n・LBUF_n・S_WOE_n・PWE_n が全部 H、PRE2_n = PRE_n AND ALM_n（U22.10 へ）
LOCKQ は U8 の空き（18 → 19 番。UPD で取り込む）。1 語が終わった後の 1 周以内（7.8 ms まで）は見張らない。形 plain は LOCKQ を使わず、LOCK だけで見張りを止める（比べるため）。
PD の受け渡しは、pmem が LOE_n の L から 0.8〜4.3 us 後に LBUF_n を L にし、その前に記憶の出力を止める、とふるまいだけで置く（sim_loader.py と同じ数）。
"""
import sys
from collections import Counter
from multiprocessing import Pool
import return_fault as F
import seq

FORMS = ("seq", "plain", "watch", "watch3")                                # watch3 は return_fault.py の形 3（12 個）に足したもの
MS = 1_000_000
NAME = {"74x21": lambda g: {6: g(1) & g(2) & g(4) & g(5), 8: g(9) & g(10) & g(12) & g(13)}}


def logic(part, g, q, up): return NAME[part](g) if part in NAME else F.logic(part, g, q, up)


def parts(form):
    ic = F.parts(3 if form == "watch3" else 0)
    ic["U19"] = ("PD の出口", {1: "LOE_n" if form == "seq" else "S_WOE_n", 19: "LBUF_n"})            # U20 も同じ線。出力は数えるだけ
    if form == "seq": return ic
    if form != "plain": assert ic["U8"][1][18] == "GND"; ic["U8"][1].update({18: "LOCK", 19: "LOCKQ"})
    ic["S1"] = ("74x32", {1: "LOE_n", 2: "LOCK_n", 3: "S_WOE_n", 4: "LOCK", 5: "GND" if form == "plain" else "LOCKQ", 6: "BUSY", 9: "BUSY", 10: "ALLH", 8: "ALM_n", 12: "GND", 13: "GND"})
    ic["S2"] = ("74x21", {1: "LOE_n", 2: "LBUF_n", 4: "S_WOE_n", 5: "PWE_n", 6: "ALLH", 9: "PRE_n", 10: "ALM_n", 12: "VCC", 13: "VCC", 8: "PRE2_n"})
    assert ic["U22"][1][10] == "PRE_n"; ic["U22"][1][10] = "PRE2_n"
    return ic


class Bench(seq.Bench):
    def __init__(s, *a, **k):
        s.mem, s.hit, s.t0, s.when, s.bus = 1, 0, None, [], None; super().__init__(*a, **k); s.hit, s.t0 = 0, None

    def eval(s, r, up):
        if r != "U19": super().eval(r, up)

    def put(s, net, x):
        was = s.v.get(net); super().put(net, x)
        if net == "ERR" and s.v[net] and not was: s.when.append((s.t, s.writes))
        if s.v[net] != was and net in ("LOE_n", "RUN") and "RUN" in s.v:
            own = not s.v["LOE_n"] and not s.v["RUN"]                                  # ローダへ渡すか
            if own: s.mem = 0
            else: super().put("LBUF_n", 1)
            s.bus = (s.t + s.r.randint(800, 4300), own)
        s.meet()

    def meet(s):
        """ローダと記憶が同時に PD へ出している時間（ns）。"""
        on = s.mem and not s.v.get(s.ic["U19"][1][1], 1) and not s.v.get("LBUF_n", 1)
        if on and s.t0 is None: s.t0 = s.t
        if not on and s.t0 is not None: s.hit, s.t0 = s.hit + s.t - s.t0, None

    def go(s, d):
        """受け渡しの時刻（s.bus）を、seq.Bench の出来事の間にはさむ。"""
        end = s.t + d
        while True:
            nxt = min(s.h[0][0] if s.h else end + 1, s.bus[0] if s.bus else end + 1)
            if nxt > end: break
            if s.bus and s.bus[0] == nxt:
                own, s.bus, s.t = s.bus[1], None, nxt
                if own: s.put("LBUF_n", 0)
                else: s.mem = 1; s.meet()
            else: super().go(nxt - s.t)
        super().go(end - s.t)


def set_form(form): seq.parts = lambda: parts(form); seq.logic = logic; seq.Bench = Bench


def normal(job):
    form, seed = job; set_form(form); b = Bench(seed); out = Counter()
    for _ in range(3): out[seq.name(b.word())] += 1
    b.put("RUN", 1); b.put("RUNQ", 1); b.go(30 * MS); b.put("RUN", 0); b.put("RUNQ", 0); b.go(30 * MS); out[seq.name(b.word())] += 1
    b.meet(); return out, b.hit


def fault(job):
    """state の時に nets を L に（ms = 0 なら最後まで）。400 ms 後と、もう一度 WI を押した後を見る。"""
    form, state, nets, us, seed = job; set_form(form); b = Bench(seed); b.word()
    if state == "実行中": b.put("RUN", 1); b.put("RUNQ", 1); b.go(30 * MS)
    if isinstance(state, int): b.key(); b.go(state * 1000)
    b.when, b.hit, t, w = [], 0, b.t, b.writes; b.put("OK_n", b.v["OK_n"])
    for n in nets: b.fault(n, 0)
    if us:
        b.go(us * 1000)
        for n in nets: del b.stuck[n]; b.put(n, 1)
    b.go(400 * MS); mark = b.when[0] if b.when else None; held = b.v["ERR"]; b.put("OK_n", b.v["OK_n"])
    hit = b.hit + (b.t - b.t0 if b.t0 is not None else 0); w1 = b.writes; b.key(); b.go(300 * MS)
    return job, (mark[0] - t) / MS if mark else None, held, w1 - (mark[1] if mark else w), b.writes - w1, hit / MS


def main():
    with Pool(4) as pool:
        for form in FORMS:
            n = sum(r not in (*seq.SHARED, "U19") for r in parts(form)); got = pool.map(normal, [(form, s) for s in range(100)]); c = sum((g[0] for g in got), Counter())
            print(f"形 {form}（手順の IC {n} 個）: 3 語、実行、1 語 × 100 = {dict(c)}。PD のぶつかり {max(g[1] for g in got)} ns", flush=True)
        ic = parts("watch")
        singles = [("LOE_n",), ("LBUF_n",), ("S_WOE_n",), ("PWE_n",), ("LOE_n", "PWE_n")]
        for title, forms, sets, states, times in (
                ("待機中・実行中に、線が L", ("seq", "watch"), [("・".join(x), x) for x in singles], ("待機", "実行中"), (3, 500, 0)),
                ("二重故障: LBUF_n の L と、IC 1 個の全出力 L", ("seq", "watch", "watch3"), [(r, None) for r in ic if r != "U19"], ("待機", "実行中", *range(200, 6200, 1000)), (0,))):
            print(f"\n## {title}（種 7〜10）\n\n|形|L|時|回数|印が出て残る|印まで（最長 ms）|印のあとの書込み|もう一度 WI を押して書いた|PD のぶつかり（最長 ms、400 ms 中）|\n|---|---|---|---:|---:|---:|---:|---:|---:|", flush=True)
            jobs, key = [], []
            for form in forms:
                have = parts(form); known = {n for _, p in have.values() for n in p.values()}
                for name, nets in sets:
                    if name not in have and nets is None: continue
                    if nets is None: pins = have[name][1]; nets = ("LBUF_n", *(pins[k] for k in logic(have[name][0], lambda _: 1, [0] * 8, ()) if pins.get(k, "NC") not in ("NC", "GND", "VCC")))
                    if not set(nets) <= known: continue
                    for st in states:
                        for us in times:
                            for seed in range(7, 11): jobs.append((form, st, nets, us, seed)); key.append((form, name, ("書込み中" if isinstance(st, int) else st) + (f"、{us} us" if us else "、続く")))
            got = pool.map(fault, jobs, chunksize=4)
            for k in dict.fromkeys(key):
                g = [r for q, r in zip(key, got) if q == k]; ms = [r[1] for r in g if r[1] is not None]
                print(f"|{'|'.join(k)}|{len(g)}|{sum(bool(r[2]) for r in g)}|{f'{max(ms):.3f}' if ms else '—'}|{sum(r[3] for r in g)}|{sum(r[4] for r in g)}|{max(r[5] for r in g):.3f}|", flush=True)


if __name__ == "__main__":
    if "stuck" in sys.argv: set_form("watch"); seq.main()
    else: main()
