"""囲いの立体（STL）と、立体どうしの当たりの確かめ。python3 solid.py（check を付けると当たりも調べる、約 35 秒）
輪: z=0 が母板の上面。筒: 書き出しは座が下（z=0 がカードの下面、上へ伸びる向き）で、そのまま印刷できる。"""
import json, os, sys
import numpy as np, trimesh
from manifold3d import Manifold, Mesh
from shell_geom import *
code = {tuple(k.split(":")): tuple(v) for k, v in json.load(open("code.json")).items()}
BASE, M3, SPC, SPC_L = 1.0, 3.4, 6.6, 9.0      # 座の厚さ, ねじ穴, 支柱の逃げ, 支柱の長さ
def box(x0, x1, y0, y1, z0, z1): return Manifold.cube((x1-x0, y1-y0, z1-z0)).translate((x0, y0, z0))
def cyl(x, y, z0, z1, dia): return Manifold.cylinder(z1-z0, dia/2, dia/2, 64).translate((x, y, z0))
def ring(c):
    LL = L(c)
    m = box(-EX_L, LL+EX_R, RO[1], RO[0], 0, RING_H) - box(-RI[0], LL+RI[0], RI[2], RI[1], -1, 20)
    for x in (H1X, LL+H2X): m = m - cyl(x, HY, -1, 20, M3) - cyl(x, HY, BASE, 20, SPC)
    if c in NOTCH: m = m - box(NOTCH[c][0], NOTCH[c][1], RO[1]-1, RI[2]+.01, -1, 20)      # 奥の壁を高さいっぱい欠く
    for x, s in ribs(c, code):
        m = m + (box(x-RIB_W/2, x+RIB_W/2, SI[1]+.2, RI[1]+.4, 0, RING_H) if s == "F" else box(x-RIB_W/2, x+RIB_W/2, RI[2]-.4, SI[2]-.2, 0, RING_H))
    return m
def skirt(c):
    """カードの下面を z=0、下向きを -z とした、組んだときの姿勢。"""
    LL = L(c)
    m = box(-SO[0], LL+SO[0], SO[2], SO[1], -SKIRT, 0) + box(-EX_L, LL+EX_R, HY-3.2, HY+3.2, -BASE, 0)
    m = m - box(-SI[0], LL+SI[0], SI[2], SI[1], -20, 1)
    for x in (H1X, LL+H2X): m = m - cyl(x, HY, -5, 5, M3)
    top = -(CARD_GAP - RING_H - 0.5)            # 切り欠きの奥（突起の上端より 0.5 mm 上）
    for x, s in ribs(c, code):
        m = m - (box(x-SLOT_W/2, x+SLOT_W/2, SI[1]-.1, SO[1]+.1, -20, top) if s == "F" else box(x-SLOT_W/2, x+SLOT_W/2, SO[2]-.1, SI[2]+.1, -20, top))
    return m
def fixed(c):
    """母板側で動かない物: 輪・ソケット・支柱 2 本。"""
    LL = L(c); m = ring(c) + box(-SOCK[0], LL+SOCK[0], SOCK[2], SOCK[1], 0, SOCK_H)
    for x in (H1X, LL+H2X): m = m + cyl(x, HY, BASE, BASE+SPC_L, 5.5)
    return m
def pins(c):
    return [(P*i, y) for i in range(N[c]//2) for y in (0, -P)]
def stop(a, b, rot=0, dx=0, dy=0):
    """カード a の筒をスロット b へ水平に降ろし、初めて当たる板の間隔。当たらなければ None。"""
    s = skirt(a)
    if rot: s = s.rotate((0, 0, 180)).translate((L(b), -P, 0))
    s = s.translate((dx, dy, 0)); f = FX[b]
    for g in np.arange(21.0, CARD_GAP - 1e-6, -0.05):
        if (s.translate((0, 0, float(g))) ^ f).volume() > 1e-3: return round(float(g), 2)
    return None
def save(m, fn, flip=False):
    m = m.mirror((0, 1, 0))          # 計算の y は手前が正（左手系）。実物の向きに直して書き出す
    if flip: m = m.rotate((180, 0, 0))
    q = m.to_mesh(); t = trimesh.Trimesh(np.asarray(q.vert_properties)[:, :3], np.asarray(q.tri_verts))
    t.apply_translation((0, 0, -t.bounds[0][2])); t.export(fn)
    print(f"{fn}: 閉じた面 {t.is_watertight}、大きさ {np.round(t.extents, 2)} mm、体積 {t.volume/1000:.2f} cm3、部品数 {len(m.decompose())}")
if __name__ == "__main__" and "check" in sys.argv:
    FX = {c: fixed(c) for c in N}
    print("正しい組: ", {c: stop(c, c) for c in N}, "（None = 11.05 mm まで当たらず降りる）")
    for d in (0.3, 0.4): print(f"  ±{d} mm ずれ:", {c: [stop(c, c, 0, x, y) for x in (-d, d) for y in (-d, d)] for c in ("acc", "pmem")})
    bad = []
    for a in N:
        for b in N:
            for rot in (0, 180):
                if a == b and not rot: continue
                for align in ((0, 0), (L(b)-L(a), 0)):
                    # 左端そろえと右端そろえ、さらに 1 列ずつの横ずれ・1 段の前後ずれ
                    for k in (-1, 0, 1):
                        for j in (-1, 0, 1):
                            off = align[0] if not rot else -align[0]
                            g = stop(a, b, rot, off + P*k, P*j)
                            if g is None or g < PIN_OUT + SOCK_H + 1: bad.append((a, b, rot, off, k, j, g))
    print("違う差し方で、ピンが入口に届くまで 1 mm を切る組:", len(bad), bad[:5])
    for k, j in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        r = {c: stop(c, c, 0, P*k, P*j) for c in N}; print("自分のスロットで", (k, j), "ずれ: 最小の間隔", min(v for v in r.values()) if None not in r.values() else r)
if __name__ == "__main__":
    save(ring("reg8_574"), "reg8_574_ring.stl"); save(ring("acc"), "acc_ring.stl"); save(skirt("acc"), "acc_skirt.stl", True); save(skirt("clk"), "clk_skirt.stl", True)
