"""製造用 ZIP の印字と穴の間を測り、0.10 mm より近い所を並べる。

使い方: python silk_hole.py <ZIP>...
必要なもの: gerbonara、cairosvg、Pillow、numpy
"""
import io, os, re, sys, zipfile

import cairosvg
import numpy as np
from gerbonara import GerberFile, MM
from PIL import Image

from gerber_view import drill, outline

PX = 60            # 1 mm あたりの画素数
Image.MAX_IMAGE_PIXELS = None
for z in sys.argv[1:]:
    zf = zipfile.ZipFile(z)
    f = {re.sub(r"^.*?-", "", n).rsplit(".", 1)[0]: zf.read(n).decode() for n in zf.namelist()}
    x0, y0, x1, y1 = outline(f["Edge_Cuts"])
    w, h = round((x1 - x0) * PX), round((y1 - y0) * PX)
    print(os.path.basename(z))
    for side in "FB":
        svg = str(GerberFile.from_string(f[side + "_Silkscreen"]).to_svg(force_bounds=((x0, y0), (x1, y1)), arg_unit=MM, svg_unit=MM, fg="black", bg="white"))
        png = cairosvg.svg2png(bytestring=svg.encode(), output_width=w, output_height=h, background_color="white")
        ink = np.asarray(Image.open(io.BytesIO(png)).convert("L")) < 128
        for d, x, y, _ in drill(f["PTH"]) + drill(f["NPTH"]):
            cx, cy, r = (x - x0) * PX, (y1 - y) * PX, int((d / 2 + 0.4) * PX)
            ya, xa = max(0, int(cy) - r), max(0, int(cx) - r)
            ys, xs = np.nonzero(ink[ya:int(cy) + r + 1, xa:int(cx) + r + 1])
            if len(ys) and (g := np.hypot(xs + xa - cx, ys + ya - cy).min() / PX - d / 2) < 0.10:
                print(f"  {'表' if side == 'F' else '裏'} 穴 {d:.2f} ({x - x0:.2f}, {y1 - y:.2f}) " + ("重なる" if g <= 0 else f"間隔 {g:.3f} mm"))
