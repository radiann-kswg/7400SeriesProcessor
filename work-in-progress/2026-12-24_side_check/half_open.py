#!/usr/bin/env python3
"""片方の側だけを閉じたままにすると、スイッチの短絡が 1 語の書込みで見えるか（机上。審査待ち）。

675 場面には「A だけを閉じて B を開く」場面が無いので、閉じる手段の代わりに、単独で PULSE（または OPEN）が 1 度も出ない故障を使う。
    python3 -B half_open.py model.json model.npz        （引数は side_check.py と同じもの）
"""
import sys
import numpy as np
import side_check as C
P = C.P


def main(src, npz):
    M = P.load(npz); names, rc, idx = C.nets(src, M); w = names + rc; M["nameidx"] = [idx[n] for n in w]
    k = {n: i for i, n in enumerate(w)}; F = M["faults"]; nf = M["nf"]; S = len(M["slen"]) - 1; xp = P.NP()

    def trace(a, g):
        r = P.simulate(xp, M, [S] * len(a), a, g, cap=512, trace=True); act = np.stack([x for x, _ in r["rows"]]); v = np.stack([x for _, x in r["rows"]])
        assert not r["deferred"].any()
        return [v[act[:, e], :, e] for e in range(len(a))]
    seq = lambda x, n: tuple(int(q) for i, q in enumerate(x[:, k[n]]) if i == 0 or q != x[i - 1, k[n]])
    base = trace([nf], [nf])[0]; one = trace(list(range(nf)), [nf] * nf)
    for sw, shut, other in (("スイッチ shortA", "PULSE", "OPEN"), ("スイッチ shortB", "OPEN", "PULSE")):
        s = next(i for i in range(nf) if F[i]["name"] == sw)
        off = [i for i in range(nf) if seq(one[i], shut) == (0,) and seq(one[i], other) == seq(base, other)]
        both = trace(off, [s] * len(off)); n = lambda T, net: sum(0 in seq(t, net) for t in T)
        print(f"{sw}: {shut} だけが 1 度も出ない故障 {len(off)} 種。1 語の書込みで WE_n が L になるもの: 故障だけ {n([one[i] for i in off], 'WE_n')} 種、"
              f"短絡を重ねる {n(both, 'WE_n')} 種。SRAM に届く WR_n が L になるもの: 短絡を重ねる {n(both, 'WR_n')} 種")


if __name__ == "__main__":
    if len(sys.argv) != 3: sys.exit(__doc__)
    main(*sys.argv[1:])
