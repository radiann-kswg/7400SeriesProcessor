"""Widen the VCC trunk with copper areas (trial boards).
usage: vcc_zone.py in.kicad_pcb out.kicad_pcb [--f 5] [--b 0] [--pitch 5]
 --f W   half width (mm) of the VCC area on F.Cu around every existing VCC track (0 = none)
 --b W   the same on B.Cu, joined to F.Cu by VCC vias
 --pitch grid of the VCC vias
The areas get a higher priority than the GND planes, so GND keeps 0.25 mm away from them. GND stitching vias
(no track on them) that sit inside an area are removed first; refill and run DRC afterwards."""
import sys, math
import pcbnew

mm, MM = pcbnew.ToMM, pcbnew.FromMM
src, dst = sys.argv[1], sys.argv[2]


def opt(k, d):
    return float(sys.argv[sys.argv.index(k) + 1]) if k in sys.argv else d


WF, WB, PITCH = opt("--f", 5.0), opt("--b", 0.0), opt("--pitch", 5.0)
b = pcbnew.LoadBoard(src)
vcc = b.GetNetInfo().GetNetItem("VCC")
bb = b.GetBoardEdgesBoundingBox()
E = 0.6
for z in [z for z in b.Zones() if not z.GetIsRuleArea() and z.GetNetname() == "VCC"]:
    b.Remove(z)

segs = [(t.GetStart(), t.GetEnd(), mm(t.GetWidth())) for t in b.GetTracks() if t.GetClass() != "PCB_VIA" and t.GetNetname() == "VCC"]
print("VCC tracks", len(segs), "length %.0f mm" % sum(math.hypot(mm(e.x - s.x), mm(e.y - s.y)) for s, e, _ in segs))


def corridor(w):
    ps = pcbnew.SHAPE_POLY_SET()
    for s, e, tw in segs:
        one = pcbnew.SHAPE_POLY_SET()
        t = pcbnew.PCB_TRACK(b)
        t.SetStart(s); t.SetEnd(e); t.SetWidth(MM(2 * w)); t.SetLayer(pcbnew.F_Cu)
        t.TransformShapeToPolygon(one, pcbnew.F_Cu, 0, MM(0.05), pcbnew.ERROR_INSIDE)
        ps.BooleanAdd(one)
    box = pcbnew.SHAPE_POLY_SET(); box.NewOutline()
    for x, y in ((bb.GetLeft() + MM(E), bb.GetTop() + MM(E)), (bb.GetRight() - MM(E), bb.GetTop() + MM(E)),
                 (bb.GetRight() - MM(E), bb.GetBottom() - MM(E)), (bb.GetLeft() + MM(E), bb.GetBottom() - MM(E))):
        box.Append(x, y)
    ps.BooleanIntersection(box)
    ps.Simplify()
    return ps


areas = {}
for L, w in ((pcbnew.F_Cu, WF), (pcbnew.B_Cu, WB)):
    if w <= 0:
        continue
    ps = corridor(w)
    areas[L] = ps
    for i in range(ps.OutlineCount()):
        z = pcbnew.ZONE(b)
        z.SetLayer(L); z.SetNet(vcc); z.SetZoneName(f"VCC {b.GetLayerName(L)} {i}")
        z.SetLocalClearance(MM(0.25)); z.SetMinThickness(MM(0.3))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
        z.SetThermalReliefGap(MM(0.25)); z.SetThermalReliefSpokeWidth(MM(0.8))
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        z.SetAssignedPriority(2)
        o = z.Outline()
        o.AddOutline(ps.Outline(i))
        for h in range(ps.HoleCount(i)):
            o.AddHole(ps.Hole(i, h))
        b.Add(z)

# GND stitching vias inside a VCC area cut the copper; drop those that carry no track
ends = set()
for t in b.GetTracks():
    if t.GetClass() != "PCB_VIA" and t.GetNetname() == "GND":
        ends.add((t.GetStart().x, t.GetStart().y)); ends.add((t.GetEnd().x, t.GetEnd().y))
drop = []
for t in b.GetTracks():
    if t.GetClass() == "PCB_VIA" and t.GetNetname() == "GND":
        p = t.GetPosition()
        if any(a.Contains(p, -1, MM(0.3)) for a in areas.values()) and not any(abs(p.x - x) < 1000 and abs(p.y - y) < 1000 for x, y in ends):
            drop.append(t)
for t in drop:
    b.Remove(t)
print("GND stitching vias removed", len(drop))

filler = pcbnew.ZONE_FILLER(b)
filler.Fill(b.Zones())
nv = 0
if len(areas) == 2:
    zf = [z for z in b.Zones() if z.GetNetname() == "VCC" and z.IsOnLayer(pcbnew.F_Cu)]
    zb = [z for z in b.Zones() if z.GetNetname() == "VCC" and z.IsOnLayer(pcbnew.B_Cu)]

    def solid(zs, L, x, y, r):
        for z in zs:
            if z.HitTestFilledArea(L, pcbnew.VECTOR2I(MM(x), MM(y))) and all(
                    z.HitTestFilledArea(L, pcbnew.VECTOR2I(MM(x + r * math.cos(k * math.pi / 6)), MM(y + r * math.sin(k * math.pi / 6)))) for k in range(12)):
                return True
        return False
    y = mm(bb.GetTop()) + PITCH / 2
    while y < mm(bb.GetBottom()):
        x = mm(bb.GetLeft()) + PITCH / 2
        while x < mm(bb.GetRight()):
            if solid(zf, pcbnew.F_Cu, x, y, 0.45) and solid(zb, pcbnew.B_Cu, x, y, 0.45):
                v = pcbnew.PCB_VIA(b)
                v.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y))); v.SetWidth(MM(0.8)); v.SetDrill(MM(0.4)); v.SetNet(vcc)
                v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
                b.Add(v); nv += 1
            x += PITCH
        y += PITCH
    filler.Fill(b.Zones())
for z in b.Zones():
    if not z.GetIsRuleArea():
        print(f"  {z.GetZoneName()}: {z.CalculateFilledArea()/1e12:.0f} mm2")
b.Save(dst)
print("VCC vias", nv, "saved", dst)
