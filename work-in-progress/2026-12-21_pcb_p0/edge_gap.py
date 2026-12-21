"""配線・パッドと基板端の最小距離を出す。python.exe edge_gap.py <pcb>"""
import sys, pcbnew
b = pcbnew.LoadBoard(sys.argv[1])
bb = b.GetBoardEdgesBoundingBox()
L, T, R, B = [pcbnew.ToMM(v) for v in (bb.GetLeft(), bb.GetTop(), bb.GetRight(), bb.GetBottom())]
def gap(box):
    l, t, r, bt = [pcbnew.ToMM(v) for v in (box.GetLeft(), box.GetTop(), box.GetRight(), box.GetBottom())]
    return min(l - L, t - T, R - r, B - bt)
tr = min(gap(t.GetBoundingBox()) for t in b.GetTracks())
pd = min(gap(p.GetBoundingBox()) for f in b.GetFootprints() for p in f.Pads() if p.GetAttribute() != pcbnew.PAD_ATTRIB_NPTH)
w = min(pcbnew.ToMM(t.GetWidth()) for t in b.GetTracks() if t.Type() == pcbnew.PCB_TRACE_T)
print(f"track-edge {tr:.2f} pad-edge {pd:.2f} min-width {w:.2f}")
