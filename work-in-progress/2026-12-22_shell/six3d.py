"""カードの囲いを、公差の悪い側で確かめる。python3 six3d.py <リポジトリ> [tilt] [cards=pc,clk,…（既定は先行 6 枚）]   （要: trimesh、manifold3d、shapely 2 以上。code.json のある所で動かす。4 並列で約 3 分、tilt を付けると約 10 分）
違う差し方: 筒の縁と輪の上面を三角形に分け、ミンコフスキー差で、輪の中へ降りられる水平のずれの範囲を升目を使わずに求める。
傾き（tilt）: 縁が載る所の凸包から、端子の近くへ来たピンまでの距離の最大。atan(入口までの残り ÷ 距離) が、入口に届く傾き。傾けたときに縁が横へ動いて外れる分は入れていないので、甘い側の目安。
正しい差し方: 板の間隔・支柱の高さ・横のずれ・印刷の太りを重ねて傾け、囲いと母板・ソケット・輪の最小の隙間を出す。"""
import sys, csv, itertools
from multiprocessing import Pool
from pathlib import Path
import shapely, manifold3d
from shapely.affinity import translate
from model3d import *
SIX = ("acc", "alu8", "ram", "rsel", "mul", "reg8_574")
SOCKMAX = (1.67, 2.65, 8.8)                             # ソケット: 端の端子から樹脂の端、幅の半分、高さ（図面の最大）
NEAR = 0.9                                              # ピンが端子の中心からこの距離までに来る所を危ないとみなす
def tris(cs): ps = [np.asarray(p, float) for p in cs.to_polygons()]; return np.vstack(ps)[np.asarray(manifold3d.triangulate(ps))]
def rims(p, q, rot, e, dw):
    """カード p の筒の縁（向き rot）と、スロット q の輪の上面。e は囲いの面ごとの太り、dw はソケットの幅 5.0 からの細り。"""
    size(e); s = skirt2(p)
    if rot: s = s.rotate((0, 0, 180)).translate((L(p), -P, 0))
    a, b = tris(s.slice(-float(K["SKIRT"]) + .05)), tris(ring2(q).slice(float(K["RING_H"]) - .05)); size()
    return a, np.vstack([b, tris(box(-1.47, L(q) + 1.47, -P/2 - 2.5 + dw/2, -P/2 + 2.5 - dw/2, 0, 8.5).slice(4.0))])
