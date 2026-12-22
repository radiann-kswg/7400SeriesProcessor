"""Add GND stitching vias to a board whose GND planes are already filled (after vcc_zone.py cut the F.Cu plane).
usage: gnd_stitch.py in out [PITCH=8] [NEAR=5]
 1) islands kept: every GND island > 3 mm2 without a GND via gets one where both layers are GND
 2) every GND pad: one via within NEAR mm where both layers are GND, unless one is already that close
 3) grid PITCH: a via where both layers are GND and no GND via is within 0.75*PITCH
 then islands are removed again, vias touching no plane are dropped, and the board is refilled."""
import sys, math
import pcbnew

mm, MM = pcbnew.ToMM, pcbnew.FromMM
src, dst = sys.argv[1], sys.argv[2]
PITCH = float(sys.argv[3]) if len(sys.argv) > 3 else 8.0
NEAR = float(sys.argv[4]) if len(sys.argv) > 4 else 5.0
b = pcbnew.LoadBoard(src)
gnd = b.GetNetInfo().GetNetItem("GND")
F, B = pcbnew.F_Cu, pcbnew.B_Cu
bb = b.GetBoardEdgesBoundingBox()
X0, Y0, X1, Y1 = mm(bb.GetLeft()), mm(bb.GetTop()), mm(bb.GetRight()), mm(bb.GetBottom())
Z = {L: [z for z in b.Zones() if not z.GetIsRuleArea() and z.GetNetname() == "GND" and z.IsOnLayer(L)][0] for L in (F, B)}
filler = pcbnew.ZONE_FILLER(b)
for z in Z.values():
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_NEVER)
filler.Fill(b.Zones())
vias = [(mm(t.GetPosition().x), mm(t.GetPosition().y)) for t in b.GetTracks() if t.GetClass() == "PCB_VIA" and t.GetNetname() == "GND"]
new = []


def solid(x, y, r=0.75):
    pts = [(x, y)] + [(x + r * math.cos(k * math.pi / 6), y + r * math.sin(k * math.pi / 6)) for k in range(12)]
    return all(Z[L].HitTestFilledArea(L, pcbnew.VECTOR2I(MM(px), MM(py))) for L in (F, B) for px, py in pts)


def near(x, y, d):
    return any(math.hypot(x - a, y - c) < d for a, c in vias)


def put(x, y):
    v = pcbnew.PCB_VIA(b)
    v.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y))); v.SetWidth(MM(0.8)); v.SetDrill(MM(0.4)); v.SetNet(gnd)
    v.SetLayerPair(F, B)
    b.Add(v); new.append(v); vias.append((x, y))


n = [0, 0, 0]
for L in (F, B):
    ps = Z[L].GetFilledPolysList(L)
    for i in range(ps.OutlineCount()):
        ol = ps.Outline(i)
        if abs(ol.Area()) / 1e12 < 3.0:
            continue
        one = pcbnew.SHAPE_POLY_SET(); one.AddOutline(ol)
        if any(one.Contains(pcbnew.VECTOR2I(MM(x), MM(y))) for x, y in vias):
            continue
        q = ol.BBox(); hit = False
        y = mm(q.GetTop()) + 0.25
        while y < mm(q.GetBottom()) and not hit:
            x = mm(q.GetLeft()) + 0.25
            while x < mm(q.GetRight()):
                if one.Contains(pcbnew.VECTOR2I(MM(x), MM(y))) and solid(x, y) and not near(x, y, 1.2):
                    put(x, y); n[0] += 1; hit = True
                    break
                x += 0.5
            y += 0.5
for fp in b.GetFootprints():
    for p in fp.Pads():
        if p.GetNetname() != "GND":
            continue
        px, py = mm(p.GetPosition().x), mm(p.GetPosition().y)
        if near(px, py, NEAR):
            continue
        done = False
        r = 1.8
        while r <= NEAR and not done:
            for a in range(0, 360, 15):
                x, y = px + r * math.cos(math.radians(a)), py + r * math.sin(math.radians(a))
                if solid(x, y) and not near(x, y, 1.2):
                    put(x, y); n[1] += 1; done = True
                    break
            r += 0.4
y = Y0 + PITCH / 2
while y < Y1:
    x = X0 + PITCH / 2
    while x < X1:
        if not near(x, y, 0.75 * PITCH) and solid(x, y):
            put(x, y); n[2] += 1
        x += PITCH / 2
    y += PITCH / 2
for z in Z.values():
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
filler.Fill(b.Zones())
drop = [v for v in new if not all(Z[L].HitTestFilledArea(L, v.GetPosition()) for L in (F, B))]
for v in drop:
    b.Remove(v)
if drop:
    filler.Fill(b.Zones())
b.Save(dst)
print(f"new GND vias: islands {n[0]}, pads {n[1]}, grid {n[2]}, dropped {len(drop)}; total {len(vias) - len(drop)} -> {dst}")
