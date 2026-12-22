"""製造用 ZIP（Gerber・Excellon）を KiCad を使わずに読み、外形・穴・文字の位置を数え、各面の画像を描く。

使い方: python gerber_view.py <出力先> <ZIP>...
必要なもの: gerbonara、cairosvg、Pillow、numpy
"""
import collections, io, json, os, re, sys, tempfile, zipfile

import cairosvg
import numpy as np
from gerbonara import GerberFile, MM
from PIL import Image

PX = 24            # 1 mm あたりの画素数
Image.MAX_IMAGE_PIXELS = None


def drill(text):
    """Excellon を (径, x, y, めっき) の並びにする。長穴があれば止める。"""
    plated = "FileFunction,Plated" in text
    assert plated or "FileFunction,NonPlated" in text
    assert "METRIC" in text and "G85" not in text and "M15" not in text
    dia, cur, out = {}, None, []
    for ln in text.splitlines():
        if m := re.fullmatch(r"T(\d+)C([\d.]+)", ln): dia[m[1]] = float(m[2])
        elif m := re.fullmatch(r"T(\d+)", ln): cur = dia.get(m[1])
        elif m := re.fullmatch(r"X(-?[\d.]+)Y(-?[\d.]+)", ln): out.append((cur, float(m[1]), float(m[2]), plated))
    return out


def outline(text):
    """外形線の座標。直線 4 本の閉じた長方形でなければ止める。"""
    k = 10 ** int(re.search(r"%FSLAX\d(\d)Y\d\d\*%", text)[1])
    assert "%MOMM*%" in text and "G02" not in text and "G03" not in text
    segs, pos = [], None
    for m in re.finditer(r"X(-?\d+)Y(-?\d+)D0([12])\*", text):
        p = (int(m[1]) / k, int(m[2]) / k)
        if m[3] == "1": segs.append((pos, p))
        pos = p
    ends = collections.Counter(p for s in segs for p in s)
    assert len(segs) == 4 and set(ends.values()) == {2}, segs
    xs, ys = [p[0] for p in ends], [p[1] for p in ends]
    assert len(set(xs)) == 2 and len(set(ys)) == 2
    return min(xs), min(ys), max(xs), max(ys)


def main(dst, zips):
    os.makedirs(dst, exist_ok=True)
    report = {}
    for z in zips:
        zf = zipfile.ZipFile(z)
        name = re.search(r"7400sCCP8_(.+?_[Pv][0-9.]+)_", os.path.basename(z))[1]
        f = {re.sub(r"^.*?-", "", n).rsplit(".", 1)[0]: zf.read(n).decode() for n in zf.namelist()}
        assert set(f) == {"F_Cu", "B_Cu", "F_Mask", "B_Mask", "F_Silkscreen", "B_Silkscreen", "Edge_Cuts", "PTH", "NPTH", "job"}, set(f)
        x0, y0, x1, y1 = outline(f["Edge_Cuts"])
        w, h = round((x1 - x0) * PX), round((y1 - y0) * PX)
        holes = drill(f["PTH"]) + drill(f["NPTH"])

        def raster(layer):
            g = GerberFile.from_string(f[layer])
            svg = str(g.to_svg(force_bounds=((x0, y0), (x1, y1)), arg_unit=MM, svg_unit=MM, fg="black", bg="white"))
            png = cairosvg.svg2png(bytestring=svg.encode(), output_width=w, output_height=h, background_color="white")
            return 1 - np.asarray(Image.open(io.BytesIO(png)).convert("L"), float) / 255

        yy, xx = np.mgrid[0:h, 0:w]
        bore = np.zeros((h, w), bool)
        for d, x, y, _ in holes:
            cx, cy, r = (x - x0) * PX, (y1 - y) * PX, d / 2 * PX
            a, b, c, e = int(cy - r) - 1, int(cy + r) + 2, int(cx - r) - 1, int(cx + r) + 2
            bore[a:b, c:e] |= (xx[a:b, c:e] - cx) ** 2 + (yy[a:b, c:e] - cy) ** 2 <= r * r
        L = {k: raster(k) for k in f if k not in ("PTH", "NPTH", "job", "Edge_Cuts")}
        rgb = lambda *c: np.array(c, float)
        for side in "FB":
            cu, mk, sk = L[side + "_Cu"][..., None], L[side + "_Mask"][..., None], L[side + "_Silkscreen"][..., None]
            im = rgb(12, 74, 44) * (1 - cu) + rgb(24, 112, 66) * cu                       # レジストの下
            im = im * (1 - mk) + (rgb(201, 190, 150) * (1 - cu) + rgb(222, 184, 82) * cu) * mk   # レジストの開口
            im = im * (1 - sk) + rgb(250, 250, 246) * sk
            im[bore] = (255, 255, 255)
            img = Image.fromarray(im.clip(0, 255).astype("uint8"))
            if side == "B": img = img.transpose(Image.Transpose.FLIP_LEFT_RIGHT)              # 裏から見た向き
            img.save(f"{dst}/{name}_{'top' if side == 'F' else 'bottom'}.png", optimize=True)
        cnt = collections.Counter((d, "めっき" if p else "めっきなし") for d, _, _, p in holes)
        silk_on_open = float((L["F_Silkscreen"] * L["F_Mask"] > .5).sum()) / PX ** 2
        silk_out = 0
        report[name] = dict(外形=[round(x1 - x0, 3), round(y1 - y0, 3)], 穴={f"{d:.2f} {p}": n for (d, p), n in sorted(cnt.items())},
                            穴の合計=len(holes), 重なる穴=len(holes) - len({h[1:3] for h in holes}),
                            レジスト開口に掛かる表の印字_mm2=round(silk_on_open, 3),
                            裏の印字の開口への掛かり_mm2=round(float((L["B_Silkscreen"] * L["B_Mask"] > .5).sum()) / PX ** 2, 3))
        print(name, json.dumps(report[name], ensure_ascii=False))
    json.dump(report, open(f"{dst}/report.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:])
