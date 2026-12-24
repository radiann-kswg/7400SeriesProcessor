"""最後の組で片側の EEPROM が書かれず、読み返しの間だけ線が 1 本 L か H になる場合（机上の模型。審査前）。Codex の 2026-12-25 03:50 の反例（PD9）を、全部の線へ広げた。

    python3 -B late_line.py [形 …] [quick]     既定は watchx+mark16+rec+x と、同じ形に b3 を足したもの。4 コアで形 1 つに約 20〜30 分。quick は PD9 だけ

最後の PWE_n の立上りを 0 として、短い故障は 22,970〜23,540 us、長い故障は 21,620〜24,620 us（Codex と同じ区間）。前の中身は書く語と同じ。
数えるのは「次の番地へ進み、異常の印が無いのに、35h の中身が語と違う」。
"""
import sys
from collections import Counter
from multiprocessing import Pool
import mark16 as K
from mark16 import I, WI, Sim

SPAN = {"短い": (22_970_000, 23_540_000), "長い": (21_620_000, 24_620_000)}


def late(job):
    net, x, span, v, chip, seed = job; a = 0x35
    s = Sim(seed, lambda i: v if i == a else I.OLD); s.load(a, v); s.switch(write=True); w0 = s.we_seen
    step = s.mem[chip].step; last = lambda: s.v["LOCK"] and s.v["G0"] and s.v["G1"]
    s.mem[chip].step = lambda t, adr, dq, we, oe, y: step(t, adr, dq, 1 if last() else we, oe, y)
    s.set_keys({WI}); t0 = s.t
    while not (s.we_seen - w0 == 12 and s.v["PWE_n"]) and s.t - t0 < 160_000_000: s.go(10_000)
    assert s.we_seen - w0 == 12, job
    t0 = s.last["PWE_n"]; lo, hi = SPAN[span]; s.go(t0 + lo - s.t)
    if net: s.fault(net, x)
    s.go(t0 + hi - s.t)
    if net: del s.stuck[net]; s.put(net, None, "fault")
    s.go(70_000_000); s.set_keys(set()); s.go(20_000_000)
    ok = s.num("LA", 8) == a + 1 and not s.v["ERR"] and not s.v["LOCK"]
    return job, ok, s.word(a) != v


if __name__ == "__main__":
    quick = "quick" in sys.argv; forms = [x for x in sys.argv[1:] if x != "quick"] or ["watchx+mark16+rec+x", "watchx+mark16+rec+x+b3"]
    for form in forms:
        n = K.set_form(form); nets = ["PD9"] if quick else [x for x in K.I.netlist() if x != "OSC"]
        jobs = [(None, 0, "短い", v, c, d) for v in (0xF935, 0xFB35) for c in (0, 1) for d in (7, 12)] + [(x, y, w, v, c, 7) for x in nets for y in (0, 1) for w in SPAN for v in (0xF935, 0xFB35) for c in (0, 1)]
        bad = Counter()
        with Pool(4, K.set_form, (form,)) as pool:
            for (x, y, w, v, c, d), ok, wrong in pool.imap_unordered(late, jobs, chunksize=4):
                if ok and wrong: bad[w, f"{x}={'LH'[y]}" if x else "故障なし", f"{('U8', 'U9')[c]}"] += 1
        print(f"\n## 形 {form}（IC {n} 個）: 線 {len(nets)} 本、{len(jobs)} 通り\n", flush=True)
        for w in SPAN: print(f"- {w}故障で、完了と誤ったもの: {sum(k for q, k in bad.items() if q[0] == w)}（" + ("、".join(f"{q[1]}・{q[2]} の欠け {k}／2" for q, k in sorted(bad.items()) if q[0] == w) or "無い") + "）", flush=True)
