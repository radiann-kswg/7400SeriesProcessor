"""T2_fix -> T3 (trial boards): guide hole, second thermal spoke for starved GND pads.
usage: t3.py in.kicad_pcb out.kicad_pcb [--hole X,Y] [--starved drc.json]
 --hole    adds MountingHole_2.5mm (NPTH) at board coordinates (mm from the board origin 50,50)
 --starved reads kicad-cli DRC json made with the default rules; for every starved_thermal pad/layer adds a
           short straight GND track in a new direction. When no direction is free and the pad has two or more
           spokes on the other layer, the fill is kept away from the pad on the starved layer instead."""
import sys, math, json, re
import pcbnew

mm, MM = pcbnew.ToMM, pcbnew.FromMM
src, dst = sys.argv[1], sys.argv[2]
args = sys.argv[3:]
b = pcbnew.LoadBoard(src)
ORG = (50.0, 50.0)
CLR = 0.2
HOLE_CLR = 0.25
LAYER = {"F.Cu": pcbnew.F_Cu, "B.Cu": pcbnew.B_Cu}

if "--hole" in args:
    x, y = (float(v) for v in args[args.index("--hole") + 1].split(","))
    if b.FindFootprintByReference("H90") is None:
        fp = pcbnew.FootprintLoad(r"C:\Program Files\KiCad\10.0\share\kicad\footprints\MountingHole.pretty", "MountingHole_2.5mm")
        fp.SetReference("H90"); fp.SetValue("bridge guide 2.5")
        fp.SetFPID(pcbnew.LIB_ID("MountingHole", "MountingHole_2.5mm"))
        fp.SetPosition(pcbnew.VECTOR2I(MM(ORG[0] + x), MM(ORG[1] + y)))
        fp.Reference().SetVisible(False); fp.Value().SetVisible(False)
        b.Add(fp)
        near = [t for t in b.GetTracks() if t.GetClass() == "PCB_VIA" and t.GetNetname() == "GND"
                and math.hypot(mm(t.GetPosition().x) - ORG[0] - x, mm(t.GetPosition().y) - ORG[1] - y) < 1.25 + 0.4 + 0.35]
        for t in near:
            b.Remove(t)
        print(f"hole H90 at board ({x},{y}), stitching vias removed {len(near)}")

if "--starved" not in args:
    b.Save(dst); print("saved", dst); sys.exit(0)

rep = json.load(open(args[args.index("--starved") + 1], encoding="utf-8"))
jobs = []
for v in rep["violations"]:
    if v["type"] != "starved_thermal":
        continue
    txt = " ".join(i["description"] for i in v["items"])
    m = re.search(r"(\d+) \[GND\] \((\w+)\)", txt)
    z = re.search(r"GND (F\.Cu|B\.Cu)", txt)
    if m and z:
        jobs.append((m.group(2), m.group(1), z.group(1)))
jobs = sorted(set(jobs))

gnd = b.GetNetInfo().GetNetItem("GND")
fills = {L: [] for L in LAYER.values()}
zone_of = {}
for z in b.Zones():
    if z.GetIsRuleArea() or z.GetNetname() != "GND":
        continue
    for L in LAYER.values():
        if z.IsOnLayer(L):
            zone_of[L] = z


def in_fill(L, x, y):
    return zone_of[L].HitTestFilledArea(L, pcbnew.VECTOR2I(MM(x), MM(y)))


def disc_in_fill(L, x, y, r):
    return in_fill(L, x, y) and all(in_fill(L, x + r * math.cos(k * math.pi / 4), y + r * math.sin(k * math.pi / 4)) for k in range(8))


def pdist(px, py, x1, y1, x2, y2):
    dx, dy = x2 - x1, y2 - y1
    q = dx * dx + dy * dy
    u = 0 if q == 0 else max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / q))
    return math.hypot(x1 + u * dx - px, y1 + u * dy - py)


def clear(L, x1, y1, x2, y2, w):
    """the new track against every other-net item, by KiCad's own collision test"""
    t = pcbnew.PCB_TRACK(b)
    t.SetStart(pcbnew.VECTOR2I(MM(x1), MM(y1))); t.SetEnd(pcbnew.VECTOR2I(MM(x2), MM(y2)))
    t.SetWidth(MM(w)); t.SetLayer(L)
    sh = t.GetEffectiveShape(L)
    cx, cy, half = (x1 + x2) / 2, (y1 + y2) / 2, math.hypot(x2 - x1, y2 - y1) / 2 + 3
    for o, net, box in OTHERS:
        if net == "GND" or not o.IsOnLayer(L):
            continue
        if box[0] - half > cx or box[2] + half < cx or box[1] - half > cy or box[3] + half < cy:
            continue
        if sh.Collide(o.GetEffectiveShape(L), MM(CLR + 0.01)):
            return False
    for hx, hy, hr in HOLES:
        if pdist(hx, hy, x1, y1, x2, y2) < hr + w / 2 + HOLE_CLR + 0.01:
            return False
    return True


