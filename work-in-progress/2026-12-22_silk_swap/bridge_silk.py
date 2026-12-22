"""ブリッジ基板の比較用の写しに、表と裏の印字を入れる（KiCad 10 の python.exe で動かす）。

python.exe bridge_silk.py <元.kicad_pcb> <先.kicad_pcb> "PCB P0 2026-12-22"

銅・穴・外形には触らない。書体と大きさは D83、名前とロゴは D85。部品が未決なので型番は入れない（D84 の対象の IC も無い）。
印字がほかの物に 0.15 mm より近いときは書かずに止まる。先のファイルがすでにあるときも止まる。
silk_text.py・silk_glyphs.json・logo.py は swap_label.py と同じ場所を使う。和文は gen_glyphs.py の 3 つ目の引数で足しておく。
"""
import os
import sys

import pcbnew

import swap_label as sl
import logo

MM = pcbnew.FromMM
FRONT, BACK = pcbnew.F_SilkS, pcbnew.B_SilkS


def main(src, dst, rev):
    if os.path.exists(dst):
        raise SystemExit(f"先のファイルがすでにある。上書きしない: {dst}")
    board = pcbnew.LoadBoard(src)
    box = board.GetBoardEdgesBoundingBox()
    ox, oy = pcbnew.ToMM(box.GetLeft()) + 0.05, pcbnew.ToMM(box.GetTop()) + 0.05      # 外形線の幅 0.1 mm の半分
    new = []

    def dots(text, x, y, px, font, align="left"):
        new.extend(sl.render(board, text, ox + x, oy + y, px, font, align))

    def label(text, x, y, layer=FRONT):
        t = pcbnew.PCB_TEXT(board)
        t.SetText(text)
        t.SetLayer(layer)
        t.SetMirrored(layer == BACK)
        t.SetPosition(pcbnew.VECTOR2I(MM(ox + x), MM(oy + y)))
        t.SetTextSize(pcbnew.VECTOR2I(MM(1.0), MM(1.0)))
        t.SetTextThickness(MM(0.15))
        board.Add(t)
        if layer == FRONT:
            new.append(t)

    dots("7400sCCP8 BRIDGE", 13.0, 0.9, 0.20, "denki")
    dots(rev, 13.0, 3.7, 0.15, "dotg")
    dots("左の母板へ", 13.0, 12.6, 0.20, "dotg")
    dots("電源を切ってから抜き差し", 40.0, 12.6, 0.20, "dotg")
    dots("右の母板へ", 185.0, 12.6, 0.20, "dotg", "right")
    for ref, x in (("JL1", 13.0), ("JR1", 111.34)):
        for layer in (FRONT, BACK):
            label("1", x - 1.7, 7.98, layer)                  # 1 番印。角のパッドの左
            label(ref, x + 73.66 + 2.6, 9.25, layer)          # 最終列の右。部品は裏に付けるので裏にも入れる
    for ref in ("H1", "H2", "H3"):
        board.FindFootprintByReference(ref).Reference().SetVisible(True)
        new.append(board.FindFootprintByReference(ref).Reference())
    h, x, y = 10.0, 99.8, 4.25                                # D85: 高さ 10 mm
    before = {d.m_Uuid.AsString() for d in board.GetDrawings()}
    for pts in logo.paths():
        poly = pcbnew.SHAPE_POLY_SET()
        poly.NewOutline()
        for px, py in pts:
            poly.Append(MM(ox + x + px * h / logo.VB_H), MM(oy + y + py * h / logo.VB_H))
        s = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_POLY)
        s.SetLayer(FRONT)
        s.SetPolyShape(poly)
        s.SetFilled(True)
        s.SetWidth(0)
        board.Add(s)
    mark = [d for d in board.GetDrawings() if d.m_Uuid.AsString() not in before]
    near = []
    ids = {s.m_Uuid.AsString() for s in new}
    for group in [[s] for s in new if s.GetClass() != "PCB_SHAPE"] + [[s for s in new if s.GetClass() == "PCB_SHAPE"], mark]:
        near += sl.check(board, group, {s.m_Uuid.AsString() for s in group})
    print(len(ids), "個の印字とロゴ", len(mark), "図形", "OK" if not near else "NG " + " / ".join(sorted(set(near))))
    if near:
        raise SystemExit("印字がほかの物に近い。書き出さない")
    pcbnew.SaveBoard(dst, board)
    print("書き出し", dst)


if __name__ == "__main__":
    main(*sys.argv[1:4])
