"""Patch a poured board (trial boards only).
 1. prune unlocked tracks of NET (default VCC) that have a dangling end (repeat until none)
 2. for each listed GND pad that does not reach the large GND fill, add a short GND
    track (and a via when needed) to the nearest point of the large fill.
usage: gnd_patch.py in.kicad_pcb out.kicad_pcb [REF.PAD ...]
The zones are NOT refilled here: run kicad-cli drc --refill-zones --save-board afterwards."""
import sys, math
import pcbnew

mm, MM = pcbnew.ToMM, pcbnew.FromMM
src, dst = sys.argv[1], sys.argv[2]
want = sys.argv[3:]
b = pcbnew.LoadBoard(src)

CLR = 0.25        # copper clearance used for new items
TW = 0.4          # new GND track width
VIA_D, VIA_H = 0.8, 0.4
MAIN_AREA = 800.0  # mm^2: fill outlines larger than this count as the main GND plane


def seg_pt(px, py, x1, y1, x2, y2):
    dx, dy = x2 - x1, y2 - y1
    L2 = dx * dx + dy * dy
    u = 0 if L2 == 0 else max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / L2))
    return math.hypot(x1 + u * dx - px, y1 + u * dy - py)


def seg_seg(a, b_):
    (x1, y1, x2, y2), (x3, y3, x4, y4) = a, b_
    # segments intersect?
    def ccw(ax, ay, bx, by, cx, cy):
        return (cy - ay) * (bx - ax) - (by - ay) * (cx - ax)
    d1 = ccw(x3, y3, x4, y4, x1, y1); d2 = ccw(x3, y3, x4, y4, x2, y2)
    d3 = ccw(x1, y1, x2, y2, x3, y3); d4 = ccw(x1, y1, x2, y2, x4, y4)
    if ((d1 > 0) != (d2 > 0)) and ((d3 > 0) != (d4 > 0)):
        return 0.0
    return min(seg_pt(x1, y1, x3, y3, x4, y4), seg_pt(x2, y2, x3, y3, x4, y4),
               seg_pt(x3, y3, x1, y1, x2, y2), seg_pt(x4, y4, x1, y1, x2, y2))

# ---------------------------------------------------------------- 1. prune
NET = "VCC"
# snapshot geometry once; KiCad objects are only touched again for the final Remove
items = []  # dict(obj, kind, layer, x1,y1,x2,y2, half, locked)
for t in b.GetTracks():
    if t.GetNetname() != NET:
        continue
    if t.GetClass() == "PCB_VIA":
        p = t.GetPosition()
        items.append(dict(obj=t, kind="via", layer=None, x1=mm(p.x), y1=mm(p.y), x2=mm(p.x), y2=mm(p.y),
                          half=mm(t.GetWidth(pcbnew.F_Cu)) / 2, locked=t.IsLocked()))
    else:
        s, e = t.GetStart(), t.GetEnd()
        items.append(dict(obj=t, kind="trk", layer=t.GetLayer(), x1=mm(s.x), y1=mm(s.y), x2=mm(e.x), y2=mm(e.y),
                          half=mm(t.GetWidth()) / 2, locked=t.IsLocked()))
padgeo = []  # (layerset-check fn, hit fn)
for fp in b.GetFootprints():
    for p in fp.Pads():
        if p.GetNetname() == NET:
            padgeo.append(p)
alive = list(items)
victims = []


def touches(it, ex, ey):
    for o in alive:
        if o is it:
            continue
        if o["kind"] == "via":
            if math.hypot(o["x1"] - ex, o["y1"] - ey) <= o["half"]:
                return True
            continue
        if o["layer"] != it["layer"]:
            continue
        if seg_pt(ex, ey, o["x1"], o["y1"], o["x2"], o["y2"]) <= o["half"] + 1e-3:
            return True
    for p in padgeo:
        if p.IsOnLayer(it["layer"]) and p.HitTest(pcbnew.VECTOR2I(MM(ex), MM(ey))):
            return True
    return False


