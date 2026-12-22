"""Clip footprint silkscreen lines that run over the board edge (J22 body outline).
usage: silk_clip.py board.kicad_pcb REF [GAP=0.3]   edits in place"""
import sys
import pcbnew

mm, MM = pcbnew.ToMM, pcbnew.FromMM
path, ref = sys.argv[1], sys.argv[2]
gap = float(sys.argv[3]) if len(sys.argv) > 3 else 0.3
b = pcbnew.LoadBoard(path)
bb = b.GetBoardEdgesBoundingBox()
lo = (mm(bb.GetLeft()) + gap, mm(bb.GetTop()) + gap)
hi = (mm(bb.GetRight()) - gap, mm(bb.GetBottom()) - gap)
fp = b.FindFootprintByReference(ref)
cut = gone = 0
for g in list(fp.GraphicalItems()):
    if g.GetLayer() != pcbnew.F_SilkS or g.GetClass() != "PCB_SHAPE" or g.GetShape() != pcbnew.SHAPE_T_SEGMENT:
        continue
    s, e = g.GetStart(), g.GetEnd()
    p = [[mm(s.x), mm(s.y)], [mm(e.x), mm(e.y)]]
    if all(lo[0] <= x <= hi[0] and lo[1] <= y <= hi[1] for x, y in p):
        continue
    if any(all(q[k] < lo[k] for q in p) or all(q[k] > hi[k] for q in p) for k in (0, 1)):
        fp.Remove(g); gone += 1
        continue
    for q in p:                      # the outlines are axis-parallel, so clamping keeps the direction
        q[0] = min(max(q[0], lo[0]), hi[0]); q[1] = min(max(q[1], lo[1]), hi[1])
    g.SetStart(pcbnew.VECTOR2I(MM(p[0][0]), MM(p[0][1]))); g.SetEnd(pcbnew.VECTOR2I(MM(p[1][0]), MM(p[1][1])))
    cut += 1
b.Save(path)
print(f"{ref}: silk lines shortened {cut}, removed {gone}")
