#!/usr/bin/env python3
"""46 種の故障を、線の途中の動きを見張らず「決めた場面の決めた行で線を 1 回ずつ読む」だけで見つけられるかを数える（机上。審査待ち）。

    python3 -B strobe.py model.json model.npz [out.json]        （model.* は pair_gpu の README 4 章。46 種の名前は side_check.md から読む）

side_check.py は「値の移り変わりの並び」が違えば見えると数えた。それには線ごとに見張る回路が要る。ここでは、台本の行（時計の半周期ごとの刻み）を
1 つ選んで、その行の整定した値を読む。故障なしの値と故障のときの値が両方とも 0 か 1 に決まっていて、違うときだけ「見える」と数える
（電源を入れた直後の不定〈X〉で決まらない値は、どちらの側でも使わない）。だから、始まりの状態によらず見える。
場面・行・線は欲張り法で選ぶ（最小とは限らない）。点検の間は、記憶の選択がこの模型の外（最後の段）で閉じてある前提。
"""
import json, re, sys
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "2026-12-24_pair_gpu"))
import pair_gpu as P                                    # noqa: E402
from side_check import nets                             # noqa: E402
SKIP = {"WR_n", "WS_n"}                                 # 記憶の側の線。選択を閉じると読めない


def quiet46():
    rows = re.findall(r"^\|([AB])\|([^|]+)\|", (HERE / "side_check.md").read_text(encoding="utf-8"), re.M); assert len(rows) == 46
    return {n: s for s, n in rows}


def grid(xp, M, fault, scenes):
    """場面ごとの (台本の行, 線) の値。0・1 と、決まらない 2。"""
    r = P.simulate(xp, M, scenes, [fault] * len(scenes), [M["nf"]] * len(scenes), cap=512, trace=True)
    act = np.stack([a for a, _ in r["rows"]]); v = np.stack([x for _, x in r["rows"]]).astype(np.uint8); ex = np.stack(r["extra"]); out = []
    for e in range(len(scenes)):
        if r["deferred"][e]: out.append(None); continue
        n = int(M["slen"][scenes[e]]); pos = np.cumsum(act[:, e] & ~ex[:, e]) - 1; g = np.full((n, v.shape[1]), 2, np.uint8)
        for t in np.nonzero(act[:, e])[0]: g[pos[t]] = v[t, :, e]                              # 同じ行のやり直しは、後の値で上書き
        out.append(g)
    return out


def main(src, npz, dst=None):
    M = P.load(npz); names, rc, idx = nets(src, M); M["names"] = names + rc; M["nameidx"] = [idx[n] for n in M["names"]]; xp = P.NP(); F = {f["name"]: i for i, f in enumerate(M["faults"])}; side = quiet46(); S = len(M["slen"]) - 1
    keep = [k for k, n in enumerate(M["names"]) if n not in SKIP and n not in M["INP"]]
    miss = [n for n in side if n not in F]
    if miss: print("この形に無い故障: " + "、".join(miss))
    scenes = list(range(S + 1)); base = grid(xp, M, M["nf"], scenes); see = {}
    for n in side:
        if n in miss: continue
        pts = set()
        for s, (g, b) in enumerate(zip(grid(xp, M, F[n], scenes), base)):
            if g is None or b is None: continue
            for p, k in np.argwhere((b[:, keep] < 2) & (g[:, keep] < 2) & (b[:, keep] != g[:, keep])): pts.add((s, int(p), keep[k]))
        see[n] = pts; print(f"{side[n]} {n}: {len(pts)} か所、場面 {len({s for s, _, _ in pts})}", file=sys.stderr, flush=True)
    none = [n for n in see if not see[n]]; left = {n: v for n, v in see.items() if v}
    print(f"読む線の候補 {len(keep)} 本。見える {len(left)}／{len(side)} 種。見えない: " + ("、".join(none) or "無い"))
    if dst: json.dump(dict(names=M["names"], see={n: sorted(v) for n, v in see.items()}, base=None), open(dst, "w"), ensure_ascii=False)
    kind = [M["KIND"][k] for k in M["kind"][:S]] + ["正常な 1 語"]; pick = {}
    for key, title in ((lambda x: x[0], "場面を少なく"), (lambda x: x[2], "読む線を少なく"), (lambda x: x, "読む回数を少なく")):
        rest = {n: {key(x) for x in v} for n, v in left.items()}; used = []
        while rest:
            cnt = {}
            for v in rest.values():
                for x in v: cnt[x] = cnt.get(x, 0) + 1
            b = max(sorted(cnt), key=cnt.get); used.append((b, cnt[b])); rest = {n: v for n, v in rest.items() if b not in v}
        lab = lambda x: f"{kind[x]}#{x}" if title[0] == "場" else M["names"][x] if title[1:3] == "む線" else f"{kind[x[0]]}#{x[0]} の {x[1]} 行 {M['names'][x[2]]}"
        print(f"- {title}: {len(used)}: " + "、".join(f"{lab(x)}（{c}）" for x, c in used)); pick[title] = used


if __name__ == "__main__":
    if len(sys.argv) not in (3, 4): sys.exit(__doc__)
    main(*sys.argv[1:])
