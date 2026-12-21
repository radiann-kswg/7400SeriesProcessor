"""ピクセル書体のドットをシルクの塗りつぶしポリゴンとして置く（KiCad の python.exe で読み込む）。
ドットの並びは gen_glyphs.py が TTF から作る silk_glyphs.json（Git に入れない。書体はサブモジュールの OFL 1.1）。
font は "denki"（でんきチップ、12 px）か "dotg"（DotGothic16、16 px）。1 px の大きさ（mm）を指定する。"""
import json, os
import pcbnew

MM = pcbnew.FromMM
_G = None
def _fonts():
    global _G
    if _G is None:
        _G = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "silk_glyphs.json"), encoding="utf-8"))
    return _G

def rows(font="denki"):
    """文字の高さ（px）。"""
    return _fonts()[font]["rows"]

def width_px(s, font="denki"):
    g = _fonts()[font]["glyphs"]
    return sum(g[c]["adv"] for c in s)

def add(board, s, x, y, mmpx, layer=pcbnew.F_SilkS, align="left", font="denki"):
    """x・y は文字の枠の左上（mm、KiCad の座標）。align が right なら x は右端、center なら中央。戻り値は幅（mm）。"""
    gl = _fonts()[font]["glyphs"]
    w = width_px(s, font) * mmpx
    if align == "right": x -= w
    elif align == "center": x -= w / 2
    poly = pcbnew.SHAPE_POLY_SET()
    px = 0
    for ch in s:
        g = gl[ch]
        for r, row in enumerate(g["rows"]):
            c = 0
            while c < len(row):
                if row[c] != "#":
                    c += 1; continue
                c2 = c
                while c2 < len(row) and row[c2] == "#": c2 += 1
                x0, x1 = x + (px + c) * mmpx, x + (px + c2) * mmpx
                y0, y1 = y + r * mmpx, y + (r + 1) * mmpx
                poly.NewOutline()
                for qx, qy in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
                    poly.Append(MM(qx), MM(qy))
                c = c2
        px += g["adv"]
    try: poly.Simplify()
    except TypeError: poly.Simplify(pcbnew.SHAPE_POLY_SET.PM_FAST)
    try: poly.Fracture()
    except TypeError: poly.Fracture(pcbnew.SHAPE_POLY_SET.PM_FAST)
    # 保存される gr_poly は輪郭 1 つだけなので、離れた輪郭ごとに図形を分ける（穴は Fracture で輪郭に含めてある）
    n = poly.OutlineCount()
    for i in range(n):
        sub = pcbnew.SHAPE_POLY_SET(); sub.AddOutline(poly.Outline(i))
        sh = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_POLY)
        sh.SetLayer(layer); sh.SetPolyShape(sub); sh.SetFilled(True); sh.SetWidth(0)
        board.Add(sh)
    return w
