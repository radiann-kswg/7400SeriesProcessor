"""製造用 ZIP の銅とドリルだけから、つながりと距離を求め、基板のデータの端子の信号と比べる。

使い方: python gerber_net.py <基板.kicad_pcb> <ZIP> [<基板.kicad_pcb> <ZIP> ...]
必要なもの: gerbonara、shapely 2、numpy。KiCad は使わない。
つながり: 同じ層で重なる銅と、めっき穴でつながる銅を 1 つにまとめる。断線と短絡のどちらでも「違い」に出る。
距離: つながっていない銅どうし、ランドと配線、穴の縁と銅、環、支柱の穴と銅、基板端と銅。円は折れ線で近似し、誤差は 0.001 mm より小さい。
"""
import re, sys, zipfile
from collections import defaultdict

import kpcb
from gerbonara import GerberFile
from gerbonara.apertures import ApertureMacroInstance, CircleAperture, ObroundAperture, RectangleAperture
from shapely import LineString, Point, Polygon, STRtree, box, make_valid

from gerber_view import drill, outline

QS = 32


def shape(o):
    k = type(o).__name__
    if k == "Region":
        return make_valid(Polygon([(float(x), float(y)) for x, y in o.outline]))
    a = o.aperture
    if k == "Line":
        assert isinstance(a, CircleAperture), a
        return LineString([(o.x1, o.y1), (o.x2, o.y2)]).buffer(a.diameter / 2, quad_segs=QS)
    assert k == "Flash", k
    if isinstance(a, CircleAperture): return Point(o.x, o.y).buffer(a.diameter / 2, quad_segs=QS)
    if isinstance(a, RectangleAperture): return box(o.x - a.w / 2, o.y - a.h / 2, o.x + a.w / 2, o.y + a.h / 2)
    if isinstance(a, ObroundAperture):
        d = abs(a.w - a.h) / 2; p = (d, 0) if a.w > a.h else (0, d)
        return LineString([(o.x - p[0], o.y - p[1]), (o.x + p[0], o.y + p[1])]).buffer(min(a.w, a.h) / 2, quad_segs=QS)
    assert isinstance(a, ApertureMacroInstance) and a.macro.name == "RoundRect", a
    r, *q = a.parameters[:9]
    return Polygon([(o.x + q[i], o.y + q[i + 1]) for i in range(0, 8, 2)]).buffer(r, quad_segs=QS)


def check(pcb, z):
    zf = zipfile.ZipFile(z)
    f = {re.sub(r"^.*?-", "", n).rsplit(".", 1)[0]: zf.read(n).decode() for n in zf.namelist()}
    cu = []                                                     # (層, 種類, 形)
    for s in ("F_Cu", "B_Cu"):
        g = GerberFile.from_string(f[s])
        assert all(o.polarity_dark for o in g.objects)
        cu += [(s, type(o).__name__, shape(o)) for o in g.objects]
    tree = STRtree([c[2] for c in cu]); up = list(range(len(cu)))

    def root(i):
        while up[i] != i: up[i] = up[up[i]]; i = up[i]
        return i
    for i, c in enumerate(cu):
        for j in tree.query(c[2], "intersects"):
            if j > i and cu[j][0] == c[0]: up[root(i)] = root(int(j))
    holes, bad = [], []
    for d, x, y, _ in drill(f["PTH"]):
        on = [int(j) for j in tree.query(Point(x, y), "intersects")]
        if {cu[j][0] for j in on} != {"F_Cu", "B_Cu"}: bad.append(f"穴 ({x}, {-y}) に両面の銅が無い")
        for j in on[1:]: up[root(on[0])] = root(j)
        holes.append((d, x, y, on))
    # 基板のデータの端子と比べる
    net, comp = defaultdict(set), defaultdict(set); n = 0; j1 = []
    for fp in kpcb.footprints(kpcb.load(pcb)):
        for q in fp["pads"]:
            if not q["num"]: continue
            h = [k for k in holes if abs(k[1] - q["x"]) < .011 and abs(k[2] + q["y"]) < .011]
            assert len(h) == 1, (fp["ref"], q["num"], len(h))
            c = root(h[0][3][0]); name = q["net"] or f"{fp['ref']}.{q['num']}"
            net[name].add(c); comp[c].add(name); n += 1
            if fp["ref"] == "J1": j1.append(h[0])
    bad += [f"断線 {k}" for k, v in net.items() if len(v) > 1] + [f"短絡 {sorted(v)}" for v in comp.values() if len(v) > 1]
    loose = len({root(i) for i in range(len(cu))} - set(comp))
    # 距離（つながっていない相手だけ）
    def near(g, c, want=None, layer=None, lim=6.0):
        return min((g.distance(cu[j][2]) for j in tree.query(g, "dwithin", lim)
                    if (c is None or root(int(j)) != c) and (not want or cu[j][1] in want) and (not layer or cu[j][0] == layer)), default=9.0)
    gap = min(near(c[2], root(i), None, c[0], 1.0) for i, c in enumerate(cu))
    ring = land = hcu = area = 9.0
    for d, x, y, on in j1:
        p = Point(x, y); c = root(on[0])
        for j in on:
            if cu[j][1] == "Flash":
                ring = min(ring, cu[j][2].exterior.distance(p) - d / 2)
                land = min(land, near(cu[j][2], c, {"Line"}, cu[j][0])); area = min(area, near(cu[j][2], c, {"Region"}, cu[j][0]))
        hcu = min(hcu, near(p, c) - d / 2)
    x0, y0, x1, y1 = outline(f["Edge_Cuts"]); edge = box(x0, y0, x1, y1).exterior
    post = [(d, *(near(Point(x, y), None, {k}, None, 40) for k in ("Line", "Flash", "Region"))) for d, x, y, _ in drill(f["NPTH"])]
    e = {k: min(edge.distance(c[2]) for c in cu if c[1] == k) for k in ("Line", "Flash", "Region")}
    print(f"| {z.split('CCP8_')[-1].split('_2026')[0]} | {n}／{len(net)} | {'、'.join(bad) or 'なし'} | {loose} | {sorted({h[0] for h in j1})[0]:.2f} | {ring:.3f} | {land:.3f} | {area:.3f} | {hcu:.3f} | {gap:.3f} | "
          f"{len(post)} × {post[0][0]:.2f} | {'／'.join(f'{min(p[k] for p in post):.2f}' for k in (1, 2, 3))} | {e['Line']:.3f}／{e['Flash']:.2f}／{e['Region']:.2f} |")
    return not bad


if __name__ == "__main__":
    print("| 版 | 端子／信号 | 違い | 端子の無い銅 | J1 の穴 | 環 | ランド〜配線 | ランド〜面 | 穴〜銅 | 銅どうしの最小 | 支柱の穴 | 支柱の中心〜配線／ランド／面 | 端〜配線／ランド／面 |\n" + "|---" * 13 + "|")
    ok = [check(*sys.argv[i:i + 2]) for i in range(1, len(sys.argv), 2)]
    sys.exit(not all(ok))
