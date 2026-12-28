"""筒と輪をねじで留めるときの位置決めと、ねじの持ち。python3 mount.py <リポジトリ>   （要: six3d.py と同じ。4 並列で約 30 秒）
ずれ: 筒と輪の左右の留めねじの所で、横 dx と前後 dy が別々に ±s 動くとする（左右の dy が逆なら、斜めに回したときのずれになる）。
six3d.py の正しい差し方と同じ公差（太り 0.10、輪と筒の高さ +0.2、ソケットは図面の最大、間隔 10.85〜11.15、支柱の平均 ±0.10・左右の差 0.1）を重ねる。"""
import itertools, math, sys
from multiprocessing import Pool
from pathlib import Path
from six3d import *
REPO = Path(sys.argv[1]); ALL = tuple(N)

def worst(c, s, ring_too=False, mean=.10):
    """囲いの筒が ±s ずれたときの、母板・ソケット・輪との最小の隙間。ring_too なら輪も逆向きに ±s（筒と輪の間は 2s）。当たれば負。"""
    size(.10, .2, .2); sk, rg = skirt2(c), ring2(c); size(); post = rear(REPO, c); ex, w, h = SOCKMAX
    sock = box(-ex, L(c) + ex, -P/2 - w, -P/2 + w, 0, h); floor = box(-60, L(c) + 60, -60, 60, -1, 0); out = {}
    xa, xb = H1X, L(c) + H2X
    for g, a, d, x, ya, yb in itertools.product((10.85, 11.15), (11 - mean, 11 + mean), (-.1, .1), (-1, 1), (-1, 1), (-1, 1)):
        for k, fs in ((s, (("母板", floor), ("ソケット", sock))), (2*s if ring_too else s, (("輪", rg),))):
            t = math.degrees(math.atan2(k*(yb - ya), xb - xa)); mid = k*(ya + yb)/2
            q0 = sk.translate((-(xa + xb)/2, -HY, 0)).rotate((0, 0, t)).translate(((xa + xb)/2, HY, 0))
            q = pose(q0, c, post, g, a - d/2, a + d/2, k*x, mid)
            for n, f in fs: out[n] = min(out.get(n, 9), -1.0 if (q ^ f).volume() > 1e-6 else q.min_gap(f, 2.0))
    return out
def limit(t):
    """当たらない s の上限（0.005 mm 刻み）。"""
    c, both = t; lo, hi = 0, 100
    while hi - lo > 1:
        m = (lo + hi)//2
        if min(worst(c, m*.005, both).values()) > 0: lo = m
        else: hi = m
    return lo*.005
def play(hole, pos=.075, screw=2.87):
    """ねじ 1 本が穴の中で片側へ動ける量。穴は +0.08、ねじは細い側、穴の位置の公差は 1 軸の値。"""
    return (hole + .08 - screw)/2 + pos
def room(hole, pos=.075, screw=2.98):
    """逆に、いちばん動けない組（穴は −0.08、ねじは太い側）で、中心を合わせるために確実に動かせる量。
    (穴の位置が 1 軸だけずれるとき, 両軸ともずれ、両軸へ同時に動かすときの各軸)"""
    r = (hole - .08 - screw)/2; return r - pos, r/math.sqrt(2) - pos

if __name__ == "__main__":
    print(f"ねじの穴だけに任せたとき: 穴 3.4 mm で片側 {play(3.4):.2f} mm、3.2 mm で {play(3.2):.2f} mm、公称どうし {(3.4 - 3.0)/2:.2f} mm。中心合わせに確実に使える量（1 軸だけ、両軸同時の各軸）は", {h: tuple(round(v, 3) for v in room(h)) for h in (3.4, 3.2)})
    old = {c: min(v[0] for v in fits(REPO, c, .10, .10).values()) for c in ("acc", "reg8_574")}; new = {c: min(worst(c, .10).values()) for c in old}
    print("six3d.py の値（回さない）と、回す分を足した値:", {c: (round(old[c], 3), round(new[c], 3)) for c in old})
    assert all(new[c] <= old[c] + 1e-6 for c in old)
    with Pool(4) as pool:
        one, two = (dict(zip(ALL, pool.map(limit, [(c, b) for c in ALL], 1))) for b in (False, True))
        at = dict(zip(ALL, pool.starmap(worst, [(c, .10, True) for c in ALL], 1)))
    for c in ALL: print(f"{c:9s} 筒だけ ±{one[c]:.3f}、筒と輪が逆向きに各 ±{two[c]:.3f}。各 ±0.10 のときの隙間", {k: "当たる" if v < 0 else round(v, 3) for k, v in at[c].items()})
    ok = min(two.values()); print(f"11 種とも当たらない上限: 筒と輪が各 ±{ok:.3f} mm")
    print("各 ±0.090 mm のときの reg8_574 の最小の隙間", round(min(worst("reg8_574", .09, True).values()), 4), "mm（Codex の別の式で 0.002365）")
    assert .085 < ok < .10 and play(3.4) > ok and play(3.2) > ok      # ねじの穴だけでは足りない
    assert min(worst("reg8_574", .15, True).values()) < 0             # 悪い例を見つけられること
