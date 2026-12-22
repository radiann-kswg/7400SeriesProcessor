"""Small 2-layer grid router for the trial motherboards (finishing touches after Freerouting).
usage: maze.py in.kicad_pcb out.kicad_pcb JOB [JOB ...]
  JOB = sig:REF.PAD:REF.PAD   route the net of the first pad from pad A to pad B
        gnd:REF.PAD           route a GND pad that the fill does not reach to the large GND fill
                              (zones must be filled; refill afterwards)
New tracks are not locked. Run DRC afterwards."""
import sys, math, heapq, os
import numpy as np
import pcbnew

mm, MM = pcbnew.ToMM, pcbnew.FromMM
G = float(os.environ.get("MZ_G", "0.1"))
CLR = 0.2
MARGIN = float(os.environ.get("MZ_MARGIN", "0.06"))
GND_TW = float(os.environ.get("MZ_TW", "0.4"))
EDGE = 0.5
MAIN_AREA = 800.0
EXVIA = [tuple(float(q) for q in s.split(",")) for s in os.environ.get("MZ_EXVIA", "").split(";") if s]
VIA_COST = 1.5
MAX_EXP = 4_000_000
LAYERS = (pcbnew.F_Cu, pcbnew.B_Cu)

src, dst = sys.argv[1], sys.argv[2]
jobs = sys.argv[3:]
b = pcbnew.LoadBoard(src)
bb = b.GetBoardEdgesBoundingBox()
X0, Y0, X1, Y1 = mm(bb.GetLeft()), mm(bb.GetTop()), mm(bb.GetRight()), mm(bb.GetBottom())
NX, NY = int(math.ceil((X1 - X0) / G)), int(math.ceil((Y1 - Y0) / G))
N = NX * NY
print(f"grid {NX}x{NY} G={G}")

# ------------------------------------------------------------------ geometry snapshot
ITEMS = []  # (net, layers(tuple of 0/1), kind, geom, half)
for t in b.GetTracks():
    net = t.GetNetname()
    if t.GetClass() == "PCB_VIA":
        p = t.GetPosition()
        ITEMS.append((net, (0, 1), "c", (mm(p.x), mm(p.y)), mm(t.GetWidth(pcbnew.F_Cu)) / 2))
    else:
        L = t.GetLayer()
        if L not in LAYERS:
            continue
        s, e = t.GetStart(), t.GetEnd()
        ITEMS.append((net, (LAYERS.index(L),), "s", (mm(s.x), mm(s.y), mm(e.x), mm(e.y)), mm(t.GetWidth()) / 2))
PADS = {}
for fp in b.GetFootprints():
    for p in fp.Pads():
        lay = tuple(i for i, L in enumerate(LAYERS) if p.IsOnLayer(L))
        pos = p.GetPosition()
        cx, cy = mm(pos.x), mm(pos.y)
        pb = p.GetBoundingBox()
        w, h = mm(pb.GetWidth()), mm(pb.GetHeight())
        try:
            shp = p.GetShape(pcbnew.F_Cu)
        except TypeError:
            shp = p.GetShape()
        if shp == pcbnew.PAD_SHAPE_CIRCLE:
            geom = ("c", (cx, cy), max(w, h) / 2)
        else:
            geom = ("r", (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2), 0.0)
        net = p.GetNetname()
        if p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH:
            net = "<npth>"
            lay = (0, 1)
            geom = ("c", (cx, cy), max(mm(p.GetDrillSize().x), mm(p.GetDrillSize().y)) / 2)
        if lay:
            ITEMS.append((net, lay, geom[0], geom[1], geom[2]))
        PADS[f"{fp.GetReference()}.{p.GetNumber()}"] = (p, net, lay, geom)
for z in b.Zones():
    if z.GetIsRuleArea() and z.GetDoNotAllowTracks():
        zb = z.GetBoundingBox()
        r = max(mm(zb.GetWidth()), mm(zb.GetHeight())) / 2
        c = zb.GetCenter()
        lay = tuple(i for i, L in enumerate(LAYERS) if z.IsOnLayer(L))
        ITEMS.append(("<keepout>", lay, "c", (mm(c.x), mm(c.y)), r))


