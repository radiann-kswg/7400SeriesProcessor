"""母板の比較用の写しに、表と裏の印字を入れる（KiCad 10 の python.exe で動かす）。

python.exe main_silk.py L <元.kicad_pcb> <先.kicad_pcb> "PCB P0 2026-12-22"      （右の母板は R）

銅・穴・外形・部品には触らない。書体と大きさは D83、名前・ロゴ・QR は D85。
カードの名前は、カードを差しても隠れない手前のすき間に置き、三角で差し込み口の側を指す。
印字がほかの物に 0.15 mm より近いときは書かずに止まる。ビアはレジストで覆ってあるので、穴に掛かる数だけを出す。
"""
import os
import sys

import pcbnew

import swap_label as sl
from bridge_silk import BACK, FRONT, MM, add_logo

HERE = os.path.dirname(os.path.abspath(__file__))
PLATE = os.path.join(HERE, "..", "..", "hw", "cards", "main", "silk", "CCP8.pretty")
WARN = "電源を切ってから抜き差し"
# names: (文字, 三角の向き, 左, 上)。one: 1 番印の、1 番の穴からのずれ（表、裏）。back: 裏の部品番号のずれ
SLOT = ((0, 2.7), (-2.6, 0), (-3.4, -2.54))
BOARDS = {
    "L": dict(title=("7400sCCP8 MAIN L", "左の母板", 6.0, 5.0), logo=(60.0, 5.0), plate=None,
              names=[("MUL", "u", 6.0, 69.8), ("ACC", "u", 6.0, 122.8), ("ALU8", "u", 6.0, 189.3), ("RAM", "u", 91.0, 63.8),
                     ("BSEL", "u", 91.0, 118.8), ("RSEL", "u", 93.0, 189.3), ("EXT I/O", "l", 104.5, 204.6), ("BRIDGE", "u", 111.0, 13.6)],
              pins={"J1": SLOT, "J2": SLOT, "J3": SLOT, "J4": SLOT, "J5": SLOT, "J6": SLOT, "J20": SLOT,
                    "J11": ((2.6, 0), (2.6, 0), (3.4, 2.54)), "J21": (None, (-2.8, 0), (-3.6, 2.4))}),
    "R": dict(title=("7400sCCP8 MAIN R", "右の母板", 132.5, 1.2), logo=None, plate=(126.0, 172.0),
              names=[("PMEM", "u", 6.0, 157.8), ("PC", "u", 6.0, 205.8), ("CTRL", "u", 159.5, 100.8), ("CLK", "u", 154.0, 205.8),
                     ("LOADER", "r", 268.4, 117.0), ("PANEL", "d", 113.0, 188.5), ("BRIDGE", "u", 11.0, 13.6)],
              pins={"J7": SLOT, "J8": SLOT, "J9": SLOT, "J10": SLOT, "J20": SLOT, "J13": ((2.6, 0), (2.6, 0), (3.4, 2.54)),
                    "J12": ((0, -2.6), (0, -2.6), (3.1, -2.6)), "J21": (None, (-2.8, 0), (-3.6, 2.4))}),
}
ARROW = {"u": ((0, 1.7), (0.9, 0.2), (1.8, 1.7)), "d": ((0, 0.4), (1.8, 0.4), (0.9, 1.9)),
         "l": ((0, 1.0), (1.5, 0.1), (1.5, 1.9)), "r": ((1.5, 1.0), (0, 0.1), (0, 1.9))}


def back_check(board, texts):
    """裏の文字と、穴の銅・ほかの裏の文字・ビアの穴の間隔を見る。"""
    bad = []
    for i, t in enumerate(texts):
        eff = t.GetEffectiveShape(BACK)
        obs = [(f"{f.GetReference()}.{p.GetNumber()}", p.GetEffectiveShape(pcbnew.B_Cu)) for f in board.GetFootprints() for p in f.Pads()]
        obs += [(f"裏の {u.GetText()}", u.GetEffectiveShape(BACK)) for j, u in enumerate(texts) if j != i]
        bad += [f"裏の {t.GetText()} と {n}" for n, o in obs if eff.Collide(o, MM(sl.GAP))]
    return bad


