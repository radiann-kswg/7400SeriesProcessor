"""メーカーロゴを置き、GND 面を両面に張り、DRC 規則を置いて保存する。python.exe final_board.py <in.kicad_pcb> <out.kicad_pcb>"""
import sys, os, shutil
import pcbnew
src, out = sys.argv[1:3]
LOGO_H = 10.0  # ロゴの高さ（mm）。原寸 20.25 mm の約半分
board = pcbnew.LoadBoard(src)
ds = board.GetDesignSettings()
ds.m_CopperEdgeClearance = pcbnew.FromMM(0.5)
# JLCPCB standard silk: text height >= 1.0 mm, stroke >= 0.15 mm
for d in board.GetDrawings():
    if d.GetClass() == 'PCB_TEXT' and d.GetLayer() in (pcbnew.F_SilkS, pcbnew.B_SilkS):
        if d.GetTextHeight() < pcbnew.FromMM(1.0):
            d.SetTextSize(pcbnew.VECTOR2I(pcbnew.FromMM(1.0), pcbnew.FromMM(1.0)))
        if d.GetTextThickness() < pcbnew.FromMM(0.15):
            d.SetTextThickness(pcbnew.FromMM(0.15))
# メーカーロゴを表のシルクの空きに置く（所有者の指定 2026-12-21。高さは 6 枚で同じにする）
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import logo
try:
    logo.place(board, LOGO_H)
except SystemExit:
    # 小さいカード（reg8_574）は 10 mm が入らない。入る最大の高さ（5 mm 以上）にし、それも無ければ置かない
    r = logo.find(board)
    if r:
        logo.place(board, r[0])
    else:
        print("logo: 入る場所が無いので置かない")
bb = board.GetBoardEdgesBoundingBox()
gnd = board.FindNet("GND")
for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
    z = pcbnew.ZONE(board); z.SetLayer(layer); z.SetNet(gnd)
    z.SetLocalClearance(pcbnew.FromMM(0.3)); z.SetMinThickness(pcbnew.FromMM(0.25))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
    z.SetThermalReliefSpokeWidth(pcbnew.FromMM(0.5)); z.SetThermalReliefGap(pcbnew.FromMM(0.4))
    o = z.Outline(); o.NewOutline()
    for x, y in ((bb.GetLeft(), bb.GetTop()), (bb.GetRight(), bb.GetTop()), (bb.GetRight(), bb.GetBottom()), (bb.GetLeft(), bb.GetBottom())):
        o.Append(x, y)
    board.Add(z)
pcbnew.ZONE_FILLER(board).Fill([z for z in board.Zones() if not z.GetIsRuleArea()])
pcbnew.SaveBoard(out, board)
here = os.path.dirname(os.path.abspath(__file__))
shutil.copy(os.path.join(here, "card.kicad_dru"), out.replace(".kicad_pcb", ".kicad_dru"))
print(os.path.basename(out), "zones filled")
