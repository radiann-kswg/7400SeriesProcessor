"""版 A のシルク試作用。リポジトリ直下から実行し、新規の .pretty にだけ出力する。"""
import argparse
import json
import re
from functools import lru_cache
from pathlib import Path

from fontTools.pens.pointInsidePen import PointInsidePen
from fontTools.ttLib import TTFont

FONT = Path("third_party/fonts/x8y12pxDenkiChip/fonts/ttf_no-bitmap/x8y12pxDenkiChip.ttf")


def make_library(dest):
    font = TTFont(FONT)
    glyphs, cmap = font.getGlyphSet(), font.getBestCmap()
    if font["head"].unitsPerEm != 1200 or font["hhea"].ascent != 1100:
        raise ValueError("でんきチップの 12 px 字枠を確認すること")

    @lru_cache(None)
    def glyph(ch):
        g = glyphs[cmap[ord(ch)]]
        width, rem = divmod(g.width, 100)
        if rem:
            raise ValueError(ch)
        # 上から 11 行が基線の上。各ドットの中心を判定し、同じ幅の連続行を束ねる。
        rects = []
        for y in range(12):
            pixels = []
            for x in range(width):
                pen = PointInsidePen(glyphs, (100 * x + 50, 1050 - 100 * y))
                g.draw(pen)
                pixels.append("1" if pen.getResult() else "0")
            for run in re.finditer("1+", "".join(pixels)):
                a, b = run.span()
                for r in rects:
                    if (r[0], r[2], r[3]) == (a, b, y):
                        r[3] += 1
                        break
                else:
                    rects.append([a, y, b, y + 1])
        return width, rects

    def emit(name, samples):
        # 原点は字枠の左上。裏に置く場合は KiCad 側で部品を反転する。
        lines = [f'(footprint "{name}" (version 20241228) (generator "ccp8_silk")',
                 '  (layer "F.Cu") (attr board_only exclude_from_pos_files exclude_from_bom)']
        for text, pitch, x, y in samples:
            for ch in text:
                width, rects = glyph(ch)
                for a, b, c, d in rects:
                    lines.append(
                        f'  (fp_rect (start {x+a*pitch:.3f} {y+b*pitch:.3f}) '
                        f'(end {x+c*pitch:.3f} {y+d*pitch:.3f}) '
                        '(stroke (width 0) (type default)) (fill yes) (layer "F.SilkS"))')
                x += width * pitch
        lines.append(")")
        (dest / (name + ".kicad_mod")).write_text("\n".join(lines) + "\n", encoding="utf-8")

    dest.mkdir(parents=True, exist_ok=False)
    emit("CPU_7400sCCP8", [("7400sCCP8", 0.20, 0, 0)])
    emit("Test_015_020_025", [("点灯", 0.15, 0, 0.6), ("点灯", 0.20, 5, 0.3),
                              ("点灯", 0.25, 11.5, 0)])
    devices = set()
    for path in sorted(Path("hw/cards").glob("*/card.json")):
        card = json.loads(path.read_text(encoding="utf-8"))
        if card["status"] != "reviewed":
            continue
        for item in card["components"]:
            part = item.get("part", "")
            if not part.startswith("74"):
                continue
            device = item["device"]
            if not re.fullmatch("[A-Za-z0-9_-]+", device):
                raise ValueError(device)
            print(card["card"], item["ref"], device)
            if device not in devices:
                emit("IC_" + device, [(device, 0.15, 0, 0)])
                devices.add(device)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="未作成の .pretty ディレクトリ")
    folder = parser.parse_args().output
    if folder.suffix != ".pretty":
        parser.error("出力先には .pretty を指定")
    make_library(folder)