while True:
    victim = None
    for it in alive:
        if it["kind"] != "trk" or it["locked"]:
            continue
        for o in alive:
            if o is it or o["kind"] != "trk" or not o["locked"] or o["layer"] != it["layer"]:
                continue
            if all(seg_pt(it["x1"] + (it["x2"] - it["x1"]) * k / 8, it["y1"] + (it["y2"] - it["y1"]) * k / 8,
                          o["x1"], o["y1"], o["x2"], o["y2"]) <= o["half"] for k in range(9)):
                victim = it; break
        if victim:
            break
        if not touches(it, it["x1"], it["y1"]) or not touches(it, it["x2"], it["y2"]):
            victim = it
            break
    if not victim:
        break
    print(f"prune {NET} ({victim['x1']:.2f},{victim['y1']:.2f})-({victim['x2']:.2f},{victim['y2']:.2f}) w={2*victim['half']:.2f}")
    alive.remove(victim)
    victims.append(victim)
for v in victims:
    b.Remove(v["obj"])
removed = len(victims)
print(f"pruned {removed}")

# ---------------------------------------------------------------- 2. GND stubs
gnd = b.GetNetInfo().GetNetItem("GND")
main = {}  # layer -> list of SHAPE_LINE_CHAIN-like polysets (main outlines)
for z in b.Zones():
    if z.GetNetname() != "GND":
        continue
    for lid in (pcbnew.F_Cu, pcbnew.B_Cu):
        if not z.IsOnLayer(lid):
            continue
        ps = z.GetFilledPolysList(lid)
        for i in range(ps.OutlineCount()):
            ol = ps.Outline(i)
            area = abs(ol.Area()) / 1e12
            if area > MAIN_AREA:
                one = pcbnew.SHAPE_POLY_SET()
                one.AddOutline(ol)
                for h in range(ps.HoleCount(i)):
                    one.AddHole(ps.Hole(i, h))
                main.setdefault(lid, []).append(one)
for lid, lst in main.items():
    print(f"main fill {b.GetLayerName(lid)}: {len(lst)} outline(s)")


def in_main(lid, x, y, r):
    """circle (x,y,r) fully inside main fill of layer lid (sampled)"""
    for ps in main.get(lid, []):
        okc = True
        for k in range(9):
            if k == 0:
                px, py = x, y
            else:
                a = (k - 1) * math.pi / 4
                px, py = x + r * math.cos(a), y + r * math.sin(a)
            if not ps.Contains(pcbnew.VECTOR2I(MM(px), MM(py))):
                okc = False; break
        if okc:
            return True
    return False


def obstacles(lid):
    obs = []  # ('s', x1,y1,x2,y2,half) or ('c', x,y,r) or ('r', x1,y1,x2,y2)
    for t in b.GetTracks():
        if t.GetNetname() == "GND":
            continue
        if t.GetClass() == "PCB_VIA":
            obs.append(("c", mm(t.GetPosition().x), mm(t.GetPosition().y), mm(t.GetWidth(pcbnew.F_Cu)) / 2))
            continue
        if t.GetLayer() != lid:
            continue
        s, e = t.GetStart(), t.GetEnd()
        obs.append(("s", mm(s.x), mm(s.y), mm(e.x), mm(e.y), mm(t.GetWidth()) / 2))
    for fp in b.GetFootprints():
        for p in fp.Pads():
            if p.GetNetname() == "GND" or not p.IsOnLayer(lid):
                continue
            bb = p.GetBoundingBox()
            obs.append(("r", mm(bb.GetLeft()), mm(bb.GetTop()), mm(bb.GetRight()), mm(bb.GetBottom())))
    for fp in b.GetFootprints():  # holes of non-plated holes / mounting
        for p in fp.Pads():
            if p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH:
                obs.append(("c", mm(p.GetPosition().x), mm(p.GetPosition().y), mm(p.GetDrillSize().x) / 2))
    return obs


OBS_ALL = {lid: obstacles(lid) for lid in (pcbnew.F_Cu, pcbnew.B_Cu)}
OBS = OBS_ALL
bb = b.GetBoardEdgesBoundingBox()
EX1, EY1, EX2, EY2 = mm(bb.GetLeft()) + 0.6, mm(bb.GetTop()) + 0.6, mm(bb.GetRight()) - 0.6, mm(bb.GetBottom()) - 0.6


