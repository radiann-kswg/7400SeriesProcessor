"""支柱の穴の中心から、いちばん近い配線・ビア・ベタの銅までの距離を出す。python.exe seat_check.py <pcb>"""
import sys, pcbnew
b = pcbnew.LoadBoard(sys.argv[1])
out = []
for fp in b.GetFootprints():
    if not fp.GetReference().startswith("H"):
        continue
    c = fp.GetPosition()
    best = (1e9, "")
    for t in b.GetTracks():
        if t.Type() == pcbnew.PCB_VIA_T:
            d = (t.GetPosition() - c).EuclideanNorm() - t.GetWidth(pcbnew.F_Cu) / 2
        else:
            seg = pcbnew.SEG(t.GetStart(), t.GetEnd())
            d = seg.Distance(c) - t.GetWidth() / 2
        if d < best[0]:
            best = (d, t.GetNetname())
    zmin = 1e9
    for z in b.Zones():
        if z.GetIsRuleArea():
            continue
        for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
            if not z.IsOnLayer(layer):
                continue
            poly = z.GetFilledPolysList(layer)
            if poly.OutlineCount():
                zmin = min(zmin, poly.Distance(c))
    out.append(f"{fp.GetReference()} track {pcbnew.ToMM(best[0]):.2f} ({best[1]}) pour {pcbnew.ToMM(zmin):.2f}")
print("seat: " + "; ".join(sorted(out)))