def dist_field(kind, geom, h, PX, PY):
    if kind == "s":
        x1, y1, x2, y2 = geom
        dx, dy = x2 - x1, y2 - y1
        L2 = dx * dx + dy * dy
        if L2 == 0:
            u = np.zeros_like(PX)
        else:
            u = np.clip(((PX - x1) * dx + (PY - y1) * dy) / L2, 0, 1)
        return np.hypot(x1 + u * dx - PX, y1 + u * dy - PY) - h
    if kind == "c":
        cx, cy = geom
        return np.hypot(PX - cx, PY - cy) - h
    rx1, ry1, rx2, ry2 = geom
    ddx = np.maximum(np.maximum(rx1 - PX, 0), PX - rx2)
    ddy = np.maximum(np.maximum(ry1 - PY, 0), PY - ry2)
    return np.hypot(ddx, ddy)


def item_bbox(kind, geom, h):
    if kind == "s":
        x1, y1, x2, y2 = geom
        return min(x1, x2) - h, min(y1, y2) - h, max(x1, x2) + h, max(y1, y2) + h
    if kind == "c":
        cx, cy = geom
        return cx - h, cy - h, cx + h, cy + h
    return geom


def window(x1, y1, x2, y2):
    ix0 = max(0, int((x1 - X0) / G) - 1); iy0 = max(0, int((y1 - Y0) / G) - 1)
    ix1 = min(NX - 1, int((x2 - X0) / G) + 1); iy1 = min(NY - 1, int((y2 - Y0) / G) + 1)
    xs = X0 + (np.arange(ix0, ix1 + 1) + 0.5) * G
    ys = Y0 + (np.arange(iy0, iy1 + 1) + 0.5) * G
    PX, PY = np.meshgrid(xs, ys)
    return ix0, iy0, ix1, iy1, PX, PY


def build_masks(net, tw, via_d):
    it, iv = CLR + tw / 2 + MARGIN, CLR + via_d / 2 + MARGIN
    mt = np.zeros((2, NY, NX), dtype=bool)
    mv = np.zeros((NY, NX), dtype=bool)
    for (n, lay, kind, geom, h) in ITEMS:
        if n == net:
            continue
        x1, y1, x2, y2 = item_bbox(kind, geom, h)
        ix0, iy0, ix1, iy1, PX, PY = window(x1 - iv, y1 - iv, x2 + iv, y2 + iv)
        if ix1 < ix0 or iy1 < iy0:
            continue
        d = dist_field(kind, geom, h, PX, PY)
        for L in lay:
            mt[L, iy0:iy1 + 1, ix0:ix1 + 1] |= d <= it
        mv[iy0:iy1 + 1, ix0:ix1 + 1] |= d <= iv
    # board edge
    for m, infl in ((mt[0], it), (mt[1], it), (mv, iv)):
        k = int(math.ceil((EDGE + infl - CLR) / G))
        m[:k, :] = True; m[-k:, :] = True; m[:, :k] = True; m[:, -k:] = True
    return mt, mv


def cell(x, y):
    return min(NX - 1, max(0, int((x - X0) / G))), min(NY - 1, max(0, int((y - Y0) / G)))


def cxy(ix, iy):
    return X0 + (ix + 0.5) * G, Y0 + (iy + 0.5) * G


# main GND fill (for gnd jobs)
MAIN = {}
for z in b.Zones():
    if z.GetIsRuleArea() or z.GetNetname() != "GND":
        continue
    for i, L in enumerate(LAYERS):
        if not z.IsOnLayer(L):
            continue
        ps = z.GetFilledPolysList(L)
        for k in range(ps.OutlineCount()):
            ol = ps.Outline(k)
            if abs(ol.Area()) / 1e12 > MAIN_AREA:
                one = pcbnew.SHAPE_POLY_SET(); one.AddOutline(ol)
                MAIN.setdefault(i, []).append(one)


def in_main(L, x, y, r):
    for ps in MAIN.get(L, []):
        if all(ps.Contains(pcbnew.VECTOR2I(MM(x + (r * math.cos(a) if k else 0)), MM(y + (r * math.sin(a) if k else 0))))
               for k, a in enumerate([0] + [j * math.pi / 4 for j in range(8)])):
            return True
    return False