def seg_clear(lid, x1, y1, x2, y2, half):
    for o in OBS[lid]:
        if o[0] == "s":
            if seg_seg((x1, y1, x2, y2), o[1:5]) < half + o[5] + CLR:
                return False
        elif o[0] == "c":
            if seg_pt(o[1], o[2], x1, y1, x2, y2) < half + o[3] + CLR:
                return False
        else:
            rx1, ry1, rx2, ry2 = o[1:5]
            # distance segment-rect: sample segment
            n = max(2, int(math.hypot(x2 - x1, y2 - y1) / 0.1))
            for k in range(n + 1):
                px, py = x1 + (x2 - x1) * k / n, y1 + (y2 - y1) * k / n
                dx = max(rx1 - px, 0, px - rx2); dy = max(ry1 - py, 0, py - ry2)
                if math.hypot(dx, dy) < half + CLR:
                    return False
    return True


added = 0
for ref_pad in want:
    ref, num = ref_pad.split(".")
    fp = b.FindFootprintByReference(ref)
    pad = [p for p in fp.Pads() if p.GetNumber() == num][0]
    px, py = mm(pad.GetPosition().x), mm(pad.GetPosition().y)
    def near(o):
        if o[0] == "s":
            return seg_pt(px, py, *o[1:5]) < 16
        if o[0] == "c":
            return math.hypot(o[1] - px, o[2] - py) < 16
        return abs((o[1] + o[3]) / 2 - px) < 18 and abs((o[2] + o[4]) / 2 - py) < 18
    OBS = {k: [o for o in v if near(o)] for k, v in OBS_ALL.items()}
    best = None
    for lid in (pcbnew.F_Cu, pcbnew.B_Cu):
        other = pcbnew.B_Cu if lid == pcbnew.F_Cu else pcbnew.F_Cu
        for ix in range(-48, 49):
            for iy in range(-48, 49):
                vx, vy = px + ix * 0.25, py + iy * 0.25
                L = math.hypot(vx - px, vy - py)
                if L < 1.2 or L > 12 or not (EX1 < vx < EX2 and EY1 < vy < EY2):
                    continue
                if best and L >= best[0]:
                    continue
                # (a) track end inside main fill of the same layer: no via
                if in_main(lid, vx, vy, TW / 2 + 0.3):
                    if seg_clear(lid, px, py, vx, vy, TW / 2):
                        best = (L, lid, vx, vy, False)
                    continue
                # (b) via that sits in main fill of the other layer
                if in_main(other, vx, vy, VIA_D / 2 + 0.3) and seg_clear(lid, px, py, vx, vy, TW / 2) \
                        and seg_clear(lid, vx, vy, vx, vy, VIA_D / 2) and seg_clear(other, vx, vy, vx, vy, VIA_D / 2):
                    best = (L + 1.0, lid, vx, vy, True)  # small penalty for the via
    if not best:
        print(f"{ref_pad}: no patch found")
        continue
    L, lid, vx, vy, via = best
    t = pcbnew.PCB_TRACK(b)
    t.SetStart(pcbnew.VECTOR2I(MM(px), MM(py))); t.SetEnd(pcbnew.VECTOR2I(MM(vx), MM(vy)))
    t.SetWidth(MM(TW)); t.SetLayer(lid); t.SetNet(gnd)
    b.Add(t)
    if via:
        v = pcbnew.PCB_VIA(b)
        v.SetPosition(pcbnew.VECTOR2I(MM(vx), MM(vy)))
        v.SetWidth(MM(VIA_D)); v.SetDrill(MM(VIA_H)); v.SetNet(gnd)
        v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
        b.Add(v)
    added += 1
    print(f"{ref_pad}: {b.GetLayerName(lid)} ({px:.2f},{py:.2f})->({vx:.2f},{vy:.2f}) len={math.hypot(vx-px, vy-py):.2f} via={via}")

b.Save(dst)
print(f"saved {dst}: pruned {removed}, patches {added}/{len(want)}")
