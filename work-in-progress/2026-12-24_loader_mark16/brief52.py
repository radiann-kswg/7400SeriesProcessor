"""条件の IC を足した形で、線を一時的に L か H にして戻す（机上の模型。審査前）。試験は ../2026-12-24_loader_idle/brief_fault.py の brief のまま、配線だけ mark16.py の形に替える。

    python3 -B brief52.py [形 [記録]]     既定は watchx+mark16+rec+x（52 個）。4 コアで約 2 時間。記録（1 行に 1 通りの結果）を書くと、止まっても続きから走る
足した IC につながる線は 長さ 3 通り × 始める時刻 16 通り、前からある線は 500 us × 16 通り。場面は 3 つとも。
"""
import json, os, sys
from collections import Counter
from multiprocessing import Pool
import mark16 as K
import brief_fault as B

if __name__ == "__main__":
    form = sys.argv[1] if len(sys.argv) > 1 else "watchx+mark16+rec+x"
    K.set_form(form.split("+mark16")[0] if "+mark16" in form else "元"); old = set(K.I.netlist())
    n = K.set_form(form); nets = [x for x in K.I.netlist() if x != "OSC"]; new = [x for x in nets if x not in old]
    jobs = [(x, v, sc, k, d, 7) for x in nets for v in (0, 1) for sc in B.SCENES for d in ((2_000, 500_000, 8_000_000) if x in new else (500_000,)) for k in range(7, 256, 16)]
    print(f"## 形 {form}（IC {n} 個）\n\n線 {len(nets)} 本（うち足した IC の線 {len(new)} 本）、{len(jobs)} 通り\n", flush=True)
    we, quiet, loud = Counter(), Counter(), Counter()
    log = sys.argv[2] if len(sys.argv) > 2 else os.devnull
    done = {}
    if os.path.isfile(log):
        for line in open(log, encoding="utf-8"):
            if line.endswith("\n"): job, *res = json.loads(line); done[tuple(job)] = res
    with Pool(4) as pool, open(log, "a", encoding="utf-8") as f:
        for job, *res in pool.imap_unordered(B.brief, [j for j in jobs if j not in done], chunksize=16):
            done[tuple(job)] = res; f.write(json.dumps([job, *res]) + "\n"); f.flush()
    assert set(done) == set(jobs), "記録に別の形の結果が混ざっているか、足りない"
    for (x, v, sc, *_), (w, ch, err, lock) in done.items():
        key = f"{x}={'LH'[v]}（{sc}）"; we[key] += w > 0
        if ch: (loud if err else quiet)[key] += 1
    for title, c in (("書込みの合図が出た", we), ("語が変わったのに印が出ない", quiet), ("語が変わって印が出た", loud)):
        print(f"- {title}: {sum(c.values())}（" + ("、".join(f"{k} {x}" for k, x in sorted(c.items()) if x) or "無い") + "）", flush=True)