def main(side, src, dst, rev):
    if os.path.exists(dst):
        raise SystemExit(f"先のファイルがすでにある。上書きしない: {dst}")
    cfg = BOARDS[side]
    board = pcbnew.LoadBoard(src)
    box = board.GetBoardEdgesBoundingBox()
    ox, oy = pcbnew.ToMM(box.GetLeft()) + 0.05, pcbnew.ToMM(box.GetTop()) + 0.05      # 外形線の幅 0.1 mm の半分
    groups, back = {}, []

    def dots(text, x, y, px, font):
        return sl.render(board, text, ox + x, oy + y, px, font)

    def label(text, x, y, layer):
        t = pcbnew.PCB_TEXT(board)
        t.SetText(text)
        t.SetLayer(layer)
        t.SetMirrored(layer == BACK)
        t.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
        t.SetTextSize(pcbnew.VECTOR2I(MM(1.0), MM(1.0)))
        t.SetTextThickness(MM(0.15))
        board.Add(t)
        return t

    def arrow(kind, x, y):
        poly = pcbnew.SHAPE_POLY_SET()
        poly.NewOutline()
        for px, py in ARROW[kind]:
            poly.Append(MM(ox + x + px), MM(oy + y + py))
        s = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_POLY)
        s.SetLayer(FRONT)
        s.SetPolyShape(poly)
        s.SetFilled(True)
        s.SetWidth(0)
        board.Add(s)
        return s

    name, where, x, y = cfg["title"]
    groups["名前"] = dots(name, x, y, sl.IC_PX, "denki")
    groups["版の行"] = dots("J1 rev A/" + rev, x, y + 3.1, sl.REV_PX, "dotg")
    groups["左右"] = dots(where, x, y + 7.8 if side == "L" else y + 6.2, 0.20, "dotg")
    groups["注意"] = dots(WARN, x + 15.2, y + 7.8 if side == "L" else y + 6.2, 0.20, "dotg")
    for text, kind, x, y in cfg["names"]:
        groups[text] = [arrow(kind, x, y)] + dots(text, x + 2.5, y, sl.IC_PX, "denki")
    for ref, (front, rear, num) in cfg["pins"].items():
        p = board.FindFootprintByReference(ref).FindPadByNumber("1").GetPosition()
        px, py = pcbnew.ToMM(p.x), pcbnew.ToMM(p.y)
        if front:
            groups[ref + " の 1"] = [label("1", px + front[0], py + front[1], FRONT)]
        back += [label("1", px + rear[0], py + rear[1], BACK), label(ref, px + num[0], py + num[1], BACK)]
    if cfg["logo"]:
        groups["ロゴ"] = add_logo(board, ox + cfg["logo"][0], oy + cfg["logo"][1])
    if cfg["plate"]:
        fp = pcbnew.FootprintLoad(PLATE, "CCP8_Identity")
        fp.SetPosition(pcbnew.VECTOR2I(MM(ox + cfg["plate"][0]), MM(oy + cfg["plate"][1])))
        fp.SetReference("ID1")
        fp.Reference().SetVisible(False)
        board.Add(fp)
        groups["名札"] = [g for g in fp.GraphicalItems() if g.GetLayer() == FRONT]
    bad = back_check(board, back)
    for key, items in groups.items():
        bad += [f"{key} と {n}" for n in sl.check(board, items, {s.m_Uuid.AsString() for s in items})]
        n, near = sl.on_vias(board, items)
        if n:
            print(f"  {key}: ビアの穴の縁から {sl.HOLE_GAP} mm 未満が {n} か所（最小 {near:.3f} mm）")
    if bad:
        raise SystemExit("NG 書き出さない\n  " + "\n  ".join(bad))
    pcbnew.SaveBoard(dst, board)
    print("書き出し", dst, "表", len(groups), "組、裏", len(back), "個")


if __name__ == "__main__":
    main(*sys.argv[1:5])
