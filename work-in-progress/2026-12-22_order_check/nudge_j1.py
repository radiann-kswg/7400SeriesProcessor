"""J1 のランドに近い配線を、向きを保ったまま少しずつずらし、間隔を 0.20 mm 以上にした写しを作る。審査前の試し。製造に使わない。

python nudge_j1.py <in.kicad_pcb> <out.kicad_pcb>      （numpy・scipy・shapely が要る。面は塗り直さないので、後で塗る）
配線の折れ点ごとの動きを未知数にして、「間隔を守る・線の向きを変えない・動きの合計を最小にする」を線形計画で解き、4 回繰り返して詰める。
パッドの中の折れ点は動かさない。線幅・ビアの数・線の本数・つながりは変えない。ほかの間隔は、今より狭くするなら 0.20 mm まで。
"""
import math
from pathlib import Path
import re
import sys

import numpy as np
from scipy.optimize import linprog
from scipy.sparse import csr_matrix
from shapely import STRtree
from shapely.geometry import LineString, Point
from shapely.ops import nearest_points

from j1_land import NUM, blocks, load, one

WANT, REACH, STEP, SEAT = 0.2005, 0.65, 0.12, 4.0


def nudge(src, out):
    t = Path(src).read_text("utf8")
    items, _ = load(src)
    pads = [i for i in items if i[0] == "パッド"]
    V, S = {}, []                       # 折れ点 (net, x, y) → 番号、配線 [a, b, 幅, 層, net]
    vid = lambda n, x, y: V.setdefault((n, round(x, 4), round(y, 4)), len(V))
    segs, vias = blocks(t, "segment"), blocks(t, "via")
    for b in segs:
        n = one(b, r'\(net "([^"]*)"\)')[0]
        a, e = (vid(n, *map(float, one(b, rf"\({k} {NUM} {NUM}\)"))) for k in ("start", "end"))
        S.append((a, e, float(one(b, rf"\(width {NUM}\)")[0]) / 2, one(b, r'\(layer "([^"]+)"\)')[0], n))
    for b in vias:
        n = one(b, r'\(net "([^"]*)"\)')[0]
        a = vid(n, *map(float, one(b, rf"\(at {NUM} {NUM}\)")))
        S.append((a, a, float(one(b, rf"\(size {NUM}\)")[0]) / 2, None, n))
    P0 = np.array([k[1:] for k in V]); P = P0.copy(); N = len(V)
    fixed = np.zeros(N, bool)
    for (n, x, y), k in V.items():
        fixed[k] = any(p[2] == n and p[4].distance(Point(x, y)) < 1e-6 for p in pads)
    # 線の途中に乗る折れ点（T 字）
    tee = []
    for (n, x, y), k in V.items():
        for s, (a, b, w, l, m) in enumerate(S):
            if m == n and k not in (a, b) and a != b and LineString([P[a], P[b]]).distance(Point(x, y)) < 1e-3:
                L2 = ((P[b] - P[a]) ** 2).sum()
                tee.append((k, a, b, float((P[k] - P[a]) @ (P[b] - P[a]) / L2)))
    holes = [Point(*map(float, one(f, rf"\n\t\t\(at {NUM} {NUM}"))).buffer(SEAT, 64) for f in blocks(t, "footprint") if '"MountingHole' in f]
    m = re.search(rf"\n\t\(gr_rect\n\t\t\(start {NUM} {NUM}\)\n\t\t\(end {NUM} {NUM}\)(?:(?!\n\t\)).)*?Edge\.Cuts", t, re.S)
    x0, y0, x1, y1 = map(float, m.groups())
    geom = lambda s: LineString([P[s[0]], P[s[1]]]) if s[0] != s[1] else Point(P[s[0]])
    solid = [(p[4], p[1].startswith("J1."), p[2]) for p in pads] + [(h, None, None) for h in holes]
    ref = {}
    for it in range(6):
        G = [geom(s) for s in S]
        A, B, rowC = [], [], []
        def ge(terms, rhs):                  # Σ 係数·動き ＋ 余り ≥ rhs
            A.append(terms); B.append(rhs)
        def along(i, p):                      # 配線 i の上の点 p の、両端の重み
            a, b = S[i][:2]
            if a == b: return [(a, 1.0)]
            u = float(np.clip((np.array(p) - P[a]) @ (P[b] - P[a]) / max(((P[b] - P[a]) ** 2).sum(), 1e-12), 0, 1))
            return [(a, 1 - u), (b, u)]
        ts, tp = STRtree(G), STRtree([g for g, *_ in solid])
        for i, s in enumerate(S):
            for j in tp.query(G[i], "dwithin", REACH):
                g, j1, n = solid[j]
                if n == s[4]: continue
                d = G[i].distance(g) - s[2]
                key = (i, "p", int(j)); ref.setdefault(key, d)
                goal = WANT if j1 else min(ref[key], 0.0 if j1 is None else WANT)
                p, q = nearest_points(G[i], g)
                v = np.array([p.x - q.x, p.y - q.y]); v /= np.hypot(*v)
                ge([(2 * k + c, w * v[c]) for k, w in along(i, (p.x, p.y)) for c in (0, 1)], goal - d)
            for j in ts.query(G[i], "dwithin", REACH + 0.3):
                if j <= i or S[j][4] == s[4] or (s[3] and S[j][3] and s[3] != S[j][3]): continue
                d = G[i].distance(G[j]) - s[2] - S[j][2]
                key = (i, "s", int(j)); ref.setdefault(key, d)
                goal = min(ref[key], WANT)
                near = [nearest_points(G[i], G[j])]
                near += [(Point(P[k]), nearest_points(G[j], Point(P[k]))[0]) for k in set(s[:2])]
                near += [(nearest_points(G[i], Point(P[k]))[0], Point(P[k])) for k in set(S[j][:2])]
                for p, q in near:
                    v = np.array([p.x - q.x, p.y - q.y]); D = np.hypot(*v)
                    if D < 1e-6 or D > REACH + s[2] + S[j][2]: continue
                    v /= D
                    ge([(2 * k + c, w * v[c]) for k, w in along(i, (p.x, p.y)) for c in (0, 1)]
                       + [(2 * k + c, -w * v[c]) for k, w in along(j, (q.x, q.y)) for c in (0, 1)], goal - (D - s[2] - S[j][2]))
        eq = []
        for a, b, *_ in S:
            if a != b:
                u = P0[b] - P0[a]; L0 = np.hypot(*u); u = u / L0
                # 短い線を 0 まで縮めない（縮むと、つながりの検査で端が浮いた線に見える）
                ge([(2 * b, u[0]), (2 * b + 1, u[1]), (2 * a, -u[0]), (2 * a + 1, -u[1])], min(L0, 0.05) - float(u @ (P[b] - P[a])))
                eq.append(([(2 * b, -u[1]), (2 * b + 1, u[0]), (2 * a, u[1]), (2 * a + 1, -u[0])],
                           -float(u[0] * (P[b] - P[a])[1] - u[1] * (P[b] - P[a])[0]), 20))
        for k, a, b, f in tee:
            u = P0[b] - P0[a]; u = u / np.hypot(*u)
            c = P[k] - (P[a] * (1 - f) + P[b] * f)
            eq.append(([(2 * k, -u[1]), (2 * k + 1, u[0]), (2 * a, u[1] * (1 - f)), (2 * a + 1, -u[0] * (1 - f)), (2 * b, u[1] * f), (2 * b + 1, -u[0] * f)],
                       -float(u[0] * c[1] - u[1] * c[0]), 200))
        # 未知数: 動き 2N、元の位置からのずれの大きさ 2N、間隔の余り、向きの余り（±）
        nA, nE = len(A), len(eq); T = 4 * N + nA + 2 * nE
        R, C, D, b_ub = [], [], [], []
        for r, (terms, rhs) in enumerate(zip(A, B)):
            for k, v in terms: R.append(r); C.append(k); D.append(-v)
            R.append(r); C.append(4 * N + r); D.append(-1.0); b_ub.append(-rhs)
        off = (P - P0).ravel(); r = nA
        for k in range(2 * N):
            for sg in (1, -1):
                R += [r, r]; C += [k, 2 * N + k]; D += [sg, -1.0]; b_ub.append(-sg * off[k]); r += 1
        Aub = csr_matrix((D, (R, C)), (r, T))
        R, C, D, b_eq = [], [], [], []
        for r, (terms, rhs, _) in enumerate(eq):
            for k, v in terms: R.append(r); C.append(k); D.append(v)
            R += [r, r]; C += [4 * N + nA + 2 * r, 4 * N + nA + 2 * r + 1]; D += [1.0, -1.0]; b_eq.append(rhs)
        Aeq = csr_matrix((D, (R, C)), (nE, T))
        cost = np.concatenate([np.zeros(2 * N), np.ones(2 * N), np.full(nA, 1000.0), np.repeat([w for *_, w in eq], 2)])
        lim = []
        for k in range(N):
            if fixed[k]: lim += [(0, 0), (0, 0)]
            else:
                e = 0.55 + 0.3
                lim += [(max(-STEP, min(0, x0 + e - P[k][0])), min(STEP, max(0, x1 - e - P[k][0]))),
                        (max(-STEP, min(0, y0 + e - P[k][1])), min(STEP, max(0, y1 - e - P[k][1])))]
        res = linprog(cost, Aub, b_ub, Aeq, b_eq, bounds=lim + [(0, None)] * (T - 2 * N), method="highs")
        assert res.status == 0, res.message
        P = P + res.x[:2 * N].reshape(-1, 2)
        short, bent = res.x[4 * N:4 * N + nA].max(initial=0), res.x[4 * N + nA:].max(initial=0)
    move = np.hypot(*(P - P0).T)
    new = {k: (round(P[v][0], 4), round(P[v][1], 4)) for k, v in V.items()}
    f = lambda v: f"{v:.4f}".rstrip("0").rstrip(".")
    cnt = 0
    for b in segs + vias:
        n = one(b, r'\(net "([^"]*)"\)')[0]; c = b
        for k in (("start", "end") if "(segment" in b else ("at",)):
            x, y = one(b, rf"\({k} {NUM} {NUM}\)")
            q = new[(n, round(float(x), 4), round(float(y), 4))]
            if math.dist(q, (float(x), float(y))) > 6e-5:
                c = c.replace(f"({k} {x} {y})", f"({k} {f(q[0])} {f(q[1])})")
        if c != b:
            assert t.count(b) == 1; t = t.replace(b, c); cnt += 1
    Path(out).write_text(t, "utf8", newline="\n")
    print(f"{Path(src).stem:9} 配線 {len(segs)} 本・ビア {len(vias)} 個のうち、変わったのは {cnt} 本。折れ点の動きは最大 {move.max():.3f} mm。"
          f"足りない間隔の残り {short:.4f}、向きのずれ {bent:.4f} mm")


if __name__ == "__main__":
    nudge(*sys.argv[1:3])
