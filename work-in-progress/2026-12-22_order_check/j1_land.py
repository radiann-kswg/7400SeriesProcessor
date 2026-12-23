"""J1 のランドから、ほかの信号の銅までの間隔と、GND 面の変わり方を見る。python j1_land.py <基板.kicad_pcb>...

配線・ビア・パッド・塗りつぶし済みの面を、縁どうしの距離で測る（板の中の端も含む）。shapely が要る。寸法は mm。
"""
import math
from pathlib import Path
import re
import sys

from shapely import affinity
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

NUM = r"(-?[\d.]+)"


def blocks(t, kind, tabs=1):
    i = "\t" * tabs
    return re.findall(rf"\n{i}\({kind}\b.*?\n{i}\)", t, re.S)


def one(b, pat):
    m = re.search(pat, b)
    return m and m.groups()


def net(b):
    return (one(b, r'\(net (?:\d+ )?"([^"]*)"\)') or one(b, r"\(net (\d+)\)") or (None,))[0]


def load(path):
    """[(種類, 名前, net, 層, 形, 穴の形)] と、面の名前ごとの塗った形"""
    t = Path(path).read_text("utf8")
    names = dict(re.findall(r'\n\t\(net (\d+) "([^"]*)"\)', t))
    out, zones = [], {}
    fix = lambda n: names.get(n, n)
    for b in blocks(t, "segment"):
        s, e = [tuple(map(float, one(b, rf"\({k} {NUM} {NUM}\)"))) for k in ("start", "end")]
        out.append(("配線", "", fix(net(b)), one(b, r'\(layer "([^"]+)"\)'), LineString([s, e]).buffer(float(one(b, rf"\(width {NUM}\)")[0]) / 2, 64), None))
    assert not blocks(t, "arc")
    for b in blocks(t, "via"):
        p = Point(*map(float, one(b, rf"\(at {NUM} {NUM}\)")))
        out.append(("ビア", "", fix(net(b)), ("F.Cu", "B.Cu"), p.buffer(float(one(b, rf"\(size {NUM}\)")[0]) / 2, 64), p.buffer(float(one(b, rf"\(drill {NUM}\)")[0]) / 2, 64)))
    for f in blocks(t, "footprint"):
        ref = one(f, r'"Reference" "([^"]*)"')[0]
        x, y, rot = one(f, rf"\n\t\t\(at {NUM} {NUM}(?: {NUM})?\)")
        x, y, a = float(x), float(y), math.radians(float(rot or 0))
        for p in blocks(f, "pad", 2):
            num, kind, shape = one(p, r'\(pad "([^"]*)" (\w+) (\w+)')
            px, py, pr = one(p, rf"\(at {NUM} {NUM}(?: {NUM})?\)")
            px, py = float(px), float(py)
            c = (x + px * math.cos(a) + py * math.sin(a), y - px * math.sin(a) + py * math.cos(a))
            w, h = map(float, one(p, rf"\(size {NUM} {NUM}\)"))
            d = float((one(p, rf"\(drill {NUM}") or (0,))[0])
            if kind == "np_thru_hole":
                continue
            if shape == "circle":
                g = Point(c).buffer(w / 2, 64)
            else:                                   # 台形などは外側の四角で見る（近い側）
                g = affinity.rotate(box(c[0] - w / 2, c[1] - h / 2, c[0] + w / 2, c[1] + h / 2), -float(pr or 0), origin=c)
                rr = (0.5,) if shape == "oval" else one(p, rf"\(roundrect_rratio {NUM}\)")
                if rr:
                    r = float(rr[0]) * min(w, h) * 0.9999
                    g = g.buffer(-r).buffer(r, 64)
            out.append(("パッド", f"{ref}.{num}", fix(net(p)), ("F.Cu", "B.Cu"), g, Point(c).buffer(d / 2, 64)))
    for z in blocks(t, "zone"):
        for f in blocks(z, "filled_polygon", 2):
            lay = one(f, r'\(layer "([^"]+)"\)')[0]
            g = Polygon([tuple(map(float, q)) for q in re.findall(rf"\(xy {NUM} {NUM}\)", f)]).buffer(0)
            zones.setdefault((fix(net(z)) or one(z, r'\(net_name "([^"]*)"\)')[0], lay), []).append(g)
    zones = {k: unary_union(v) for k, v in zones.items()}
    out += [("面", "", n, (l,), g, None) for (n, l), g in zones.items()]
    return out, zones


if __name__ == "__main__":
    for path in sys.argv[1:]:
        items, zones = load(path)
        j1 = [i for i in items if i[1].startswith("J1.")]
        assert j1 and all(i[2] for i in j1)
        best, hole = {}, {}
        for _, name, n, _, g, h in j1:
            for k, other, m, lays, q, _ in items:
                if m == n:
                    continue
                for store, s in ((best, g), (hole, h)):
                    d = s.distance(q)
                    if d < store.get(k, (9,))[0]:
                        store[k] = (d, f"{name}–{other or m}")
        land = 2 * j1[1][4].exterior.distance(j1[1][4].centroid)
        print(f"{Path(path).parent.parent.name}/{Path(path).stem} J1 {len(j1)} 個 ランド {land:.2f}")
        print("  ランドの縁から: " + "、".join(f"{k} {v[0]:.3f}（{v[1]}）" for k, v in best.items()))
        print("  穴の縁から: " + "、".join(f"{k} {v[0]:.3f}" for k, v in hole.items()))
        print("  面: " + "、".join(f"{n} {l} {g.area:.2f} mm²・{len(getattr(g, 'geoms', [g]))} 片" for (n, l), g in sorted(zones.items())))