def shifts(p, q, rot): return [(i, j) for i in range(1 - N[p]//2, N[q]//2) for j in (-1, 0, 1) if (p, 0, i, j) != (q, rot, 0, 0)]
def gap(t):
    """輪にもソケットにも掛からずに降りられ、どれかのピンが端子の近くへ来るずれの範囲の面積。"""
    p, q, rot, e, dw = t; a, b = rims(p, q, rot, e, dw)
    w = shapely.union_all([shapely.Point(P*i, P*j).buffer(NEAR, 32) for i, j in shifts(p, q, rot)]); x0, y0, x1, y1 = w.bounds
    m = (b[:, None, :, None, :] - a[None, :, None, :, :]).reshape(-1, 9, 2); lo, hi = m.min(1), m.max(1)
    m = m[(lo[:, 0] < x1) & (hi[:, 0] > x0) & (lo[:, 1] < y1) & (hi[:, 1] > y0)]
    return w.difference(shapely.union_all(shapely.convex_hull(shapely.multipoints(m)))).area
def lever(t):
    """端子の近く（0.1 mm 刻み）へ来たピンが、縁の載る所の凸包からいちばん離れる距離。載る所が無ければ無限大。向きは 0° と 180° だけ。"""
    p, q, rot, e, dw = t; A, B = (shapely.union_all(shapely.polygons(m)).simplify(5e-3) for m in rims(p, q, rot, e, dw)); shapely.prepare(B)
    g = np.array([(x, y) for x in np.arange(-.8, .81, .1) for y in np.arange(-.8, .81, .1) if np.hypot(x, y) < NEAR]); best = 0
    for i, j in shifts(p, q, rot):
        d = g + (P*i, P*j); h = shapely.convex_hull(shapely.intersection(np.array([translate(A, *v) for v in d]), B))
        for c in {max(0, -i), min(N[p]//2, N[q]//2 - i) - 1}:
            for r in (0, -1):
                if -1 <= r + j <= 0: best = max(best, np.where(shapely.is_empty(h), np.inf, shapely.distance(h, shapely.points(d + (P*c, P*r)))).max())
    return float(best)
def rear(repo, c):
    """奥の支柱 H3・H4 の位置（J1.1 が原点）。正式な基板が無いカードは、母板 T5d の割り当ての表から取る。"""
    import re; f = repo/f"hw/cards/{c}/pcb/{c}.kicad_pcb"; d = {}
    if not f.exists():
        with open(repo/"work-in-progress/2026-12-22_main_route/mech_j1_holes.csv", encoding="utf-8-sig") as g: r = next(r for r in csv.DictReader(g) if (r["plan"], r["card"]) == ("plan2kai", c))
        return [(float(r[h + "_x"]) - float(r["j1_1_x"]), float(r[h + "_y"]) - float(r["j1_1_y"])) for h in ("H3", "H4")]
    t = f.read_text(encoding="utf8")
    for b in re.findall(r"\n\t\(footprint .*?\n\t\)", t, re.S): d[re.search(r'"Reference" "([^"]+)"', b)[1]] = [float(v) for v in re.search(r"\n\t\t\(at ([-\d.]+) ([-\d.]+)", b).groups()]
    return [(d[h][0] - d["H1"][0] + H1X, d[h][1] - d["H1"][1] + HY) for h in ("H3", "H4")]
def pose(s, c, posts, g, z3, z4, dx, dy):
    """J1 の中央の高さ g、奥の支柱の高さ z3・z4 で決まる面に、筒を合わせる。"""
    px, py = L(c)/2, -P/2; (x3, y3), (x4, _) = posts; sx = (z4 - z3)/(x4 - x3); sy = ((z3 + sx*(px - x3)) - g)/(y3 - py)
    n = np.array([-sx, -sy, 1.0]); n /= np.linalg.norm(n); u = np.array([1, 0, sx]); u /= np.linalg.norm(u); v = np.cross(n, u)
    R = np.column_stack([u, v, n]); t = np.array([px + dx, py + dy, g]) - R @ np.array([px, py, 0]); return s.transform(np.column_stack([R, t]))
def fits(repo, c, mean, side, e=0.10):
    size(e, 0.2, 0.2); s, r = skirt2(c), ring2(c); size(); post = rear(repo, c); ex, w, h = SOCKMAX
    # 比べる相手: 母板の面、ソケットの両端、ソケットの横、輪
    sock = box(-ex, L(c) + ex, -P/2 - w, -P/2 + w, 0, h); floor = box(-60, L(c) + 60, -60, 60, -1, 0); out = {}
    for g, a, d, x, y in itertools.product((10.85, 11.15), (11 - mean, 11 + mean), (-.1, .1), (-side, side), (-side, side)):
        q = pose(s, c, post, g, a - d/2, a + d/2, x, y)
        for n, f in (("母板", floor), ("ソケット", sock), ("輪", r)):
            v = -1.0 if (q ^ f).volume() > 1e-6 else q.min_gap(f, 2.0); out[n] = min(out.get(n, (9,)), (v, g, a, d, x, y))
    return out
if __name__ == "__main__":
    repo = Path(sys.argv[1]); SIX = next((tuple(a[6:].split(",")) for a in sys.argv if a.startswith("cards=")), SIX); pairs = list(itertools.product(SIX, N, (0, 1))); pool = Pool(4)
    print("違う差し方: 囲いが面ごとに e だけ痩せ、ソケットの幅が dw だけ細いとき、輪の中へ降りられてピンが端子の近くへ来る組（{} 通り）".format(len(pairs)))
    for e, dw in ((-.10, 0), (-.15, 0), (-.155, 0), (-.10, .3), (-.12, .3), (-.13, .3)):
        bad = [t[:3] for t, a in zip(pairs, pool.map(gap, [(*t, e, dw) for t in pairs], 1)) if a > 1e-7]; print(f"  e={e:+.3f} dw={dw}: ", len(bad), "組", bad[:3], flush=True)
    if "tilt" in sys.argv:
        print("傾き: 入口までの残り 1.96・1.25・0.85・0.45 mm のときに、入口に届く傾きの最小")
        for e, dw in ((0, 0), (-.10, 0), (-.10, .3)):
            d, t = max(zip(pool.map(lever, [(*t, e, dw) for t in pairs], 1), pairs)); print(f"  e={e:+.2f} dw={dw}: 距離 {d:.2f} {t} ", [round(float(np.degrees(np.arctan(l/d))), 1) for l in (1.96, 1.25, .85, .45)], flush=True)
    print("正しい差し方: 面ごとの太り 0.10、輪と筒の高さ +0.2、ソケットは図面の最大、間隔 10.85〜11.15、支柱の左右の差 0.1。最小の隙間")
    for mean, side in ((.05, .10), (.10, .10), (.15, .15)):
        print(f" 支柱の平均 ±{mean:.2f}、横のずれ 各軸 ±{side:.2f}")
        for c in SIX: print(f"  {c}: ", "、".join(f"{n} {'当たる' if v[0] < 0 else format(v[0], '.3f')}" for n, v in fits(repo, c, mean, side).items()))
