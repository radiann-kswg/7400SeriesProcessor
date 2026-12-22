"""先行 6 枚の囲いを、公差の悪い側で確かめる。python3 six3d.py <リポジトリ>   （要: trimesh、manifold3d、scipy。code.json のある所で動かす）
違う差し方: 筒の縁と輪の上面の形を 0.05 mm の升目にし、水平のずれを全部（1 升ごと）試して、輪の中へ降りられる位置を探す。
正しい差し方: 板の間隔・支柱の高さ・横のずれ・印刷の太りを重ねて傾け、囲いと母板・ソケット・輪の最小の隙間を出す。"""
import sys, itertools
from pathlib import Path
from scipy.signal import fftconvolve
from model3d import *
SIX = ("acc", "alu8", "ram", "rsel", "mul", "reg8_574")
H = 0.05
SOCKMAX = (1.67, 2.65, 8.8)                             # ソケット: 端の端子から樹脂の端、幅の半分、高さ（図面の最大）
def raster(cs, x0, y0, nx, ny):
    """断面（多角形の集まり）を升目にする。中心が中にある升を 1 にする。"""
    X = x0 + H*(np.arange(nx) + .5); Y = y0 + H*(np.arange(ny) + .5); g = np.zeros((ny, nx), bool)
    for p in cs.to_polygons():
        p = np.asarray(p); q = np.roll(p, -1, 0)
        for (xa, ya), (xb, yb) in zip(p, q):
            if ya == yb: continue
            lo, hi = min(ya, yb), max(ya, yb); r = np.nonzero((Y > lo) & (Y <= hi))[0]
            for j in r: g[j, X > xa + (Y[j] - ya)*(xb - xa)/(yb - ya)] ^= True      # 偶奇の規則
    return g
def free(p, q, rot, e):
    """カード p の筒をスロット q へ。輪にもソケットにも掛からずに降りられるずれ (dx, dy) を全部返す（筒の J1.1 の位置）。"""
    size(e); s = skirt2(p)
    if rot: s = s.rotate((0, 0, 180)).translate((L(p), -P, 0))
    a = s.slice(-float(K["SKIRT"]) + .05); b = (ring2(q) + box(-1.27, L(q) + 1.27, -P/2 - 2.5, -P/2 + 2.5, 0, 8.5)).slice(float(K["RING_H"]) - .05)
    size(); A, B = a.bounds(), b.bounds()
    na = [int((A[2 + i] - A[i])/H) + 4 for i in (0, 1)]; nb = [int((B[2 + i] - B[i])/H) + 4 for i in (0, 1)]
    ga = raster(a, A[0] - H, A[1] - H, *na); gb = raster(b, B[0] - H, B[1] - H, *nb)
    c = fftconvolve(gb.astype("f4"), ga[::-1, ::-1].astype("f4")); j, i = np.nonzero(c < 0.5)
    dx = (B[0] - H) - (A[0] - H) + H*(i - (na[0] - 1)); dy = (B[1] - H) - (A[1] - H) + H*(j - (na[1] - 1))
    return dx, dy
def danger(p, q, rot, dx, dy, near):
    """降りられる位置のうち、どれかのピンが、どれかの端子の中心から near 以内に来る所。"""
    r = lambda v: v - P*np.round(v/P); ix, iy = np.round(dx/P), np.round(dy/P)
    over = (ix > -N[p]/2) & (ix < N[q]/2) & (abs(iy) <= 1); k = over & (np.hypot(r(dx), r(dy)) < near); return dx[k], dy[k]
def rear(repo, c):
    """奥の支柱 H3・H4 の位置（J1.1 が原点）。"""
    import re; t = (repo/f"hw/cards/{c}/pcb/{c}.kicad_pcb").read_text(encoding="utf8"); d = {}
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
    repo = Path(sys.argv[1])
    print("違う差し方: 囲いが面ごとに e だけ痩せたとき、輪の中へ降りられ、ピンが端子の中心から 0.9 mm 以内に来るずれ")
    for e in (0, -.10, -.12, -.14, -.20):
        bad = []
        for p, q, rot in itertools.product(SIX, N, (0, 1)):
            dx, dy = danger(p, q, rot, *free(p, q, rot, e), 0.9)
            if p == q and not rot: k = np.hypot(dx, dy) > 1.0; ok = np.abs(np.r_[dx[~k], dy[~k]]).max() if (~k).any() else None; dx, dy = dx[k], dy[k]
            if len(dx): bad.append((p, q, "逆" if rot else "正", len(dx), round(float(dx[0]), 2), round(float(dy[0]), 2)))
        print(f"  e={e:+.2f}: ", len(bad), "組", bad[:3], flush=True)
    print("正しい差し方: 面ごとの太り 0.10、輪と筒の高さ +0.2、ソケットは図面の最大、間隔 10.85〜11.15、支柱の左右の差 0.1。最小の隙間")
    for mean, side in ((.05, .10), (.10, .10), (.15, .15)):
        print(f" 支柱の平均 ±{mean:.2f}、横のずれ 各軸 ±{side:.2f}")
        for c in SIX: print(f"  {c}: ", "、".join(f"{n} {'当たる' if v[0] < 0 else format(v[0], '.3f')}" for n, v in fits(repo, c, mean, side).items()))
