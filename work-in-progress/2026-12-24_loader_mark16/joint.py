"""62 個の形（rearm.py の r62）に、個別の停止（stop_each.py）と、許可の線の異常か異常の印の間は WI を受けない配線を合わせる（机上の模型。審査前、採用していない）。

    python3 -B joint.py            待機中の異常の後に WI を押す（stop_each.py の 8 章と同じ見方）
    python3 -B joint.py switch     WI を受けている最中（走査の 1 区間）に、異常が起きる・許可の線が短く化ける（4 並列で約 29 分）
    python3 -B joint.py ops [2 | 3]   正常な操作と、片側が書けない 256 通り（2 つの形で約 9 分）

形: n62 = 62 個に個別の停止だけ（74x32 を 2・3 個）。j62 = それに Codex の 2026-12-25 21:51 の配線（設計枝 1280fb8 の joint_key.md。IC は増えない）:
    A4 の空き  ACTIVE = NOR(ALLH, ALLH)、SAFE = NOR(ACTIVE, ERR)。A3 の空き  OKW = READY AND SAFE（READY は、もとの OKW = ARM AND REL_n）
b52 = stop_each.py の block（52 個の形）。同じ見方で比べるため。
"""
import sys
from collections import Counter
from copy import deepcopy
from multiprocessing import Pool
import rearm as R
import stop_each as E
from mark16 import WI
from pd_drivers import Who

MS, OLD, WORD = 1_000_000, 0x2F00, 0xA55A


class Key(Who, R.Sim): pass


def wire(form, way):
    def more(part):
        new = R.wire(part); by = {n[0]: n[3] for n in new}
        if form == "j62":
            assert by["N18"]["p11"] == "OKW" and by["A4"]["p5"] == by["A4"]["p8"] == by["A3"]["p12"] == "GND"
            by["N18"]["p11"] = "READY"; by["A4"].update(p5="ALLH", p6="ALLH", p4="ACTIVE", p8="ACTIVE", p9="ERR", p10="SAFE"); by["A3"].update(p12="READY", p13="SAFE", p11="OKW")
        return new + E.wire(way)(part)
    return more


def set_form(form, way):
    E.BLOCK = form == "b52"
    return E.set_form(way) if E.BLOCK else R.SET(R.L.BASE, wire(form, way))


def base(form, way, seed):
    k = form, way, seed
    if k not in CACHE:
        set_form(form, way); s = (Who if form == "b52" else Key)(seed, lambda a: OLD); s.load(0x35, WORD); s.switch(write=True); s.take(); CACHE[k] = s
        c = deepcopy(s); c.watch, c.log = {"WI_n"}, []; c.set_keys({WI}); c.go(60 * MS); t = [t for t, _, _ in c.log]; assert len(t) == 2, t; EDGE[k] = [x - s.t for x in t]
    return deepcopy(CACHE[k]), EDGE[k]


CACHE, EDGE = {}, {}
GROUPS = {"許可の L だけ": (), "許可の L と U25 の全出力 L": ("PWE_n", "MOE_n", "WOE_n")}


def after(s):
    """離した後の姿: 書込み、印、LOCK、ぶつかっている線の本数、変わった番地。"""
    bad = [a for a in range(256) if s.word(a) != OLD]
    pulse = [t for t, n, x in s.log if n == "PWE_n" and not x]; up = [t for t, n, x in s.log if n == "ERR" and x]; late = sum(t > up[0] for t in pulse) if up else 0
    what = "書かない" if not s.we_seen else "1 語書けた" if bad == [0, 0x35] and s.word(0x35) == WORD and s.we_seen == 12 else "書込みの合図は出たが、全 256 語が元のまま" if not bad else "途中まで書いた" if set(bad) <= {0, 0x35} else "違う番地が変わった"
    return what, ("印あり" if s.v["ERR"] else "印なし") + (f"（出たのは{'書込みの後' if pulse and up[0] > pulse[-1] else '書込みの前か途中'}）" if up and pulse and s.we_seen else ""), f"印の後の書込みの合図 {late} 回" if late else "", "番地 +1" if s.num("LC", 8) == 0x36 else "番地そのまま" if s.num("LC", 8) == 0x35 else "番地がほかへ", f"ぶつかり {'あり' if any(s.now.values()) else 'なし'}", "LOCK のまま" if s.v["LOCK"] else ""


def switch(job):
    """WI_n の下がり・上がりから d ns ずらした時刻に起こす。ms が None なら続く、数なら その ns だけ。"""
    form, way, seed, kind, which, d, ns = job; s, e = base(form, way, seed); s.watch, s.log = {"ERR", "PWE_n"}, []; s.set_keys({WI}); s.go(e[which] + d)
    nets = ("BUF_SAFE_n", *GROUPS[kind]); [s.fault(n, 0) for n in nets]
    if ns: s.go(ns); [(s.stuck.pop(n), s.put(n, None, "fault")) for n in nets]
    s.go(165 * MS); s.set_keys(set()); s.go(35 * MS); return job, after(s)


def idle(job):
    form, way, seed, name, nets = job; s, _ = base(form, way, seed); s.watch, s.log = {"ERR", "PWE_n"}, []; [s.fault(n, 0) for n in nets]; s.go(200 * MS); was = sum(map(bool, s.now.values()))
    s.set_keys({WI}); s.go(165 * MS); s.set_keys(set()); s.go(35 * MS); return job, (was, sum(map(bool, s.now.values())), *after(s))


if __name__ == "__main__":
    if "ops" in sys.argv:
        for way in [a for a in sys.argv[1:] if a in "23"] or "23":
            R.set_form("r62"); print("個別の停止", way, "個の形"); R.K.set_form = lambda f, _w=way: set_form("j62", _w); sys.argv = ["mark16.py", R.L.BASE]; R.K.main()
        sys.exit()
    with Pool(4) as pool:
        if "switch" in sys.argv:
            ds = [*range(-100, 201, 20)]
            for form, way in (("b52", "2"), ("j62", "2"), ("j62", "3")):
                for kind in GROUPS:
                    for ns in (None, 3000):
                        jobs = [(form, way, seed, kind, w, d, ns) for seed in range(1, 7) for w in (0, 1) for d in ds] + [(form, way, seed, kind, 0, d, ns) for seed in range(1, 7) for d in (20_000, 60_000, 100_000)]
                        got = pool.map(switch, jobs, chunksize=20); print(f"\n## {form}＋{way}、{kind}、{'続く' if ns is None else f'{ns} ns'}（{len(jobs)} 通り）", flush=True)
                        for r, n in Counter(r for _, r in got).most_common(): at = [(j[4], j[5]) for j, x in got if x == r]; print(f"- {'・'.join(x for x in r if x)}: {n}（{'、'.join(f'{q} {min(v)}〜{max(v)}' for q, i in (('下がり', 0), ('上がり', 1)) if (v := [d for w, d in at if w == i]))} ns）", flush=True)
            sys.exit()
        for form, way in (("n62", "2"), ("n62", "3"), ("j62", "2"), ("j62", "3")):
            sets = [("正常", ()), ("U25 の全出力", ("BUF_SAFE_n", "PWE_n", "MOE_n", "WOE_n"))] + [(f"S{i + 1} の全出力", ("BUF_SAFE_n", *(f"S_{x}" for x in g))) for i, g in enumerate(E.WAYS[way])]
            print(f"\n## {form}＋{way}（IC {set_form(form, way)} 個）", flush=True)
            for j, r in pool.map(idle, [(form, way, seed, *x) for x in sets for seed in (7, 12)]): print("-", j[3], "種", j[2], r, flush=True)
