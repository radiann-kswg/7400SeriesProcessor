"""drop_via.py board.kicad_pcb out.kicad_pcb net x,y [x,y ...] : remove the listed vias (and tracks of that net that end only there)."""
import sys, pcbnew
b = pcbnew.LoadBoard(sys.argv[1]); net = sys.argv[3]
for s in sys.argv[4:]:
    x, y = (float(v) for v in s.split(","))
    hit = [t for t in b.GetTracks() if t.GetClass() == "PCB_VIA" and t.GetNetname() == net
           and abs(pcbnew.ToMM(t.GetPosition().x) - x) < 0.02 and abs(pcbnew.ToMM(t.GetPosition().y) - y) < 0.02]
    near = [t for t in b.GetTracks() if t.GetClass() != "PCB_VIA" and t.GetNetname() == net
            and any((p - pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y))).EuclideanNorm() < pcbnew.FromMM(0.3) for p in (t.GetStart(), t.GetEnd()))]
    print(s, "vias", len(hit), "tracks at the via", len(near))
    if len(near) == 0:
        for t in hit: b.Delete(t)
b.Save(sys.argv[2])
