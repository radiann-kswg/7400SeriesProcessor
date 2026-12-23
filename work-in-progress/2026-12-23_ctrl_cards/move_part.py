"""配線の済んだ基板で、部品を 1 個だけ動かし、その足につながる線を消して、残りを引き足すための DSN を出す。製造に使わない。
KiCad の python.exe move_part.py <in_routed.kicad_pcb> <out.kicad_pcb> <部品番号> <x> <y>   （x・y は基板の左上からの mm、部品の原点）"""
import sys
import pcbnew

src, out, ref, x, y = sys.argv[1:4] + [float(v) for v in sys.argv[4:6]]
b = pcbnew.LoadBoard(src)
bb = b.GetBoardEdgesBoundingBox()
f = b.FindFootprintByReference(ref)
pads = list(f.Pads())
gone = [t for t in b.GetTracks() if t.GetClass() == "PCB_TRACK"
        and any(t.GetNetCode() == p.GetNetCode() and p.HitTest(e) for p in pads for e in (t.GetStart(), t.GetEnd()))]
for t in gone:
    b.Delete(t)
f.SetPosition(pcbnew.VECTOR2I(bb.GetLeft() + pcbnew.FromMM(x), bb.GetTop() + pcbnew.FromMM(y)))
b.BuildConnectivity()
pcbnew.SaveBoard(out, b)
pcbnew.ExportSpecctraDSN(b, out.replace(".kicad_pcb", ".dsn"))
print(ref, "へつながる線を", len(gone), "本消した。残りの未配線", b.GetConnectivity().GetUnconnectedCount(True))
