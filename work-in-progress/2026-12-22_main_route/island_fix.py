"""KiCad ties a zone island to a track only through the track's end points. A GND fill island that a
GND track merely crosses (no pad, no via, no track end inside) is reported as unconnected.
This splits such a GND track at a point inside the island. Zones must be filled.
usage: island_fix.py in.kicad_pcb out.kicad_pcb"""
import sys
import pcbnew

mm, MM = pcbnew.ToMM, pcbnew.FromMM
b = pcbnew.LoadBoard(sys.argv[1])
gnd = b.GetNetInfo().GetNetItem("GND")
vias = [t for t in b.GetTracks() if t.GetClass() == "PCB_VIA" and t.GetNetname() == "GND"]
pads = [p for fp in b.GetFootprints() for p in fp.Pads() if p.GetNetname() == "GND"]
tracks = [t for t in b.GetTracks() if t.GetClass() != "PCB_VIA" and t.GetNetname() == "GND"]
nsplit = 0
for z in b.Zones():
    if z.GetIsRuleArea() or z.GetNetname() != "GND":
        continue
    for L in (pcbnew.F_Cu, pcbnew.B_Cu):
        if not z.IsOnLayer(L):
            continue
        ps = z.GetFilledPolysList(L)
        for i in range(ps.OutlineCount()):
            one = pcbnew.SHAPE_POLY_SET(); one.AddOutline(ps.Outline(i))
            if any(one.Contains(v.GetPosition()) for v in vias):
                continue
            if any(p.IsOnLayer(L) and one.Collide(p.GetPosition(), MM(mm(p.GetBoundingBox().GetWidth()) / 2 + 0.05)) for p in pads):
                continue
            ends = [t for t in tracks if t.GetLayer() == L and (one.Contains(t.GetStart()) or one.Contains(t.GetEnd()))]
            if ends:
                continue
            done = False
            for t in tracks:
                if t.GetLayer() != L:
                    continue
                s, e = t.GetStart(), t.GetEnd()
                n = max(2, int(mm((e - s).EuclideanNorm()) / 0.05))
                for k in range(1, n):
                    p = pcbnew.VECTOR2I(int(s.x + (e.x - s.x) * k / n), int(s.y + (e.y - s.y) * k / n))
                    if one.Contains(p):
                        t2 = pcbnew.PCB_TRACK(b)
                        t2.SetStart(p); t2.SetEnd(pcbnew.VECTOR2I(e.x, e.y))
                        t2.SetWidth(t.GetWidth()); t2.SetLayer(L); t2.SetNet(gnd)
                        t.SetEnd(p)
                        b.Add(t2); tracks.append(t2)
                        nsplit += 1
                        print(f"split GND track on {b.GetLayerName(L)} at ({mm(p.x):.2f},{mm(p.y):.2f}) for island #{i}")
                        done = True
                        break
                if done:
                    break
            if not done:
                bb = ps.Outline(i).BBox()
                print(f"island {b.GetLayerName(L)} #{i} without ties at ({mm(bb.GetLeft()):.1f},{mm(bb.GetTop()):.1f}) area {abs(ps.Outline(i).Area())/1e12:.2f} mm2")
b.Save(sys.argv[2])
print(f"splits {nsplit}")