def los(mt, L, x1, y1, x2, y2):
    n = max(2, int(math.hypot(x2 - x1, y2 - y1) / (G / 2)) + 1)
    xs = np.linspace(x1, x2, n); ys = np.linspace(y1, y2, n)
    ix = np.clip(((xs - X0) / G).astype(int), 0, NX - 1); iy = np.clip(((ys - Y0) / G).astype(int), 0, NY - 1)
    return not mt[L, iy, ix].any()


def rip(job):
    # rip:F|B:x1,y1,x2,y2  remove the track with these end points (either order)
    _, lay, coords = job.split(":")
    L = 0 if lay == "F" else 1
    x1, y1, x2, y2 = (float(v) for v in coords.split(","))
    n = 0
    for t in list(b.GetTracks()):
        if t.GetClass() == "PCB_VIA" or t.GetLayer() != LAYERS[L]:
            continue
        s, e = t.GetStart(), t.GetEnd()
        a = (mm(s.x), mm(s.y), mm(e.x), mm(e.y))
        if (math.hypot(a[0] - x1, a[1] - y1) < 0.02 and math.hypot(a[2] - x2, a[3] - y2) < 0.02) or \
           (math.hypot(a[0] - x2, a[1] - y2) < 0.02 and math.hypot(a[2] - x1, a[3] - y1) < 0.02):
            net = t.GetNetname()
            b.Remove(t)
            for k, it in enumerate(ITEMS):
                if it[0] == net and it[2] == "s" and it[1] == (L,) and \
                        max(abs(p - q) for p, q in zip(it[3], a)) < 1e-6:
                    del ITEMS[k]
                    break
            n += 1
            print(f"{job}: removed {net}")
            break
    if not n:
        print(f"{job}: not found")
    return n > 0


class FakePad:
    def __init__(self, x, y):
        self.p = pcbnew.VECTOR2I(MM(x), MM(y))

    def GetPosition(self):
        return self.p


