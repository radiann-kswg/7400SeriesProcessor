"""番地を比べる IC（74x688）が、ある 1 bit の違いだけを見落とすときの試し（8.14 節の問い G。机上。審査待ち・未採用）。

    python3 -B guard_bit.py        約 10 秒（4 並列）

模型は回路の担当の addr_guard.py（番地の番ありの形）。見落とす故障だけの正常な 1 語と、番地の切替 U1・U2 の足 1 本を重ねた場合を数える。
"""
import sys
from collections import Counter
from multiprocessing import Pool
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "2026-12-23_pmem_sdp"))
import addr_guard as M  # noqa: E402

P, Q = (2, 4, 6, 8, 11, 13, 15, 17), (3, 5, 7, 9, 12, 14, 16, 18)                       # HA0〜7、PA0〜7 の足
ADDR, base, BIT = (0x35, 0x00, 0xFF, 0xA6), M.logic, None


def logic(part, g, q, up):
    if part == "74x688" and BIT is not None: return base(part, lambda k: g(P[BIT] if k == Q[BIT] else k), q, up)
    return base(part, g, q, up)


def run(job):
    global BIT; BIT, one = job; M.logic = logic; return BIT, one[4], M.one(one)[1:]


if __name__ == "__main__":
    with Pool(4) as pool:
        c = Counter(r for *_, r in pool.map(run, [(b, (1, s, a, x, None)) for b in range(8) for s in (1, 2) for a in ADDR for x in (a, 255 - a, a ^ 1 << b)], chunksize=8))
        print("1 bit を見落とす故障だけ（正常な 1 語）:", {"・".join(k): n for k, n in c.items()})
        for name, when in (("始めから外れたまま", lambda f, r: (0, None)), ("書く 3 µs 前に外れて、書いた後に戻る", lambda f, r: (f - 3000, r + 250))):
            w = {s: when(*(x[0] for x in M.window(1, s)[:2])) for s in (1, 2)}
            jobs = [(b, (1, s, a, 255 - a, (r, k, x, *w[s]))) for b in (None, *range(8)) for s in w for r, k in M.PINS for x in (0, 1) for a in ADDR]
            c, who = Counter(), {}
            for b, cut, res in pool.map(run, jobs, chunksize=8):
                c[b is None, res] += 1
                if res == ("ほかの番地へ書いた", "印なし"): who.setdefault(b, set()).add(f"{cut[0][1:]}.{cut[1]}={'LH'[cut[2]]}")
            print(f"\n切替の足 1 本が、{name}")
            for ok in (True, False): print("- 比べる IC は", "正常:" if ok else "どれか 1 bit を見落とす:", {"・".join(k[1]): n for k, n in sorted(c.items()) if k[0] == ok})
            print("- 印なしで別の番地へ書く足:", {f"bit {b}": sorted(v) for b, v in sorted(who.items(), key=lambda t: str(t[0]))})
