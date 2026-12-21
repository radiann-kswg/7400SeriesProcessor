"""Check gate numbers: board size, min track width, min copper-to-edge distance, min hole.
python.exe check_gate.py <board.kicad_pcb>"""
import sys
import pcbnew

b = pcbnew.LoadBoard(sys.argv[1])
bb = b.GetBoardEdgesBoundingBox()
W, H = pcbnew.ToMM(bb.GetWidth()), pcbnew.ToMM(bb.GetHeight())
L, T, R, B = bb.GetLeft(), bb.GetTop(), bb.GetRight(), bb.GetBottom()
minw = 1e9
mind = 1e9
for t in b.GetTracks():
    if t.Type() == pcbnew.PCB_TRACE_T:
        minw = min(minw, pcbnew.ToMM(t.GetWidth()))
        hw = t.GetWidth() / 2
        for p in (t.GetStart(), t.GetEnd()):
            d = min(p.x - L, R - p.x, p.y - T, B - p.y) - hw
            mind = min(mind, pcbnew.ToMM(d))
    elif t.Type() == pcbnew.PCB_VIA_T:
        p = t.GetPosition(); hw = t.GetWidth(pcbnew.F_Cu) / 2
        mind = min(mind, pcbnew.ToMM(min(p.x - L, R - p.x, p.y - T, B - p.y) - hw))
for fp in b.GetFootprints():
    for pad in fp.Pads():
        if pad.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH:
            continue
        pb = pad.GetBoundingBox()
        mind = min(mind, pcbnew.ToMM(min(pb.GetLeft() - L, R - pb.GetRight(), pb.GetTop() - T, B - pb.GetBottom())))
holes = sorted({round(pcbnew.ToMM(p.GetDrillSize().x), 2) for fp in b.GetFootprints() for p in fp.Pads() if p.GetDrillSize().x > 0})
vias = sorted({round(pcbnew.ToMM(v.GetDrill()), 2) for v in b.GetTracks() if v.Type() == pcbnew.PCB_VIA_T})
print(f"size {W:.1f} x {H:.1f} mm, min track {minw:.2f} mm, min copper-edge (tracks/vias/pads, zones excluded) {mind:.2f} mm, pad holes {holes}, via holes {vias}, vias {sum(1 for v in b.GetTracks() if v.Type()==pcbnew.PCB_VIA_T)}")