def route(job):
    kind = job.split(":")[0]
    if kind == "rip":
        return rip(job)
    if kind == "pt":
        # pt:NET:F|B:x1,y1:F|B:x2,y2  route NET from a point on one layer to a point on a layer
        _, net, la_, p1, lb_, p2 = job.split(":")
        x1, y1 = (float(v) for v in p1.split(","))
        x2, y2 = (float(v) for v in p2.split(","))
        pa = FakePad(x1, y1)
        la = (0 if la_ == "F" else 1,)
        lb = (0 if lb_ == "F" else 1,)
        ga = ("c", (x1, y1), 0.08)
        gb = ("c", (x2, y2), 0.08)
        tw, via_d, via_h = 0.3, 0.7, 0.35
        kind = "sig"
    elif kind == "sig":
        _, a, bpad = job.split(":")
        pa, net, la, ga = PADS[a]
        pb_, netb, lb, gb = PADS[bpad]
        assert net == netb, (net, netb)
        tw, via_d, via_h = 0.3, 0.7, 0.35
    else:
        _, a = job.split(":")
        pa, net, la, ga = PADS[a]
        tw, via_d, via_h = GND_TW, 0.8, 0.4
    mt, mv = build_masks(net, tw, via_d)
    # free the cells inside the source pad (and target pad) so the search can leave/enter them
    def pad_cells(geom, lay):
        k_, g_, h_ = geom
        x1, y1, x2, y2 = item_bbox(k_, g_, h_)
        ix0, iy0, ix1, iy1, PX, PY = window(x1, y1, x2, y2)
        d = dist_field(k_, g_, h_, PX, PY)
        out = set()
        for L in lay:
            for (yy, xx) in zip(*np.nonzero(d <= 0)):
                out.add((L, ix0 + xx, iy0 + yy))
        return out
    src_cells = pad_cells(ga, la)
    for (L, ix, iy) in src_cells:
        mt[L, iy, ix] = False
    tgt = set()
    if kind == "sig":
        tgt = pad_cells(gb, lb)
        for (L, ix, iy) in tgt:
            mt[L, iy, ix] = False
        tx, ty = gb[1][0] if gb[0] == "c" else ((gb[1][0] + gb[1][2]) / 2), gb[1][1] if gb[0] == "c" else ((gb[1][1] + gb[1][3]) / 2)
    else:
        # GND: other GND pads (not listed as cut off) and GND vias also count as the plane
        excl = set(os.environ.get("MZ_EXCL", "").split(",")) | {a}
        for name, (p_, n_, lay_, g_) in PADS.items():
            if n_ == "GND" and name not in excl:
                tgt |= pad_cells(g_, lay_)
        for (n_, lay_, k_, g_, h_) in ITEMS:
            if n_ == "GND" and k_ == "c" and lay_ == (0, 1) and h_ < 0.6 and not any(math.hypot(g_[0] - x, g_[1] - y) < 0.05 for x, y in EXVIA):
                tgt |= pad_cells((k_, g_, h_), lay_)
        tgt -= src_cells
        for (L, ix, iy) in tgt:
            mt[L, iy, ix] = False
    mtb = [mt[0].tobytes(), mt[1].tobytes()]
    mvb = mv.tobytes()
    sx, sy = mm(pa.GetPosition().x), mm(pa.GetPosition().y)
    six, siy = cell(sx, sy)
    gsc = {}
    par = {}
    heap = []
    for L in la:
        s = L * N + siy * NX + six
        gsc[s] = 0.0; par[s] = -1
        heapq.heappush(heap, (0.0, 0.0, s))
    D8 = [(1, 0, G), (-1, 0, G), (0, 1, G), (0, -1, G), (1, 1, G * 1.41421), (1, -1, G * 1.41421), (-1, 1, G * 1.41421), (-1, -1, G * 1.41421)]
    goal = None
    exp = 0
    closed = bytearray(2 * N)
    while heap:
        f, g, s = heapq.heappop(heap)
        if closed[s]:
            continue
        closed[s] = 1
        exp += 1
        if exp > MAX_EXP:
            break
        L, rem = divmod(s, N)
        iy, ix = divmod(rem, NX)
        if kind == "sig":
            if (L, ix, iy) in tgt:
                goal = s; break
        else:
            if (L, ix, iy) in tgt:
                goal = s; break
            if (L, ix, iy) not in src_cells:
                x, y = cxy(ix, iy)
                if math.hypot(x - sx, y - sy) > 1.2 and in_main(L, x, y, tw / 2 + 0.3):
                    goal = s; break
        m = mtb[L]
        for dx, dy, c in D8:
            jx, jy = ix + dx, iy + dy
            if jx < 0 or jy < 0 or jx >= NX or jy >= NY:
                continue
            r2 = jy * NX + jx
            if m[r2]:
                continue
            if dx and dy and (m[iy * NX + jx] or m[jy * NX + ix]):
                continue
            t = L * N + r2
            ng = g + c
            if ng < gsc.get(t, 1e18):
                gsc[t] = ng; par[t] = s
                if kind == "sig":
                    x, y = cxy(jx, jy)
                    hh = math.hypot(x - tx, y - ty)
                else:
                    hh = 0.0
                heapq.heappush(heap, (ng + hh, ng, t))
        # via
        if not mvb[rem]:
            t = (1 - L) * N + rem
            ng = g + VIA_COST
            if ng < gsc.get(t, 1e18):
                gsc[t] = ng; par[t] = s
                hh = 0.0
                if kind == "sig":
                    x, y = cxy(ix, iy)
                    hh = math.hypot(x - tx, y - ty)
                heapq.heappush(heap, (ng + hh, ng, t))
    if goal is None:
        print(f"{job}: no route (expanded {exp})")
        return None
    path = []
    s = goal
    while s != -1:
        L, rem = divmod(s, N); iy, ix = divmod(rem, NX)
        path.append((L, ix, iy)); s = par[s]
    path.reverse()
    # split into runs per layer
    runs, vias = [], []
    cur = [path[0]]
    for p in path[1:]:
        if p[0] != cur[-1][0]:
            runs.append(cur); vias.append(cxy(p[1], p[2])); cur = [p]
        else:
            cur.append(p)
    runs.append(cur)
    segs = []
    total = 0.0
    for ri, run in enumerate(runs):
        L = run[0][0]
        pts = [cxy(ix, iy) for (_, ix, iy) in run]
        if ri == 0:
            pts[0] = (sx, sy)
        # string pulling
        out = [pts[0]]
        i = 0
        while i < len(pts) - 1:
            j = len(pts) - 1
            lo = i + 1
            # largest j with line of sight (scan down in coarse steps then refine)
            step = max(1, (j - i) // 16)
            while j > lo and not los(mt, L, pts[i][0], pts[i][1], pts[j][0], pts[j][1]):
                j -= step
                if j <= lo:
                    j = lo
                    break
            while j + 1 < len(pts) and los(mt, L, pts[i][0], pts[i][1], pts[j + 1][0], pts[j + 1][1]):
                j += 1
            out.append(pts[j]); i = j
        for (x1, y1), (x2, y2) in zip(out, out[1:]):
            segs.append((L, x1, y1, x2, y2)); total += math.hypot(x2 - x1, y2 - y1)
    netinfo = b.GetNetInfo().GetNetItem(net)
    for (L, x1, y1, x2, y2) in segs:
        t = pcbnew.PCB_TRACK(b)
        t.SetStart(pcbnew.VECTOR2I(MM(x1), MM(y1))); t.SetEnd(pcbnew.VECTOR2I(MM(x2), MM(y2)))
        t.SetWidth(MM(tw)); t.SetLayer(LAYERS[L]); t.SetNet(netinfo)
        b.Add(t)
    for (x, y) in vias:
        v = pcbnew.PCB_VIA(b)
        v.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
        v.SetWidth(MM(via_d)); v.SetDrill(MM(via_h)); v.SetNet(netinfo)
        v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
        b.Add(v)
    # register new copper as obstacles for later jobs
    for (L, x1, y1, x2, y2) in segs:
        ITEMS.append((net, (L,), "s", (x1, y1, x2, y2), tw / 2))
    for (x, y) in vias:
        ITEMS.append((net, (0, 1), "c", (x, y), via_d / 2))
    print(f"{job}: {net} {len(segs)} segs {total:.1f} mm, vias {len(vias)} (expanded {exp})")
    return True


def gnd_auto():
    """route one pad of every GND cluster that KiCad does not see joined to the main cluster"""
    b.BuildConnectivity()
    conn = b.GetConnectivity()
    gv = [t for t in b.GetTracks() if t.GetClass() == "PCB_VIA" and t.GetNetname() == "GND"]
    best = set()
    for v in gv[:40]:
        ids = set(it.m_Uuid.AsString() for it in conn.GetConnectedItems(v))
        if len(ids) > len(best):
            best = ids
    dis = {}
    for name, (p, n, lay, g) in PADS.items():
        if n == "GND" and p.m_Uuid.AsString() not in best:
            dis[name] = p
    os.environ["MZ_EXCL"] = ",".join(dis)
    seen, clusters = set(), []
    for name, p in dis.items():
        if name in seen:
            continue
        ids = set(it.m_Uuid.AsString() for it in conn.GetConnectedItems(p))
        cl = [nm for nm, q in dis.items() if q.m_Uuid.AsString() in ids or nm == name]
        seen |= set(cl)
        clusters.append(cl)
    print(f"gnd:auto: {len(dis)} pads in {len(clusters)} cut-off clusters: {clusters}")
    global GND_TW, MARGIN
    n = 0
    for cl in clusters:
        # second try with a 0.3 mm track and the bare 0.2 mm clearance (gap between two 1.7 mm pads)
        for tw, mg in ((GND_TW, MARGIN), (0.3, 0.02)):
            keep = GND_TW, MARGIN
            GND_TW, MARGIN = tw, mg
            hit = False
            for name in cl:
                if route("gnd:" + name):
                    hit = True
                    break
            GND_TW, MARGIN = keep
            if hit:
                n += 1
                break
    return n


ok = 0
for jb in jobs:
    if jb == "gnd:auto":
        ok += gnd_auto()
    elif route(jb):
        ok += 1
b.Save(dst)
print(f"saved {dst}: {ok}/{len(jobs)} routed")
