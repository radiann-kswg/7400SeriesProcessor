"""1 語の終わりに 24 段が一斉に 0 へ戻るとき、送る線に出る余分な短いパルスを数える（机上の模型。審査前、採用していない）。

    python3 -B clear.py     約 3 分（1 本）

各段は 1 → 0 の遅れが違うので、Qa XOR Qb が一瞬だけ 1 になる。見つけたのは設計側（Codex、2026-12-25 21:51、設計枝 3c783fe の clear_edge.py）。
mask は同じ設計側の対策: XOR から出る 7 本（FIRE・PWE・TRACK・PROBE・GRANT・TK・LOE）を CLR_n と AND してから先へ出す（74x08 を 2 個）。
mask の後ろの数は、AND の側へ CLR_n が届くのが、164 の側より遅い時間（ns）。
"""
from collections import Counter
from multiprocessing import Pool
import watch as W

LINES = {"FIRE": 1, "PWE_n": 1, "TRACK": 1, "PROBE": 1, "GRANT": 1, "TK": 3, "LOE_n": 1}          # 1 語の正しいパルスの数
TERMS = ("FIRE", "PWE", "TRACK", "PROBE", "GRANT", "TK", "LOE")


W.NAME["遅れ"] = lambda g: {2: g(1)}                                          # 部品ではない。CLR_n が AND の側へ届くまでの配線の遅れ


class Bench(W.Bench):
    seen = None

    def put(s, net, x):
        was = s.v.get(net); super().put(net, x)
        if s.seen is not None and s.v[net] != was and net in LINES: s.seen.setdefault(net, []).append(s.t)


def parts(mask, ic=None):
    ic = ic or W.parts("watch")
    if mask:
        ic["D"] = ("遅れ", {1: "CLR_n", 2: "CLRM_n"})
        gates = [(r, a, b, y) for r in ("M1", "M2") for a, b, y in ((1, 2, 3), (4, 5, 6), (9, 10, 8), (12, 13, 11))]
        ic |= {r: ("74x08", {1: "GND", 2: "GND", 4: "GND", 5: "GND", 9: "GND", 10: "GND", 12: "GND", 13: "GND"}) for r in ("M1", "M2")}
        for n, (r, a, b, y) in zip(TERMS, gates):
            src, k = next((q, k) for q in ("T4", "T5", "T6") for k, x in ic[q][1].items() if x == n and k in (3, 6, 8, 11)); ic[src][1][k] = n + "_X"; ic[r][1].update({a: n + "_X", b: "CLRM_n", y: n})
    return ic


def word(job):
    mask, skew, seed = job; W.seq.parts = lambda: parts(mask); W.seq.logic = W.logic; b = Bench(seed); b.d["D", 2] = skew; out = []
    for _ in range(4):
        b.seen = {}; r = b.word(); assert W.seq.name(r) == W.seq.name((1, 1, 0, 0)), r
        out.append({n: [y - x for x, y in zip(t[2 * LINES[n]::2], t[2 * LINES[n] + 1::2])] for n, t in b.seen.items() if len(t) > 2 * LINES[n]})
    return out


if __name__ == "__main__":
    with Pool(1) as pool:
        for mask, skew in ((0, 0), (1, 0), (1, 10), (1, 20), (1, 40), (1, 60), (1, 100)):
            got = [w for r in pool.imap(word, [(mask, skew, s) for s in range(1, 41)]) for w in r]; c = Counter(n for w in got for n in w); far = max([0, *(x for w in got for v in w.values() for x in v)])
            print(f"{f'mask、遅れ {skew} ns' if mask else '元（watch、13 個）'}: {len(got)} 語のうち、余分なパルスが出た語 {sum(bool(w) for w in got)}（{'、'.join(f'{n} {c[n]}' for n in LINES if c[n]) or '無い'}）、最長 {far} ns", flush=True)