def bbox(o):
    q = o.GetBoundingBox()
    return (mm(q.GetLeft()), mm(q.GetTop()), mm(q.GetRight()), mm(q.GetBottom()))


OTHERS, HOLES = [], []
for t in b.GetTracks():
    OTHERS.append((t, t.GetNetname(), bbox(t)))
for fp in b.GetFootprints():
    for p in fp.Pads():
        if p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH:
            HOLES.append((mm(p.GetPosition().x), mm(p.GetPosition().y), mm(p.GetDrillSize().x) / 2))
        else:
            OTHERS.append((p, p.GetNetname(), bbox(p)))


def spoke_dirs(p, L):
    """directions (deg) in which copper already leaves the pad on layer L"""
    c = p.GetPosition(); x, y = mm(c.x), mm(c.y)
    sh = p.GetEffectiveShape(L)
    out = []
    for a in range(0, 360, 3):
        ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a))
        # step outwards until 0.12 mm off the pad copper (inside the 0.25 mm thermal gap)
        r = 0.3
        while r < 4 and sh.Collide(pcbnew.VECTOR2I(MM(x + r * ca), MM(y + r * sa)), MM(0.12)):
            r += 0.03
        if in_fill(L, x + r * ca, y + r * sa):
            out.append(a)
    grp = []
    for a in out:
        if grp and a - grp[-1][-1] <= 6:
            grp[-1].append(a)
        else:
            grp.append([a])
    if len(grp) > 1 and grp[0][0] + 360 - grp[-1][-1] <= 6:
        grp[0] = [q - 360 for q in grp.pop()] + grp[0]
    dirs = [(g[0] + g[-1]) / 2 % 360 for g in grp]
    for t in b.GetTracks():
        if t.GetClass() == "PCB_VIA" or t.GetNetname() != "GND" or t.GetLayer() != L:
            continue
        for s, e in ((t.GetStart(), t.GetEnd()), (t.GetEnd(), t.GetStart())):
            if p.HitTest(s) and not p.HitTest(e):
                a = math.degrees(math.atan2(e.y - c.y, e.x - c.x)) % 360
                if all(abs((a - d + 180) % 360 - 180) > 20 for d in dirs):
                    dirs.append(a)
    return dirs


done, cut, left = [], [], []
for ref, num, lname in jobs:
    L = LAYER[lname]
    p = [q for q in b.FindFootprintByReference(ref).Pads() if q.GetNumber() == num][0]
    c = p.GetPosition(); x, y = mm(c.x), mm(c.y)
    need = 2 - len(spoke_dirs(p, L))
    added = 0
    for _ in range(max(1, need)):
        dirs = spoke_dirs(p, L)
        best = None
        for w in (0.5, 0.4, 0.3):
            for a in range(0, 360, 5):
                if any(abs((a - d + 180) % 360 - 180) < 40 for d in dirs):
                    continue
                ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a))
                r = 1.0
                while r <= 4.0 and (best is None or r < best[0]):
                    ex, ey = x + r * ca, y + r * sa
                    if not p.HitTest(pcbnew.VECTOR2I(MM(ex), MM(ey))) and disc_in_fill(L, ex, ey, w / 2):
                        if clear(L, x, y, ex, ey, w):
                            best = (r, ex, ey, w, a)
                        break
                    r += 0.1
            if best:
                break
        if not best:
            break
        t = pcbnew.PCB_TRACK(b)
        t.SetStart(c); t.SetEnd(pcbnew.VECTOR2I(MM(best[1]), MM(best[2])))
        t.SetWidth(MM(best[3])); t.SetLayer(L); t.SetNet(gnd)
        b.Add(t)
        added += 1
        done.append(f"{ref}.{num}/{lname[0]} {best[4]}deg {best[0]:.1f}mm w{best[3]}")
    if added >= max(1, need):
        continue
    other = pcbnew.B_Cu if L == pcbnew.F_Cu else pcbnew.F_Cu
    nd = len(spoke_dirs(p, other))
    if nd >= 2:
        z = pcbnew.ZONE(b)
        z.SetIsRuleArea(True)
        z.SetDoNotAllowZoneFills(True)
        z.SetDoNotAllowTracks(False); z.SetDoNotAllowVias(False); z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False)
        z.SetLayer(L); z.SetZoneName(f"no fill {ref}.{num}")
        o = z.Outline(); o.NewOutline()
        rr = mm(p.GetBoundingBox().GetWidth()) / 2 + 0.4
        for k in range(24):
            o.Append(MM(x + rr * math.cos(k * math.pi / 12)), MM(y + rr * math.sin(k * math.pi / 12)))
        b.Add(z)
        cut.append(f"{ref}.{num}/{lname[0]} (other layer {nd})")
    else:
        left.append(f"{ref}.{num}/{lname[0]} (other layer {nd})")
b.Save(dst)
print(f"starved {len(jobs)}: new spokes {len(done)}, fill kept away {len(cut)}, left {len(left)}")
print("  spokes:", "; ".join(done))
print("  kept away:", "; ".join(cut))
print("  left:", "; ".join(left))
print("saved", dst)
