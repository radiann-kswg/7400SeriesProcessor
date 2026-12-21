"""シルク用のドット書体の輪郭から、文字ごとのドットの並びを JSON に出す（fontTools が要る）。
python3 gen_glyphs.py <fonts_dir> <out.json> [足す和文]
  <fonts_dir> は third_party/fonts（サブモジュール x8y12pxDenkiChip と DotGothic16。どちらも SIL OFL 1.1）。
出力は Git に入れない（書体から作り直せる。書体そのものはサブモジュールにある）。
各書体のドットの中心で輪郭の内外を判定し、行ごとに '#'・'.' の文字列にする。
  denki: でんきチップ。1 px = 100 単位、12 行（上端 1100）。送り幅は字ごとに違う。
  dotg : DotGothic16。1 px = 62.5 単位、16 行（上端 910）、列の中心は 62.5 の倍数。
         輪郭はドットごとに離れた四角なので、シルクではすき間のないドットにつなぐ。"""
import sys, os, json
from fontTools.ttLib import TTFont
from fontTools.pens.recordingPen import RecordingPen
FONTS = {
    "denki": dict(path="x8y12pxDenkiChip/fonts/ttf_no-bitmap/x8y12pxDenkiChip.ttf", unit=100.0, x0=50.0, top=1100.0, rows=12),
    "dotg": dict(path="DotGothic16/fonts/ttf/DotGothic16-Regular.ttf", unit=62.5, x0=0.0, top=910.0, rows=16),
}
def winding(contours, x, y):
    w = 0
    for c in contours:
        for (x1, y1), (x2, y2) in zip(c, c[1:] + c[:1]):
            if (y1 <= y) != (y2 <= y):
                if x1 + (y - y1) * (x2 - x1) / (y2 - y1) > x: w += 1 if y2 > y1 else -1
    return w
def build(fonts_dir, key, chars):
    p = FONTS[key]
    path = os.path.join(fonts_dir, p["path"])
    if not os.path.exists(path): path = os.path.join(fonts_dir, os.path.basename(p["path"]))
    f = TTFont(path); cm = f.getBestCmap(); gs = f.getGlyphSet()
    glyphs = {}
    for ch in chars:
        g = cm.get(ord(ch))
        if g is None: raise SystemExit(f"{key}: {ch!r} が無い")
        pen = RecordingPen(); gs[g].draw(pen)
        contours, cur = [], None
        for op, args in pen.value:
            if op == "moveTo": cur = [args[0]]
            elif op == "lineTo": cur.append(args[0])
            elif op in ("closePath", "endPath"):
                if cur: contours.append(cur); cur = None
            else: raise SystemExit(f"{key} {ch!r}: 曲線 {op}")
        ncol = round(f['hmtx'][g][0] / p["unit"])
        rows = []
        for r in range(p["rows"]):
            y = p["top"] - p["unit"] * (r + 0.5)
            rows.append("".join("#" if winding(contours, p["x0"] + p["unit"] * c, y) else "." for c in range(ncol)))
        ink = sum(row.count("#") for row in rows)
        area = 0.0  # 輪郭の面積とドット数が合うか（取りこぼしの検査）
        for c in contours:
            area += sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(c, c[1:] + c[:1])) / 2
        glyphs[ch] = {"adv": ncol, "rows": rows, "ink": ink, "area_px": round(abs(area) / p["unit"] ** 2, 2)}
    return {"name": f['name'].getDebugName(1), "version": f['name'].getDebugName(5), "license": "SIL OFL 1.1", "rows": p["rows"], "glyphs": glyphs}
if __name__ == "__main__":
    fonts_dir, out = sys.argv[1:3]
    extra = sys.argv[3] if len(sys.argv) > 3 else ""
    chars = [chr(c) for c in range(0x20, 0x7f)] + sorted(set(extra))
    d = {k: build(fonts_dir, k, chars) for k in FONTS}
    json.dump(d, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    for k, v in d.items(): print(k, v["name"], v["version"], len(v["glyphs"]), "glyphs")
