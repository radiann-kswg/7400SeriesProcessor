"""前の版と今の版の製造用 ZIP を重ね、銅と穴の変わった所を SVG に描き、範囲を数える。

使い方: python rev_diff.py <出力先> <前の ZIP> <今の ZIP> [<前の ZIP> <今の ZIP> ...]
必要なもの: gerbonara、shapely 2。KiCad は使わない。
灰 = 同じ銅、緑 = 増えた銅、赤 = 消えた銅、黒い丸 = 今の穴。表も裏も、表から見た向き。0.01 mm より細い違いは出力の丸めとして除く。
"""
import os, re, sys, zipfile

from gerbonara import GerberFile
from shapely import unary_union

from gerber_net import shape
from gerber_view import drill, outline

TOL = 0.005


def read(z):
    zf = zipfile.ZipFile(z)
    f = {re.sub(r"^.*?-", "", n).rsplit(".", 1)[0]: zf.read(n).decode() for n in zf.namelist()}
    cu = {s: unary_union([shape(o) for o in GerberFile.from_string(f[s]).objects]) for s in ("F_Cu", "B_Cu")}
    return cu, outline(f["Edge_Cuts"]), drill(f["PTH"]) + drill(f["NPTH"])


def path(g, y1, x0):
    out = []
    for p in getattr(g, "geoms", [g]):
        if p.geom_type == "Polygon":
            out += ["M" + "L".join(f"{x - x0:.3f} {y1 - y:.3f}" for x, y in r.coords) + "Z" for r in (p.exterior, *p.interiors)]
    return "".join(out)


def main(dst, zips):
    os.makedirs(dst, exist_ok=True)
    for a, b in zip(zips[::2], zips[1::2]):
        name = re.search(r"7400sCCP8_(.+?_[Pv][0-9.]+)_", os.path.basename(b))[1]
        (ca, ea, ha), (cb, eb, hb) = read(a), read(b)
        assert ea == eb, "外形が違う"
        x0, y0, x1, y1 = eb
        key = lambda h: (round(h[1] - x0, 3), round(y1 - h[2], 3), h[3])
        A, B = {key(h): h[0] for h in ha}, {key(h): h[0] for h in hb}
        size = sorted({(A[k], B[k]) for k in A.keys() & B.keys() if A[k] != B[k]})
        print(name, "穴", len(A), "→", len(B), " 径が変わった", {s: sum((A[k], B[k]) == s for k in A.keys() & B.keys()) for s in size},
              " 位置が変わった", sorted(B.keys() - A.keys()))
        for s in ("F_Cu", "B_Cu"):
            new, old = (p.difference(q).buffer(-TOL).buffer(TOL) for p, q in ((cb[s], ca[s]), (ca[s], cb[s])))
            both = unary_union([new, old]); box = both.bounds
            print("  ", s, f"増えた {new.area:.2f} 消えた {old.area:.2f} mm²  範囲 左上から x {box[0] - x0:.1f}〜{box[2] - x0:.1f}  y {y1 - box[3]:.1f}〜{y1 - box[1]:.1f} mm")
            v = (0, max(0, y1 - box[3] - 1.5), x1 - x0, min(y1 - y0, y1 - box[1] + 1.5)); h = v[3] - v[1]
            c = "".join(f'<circle cx="{x}" cy="{y}" r="{d / 2}"/>' for (x, y, _), d in B.items())
            svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{v[2]}mm" height="{h}mm" viewBox="0 {v[1]} {v[2]} {h}"><rect y="{v[1]}" width="{v[2]}" height="{h}" fill="#fff"/>'
                   f'<path d="{path(cb[s].intersection(ca[s]), y1, x0)}" fill="#c9c9c9" fill-rule="evenodd"/><path d="{path(old, y1, x0)}" fill="#d3261f" fill-rule="evenodd"/>'
                   f'<path d="{path(new, y1, x0)}" fill="#12853f" fill-rule="evenodd"/><g fill="#fff" stroke="#000" stroke-width=".06">{c}</g></svg>')
            open(f"{dst}/{name}_{s}_diff.svg", "w").write(svg)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:])
