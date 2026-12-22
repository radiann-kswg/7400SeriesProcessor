"""Rough DC resistance of the GND copper from the entrance pad to each slot connector (2-layer grid model).
usage: cu_dump.py board.kicad_pcb NET G out.npz   (geometry part; solve with cu_solve.py)
Model: 35 um copper (0.49 mOhm/sq) on F.Cu and B.Cu, fill + GND tracks + GND pads; vias and GND
through-hole pads join the layers (0.9 mOhm each). The slot's GND pads are tied together (the card's
own GND) and grounded; 1 A enters at the entrance pad. Result = entrance voltage / 1 A."""
import sys, math
import numpy as np
import pcbnew

mm, MM = pcbnew.ToMM, pcbnew.FromMM
b = pcbnew.LoadBoard(sys.argv[1])
NET = sys.argv[2]
G = float(sys.argv[3]) if len(sys.argv) > 3 else 0.4
RS = 1.72e-8 / 35e-6          # ohm per square
GC = 1.0 / RS                  # S between neighbouring cells
GV = 1.0 / 0.9e-3              # S per via / pad barrel
bb = b.GetBoardEdgesBoundingBox()
X0, Y0 = mm(bb.GetLeft()), mm(bb.GetTop())
NX, NY = int(math.ceil(mm(bb.GetWidth()) / G)), int(math.ceil(mm(bb.GetHeight()) / G))
C = np.zeros((2, NY, NX), bool)      # copper
V = np.zeros((NY, NX), np.float64)   # layer-to-layer conductance at a cell
LAY = (pcbnew.F_Cu, pcbnew.B_Cu)
ys = Y0 + (np.arange(NY) + 0.5) * G
xs = X0 + (np.arange(NX) + 0.5) * G


def fill_poly(mask, px, py):
    """even-odd scanline fill of one simple polygon (mm coords)"""
    x1, y1 = px, py
    x2, y2 = np.roll(px, -1), np.roll(py, -1)
    lo, hi = np.minimum(y1, y2), np.maximum(y1, y2)
    r0 = max(0, int((py.min() - Y0) / G) - 1); r1 = min(NY - 1, int((py.max() - Y0) / G) + 1)
    for r in range(r0, r1 + 1):
        y = ys[r]
        sel = (lo <= y) & (hi > y)
        if not sel.any():
            continue
        xi = x1[sel] + (y - y1[sel]) * (x2[sel] - x1[sel]) / (y2[sel] - y1[sel])
        xi.sort()
        for a, c in zip(xi[0::2], xi[1::2]):
            c0 = max(0, int(math.ceil((a - X0) / G - 0.5))); c1 = min(NX - 1, int(math.floor((c - X0) / G - 0.5)))
            if c1 >= c0:
                mask[r, c0:c1 + 1] = True


for z in b.Zones():
    if z.GetIsRuleArea() or z.GetNetname() != NET:
        continue
    for li, L in enumerate(LAY):
        if not z.IsOnLayer(L):
            continue
        ps = z.GetFilledPolysList(L)
        for i in range(ps.OutlineCount()):
            ol = ps.Outline(i)
            n = ol.PointCount()
            pts = np.array([(ol.CPoint(k).x, ol.CPoint(k).y) for k in range(n)], float) / 1e6
            fill_poly(C[li], pts[:, 0], pts[:, 1])


def stamp_disc(li_list, x, y, r, via=False):
    c0 = max(0, int((x - r - X0) / G)); c1 = min(NX - 1, int((x + r - X0) / G) + 1)
    r0 = max(0, int((y - r - Y0) / G)); r1 = min(NY - 1, int((y + r - Y0) / G) + 1)
    PX, PY = np.meshgrid(xs[c0:c1 + 1], ys[r0:r1 + 1])
    m = np.hypot(PX - x, PY - y) <= max(r, G * 0.6)
    for li in li_list:
        C[li, r0:r1 + 1, c0:c1 + 1] |= m
    if via:
        k = max(1, m.sum())
        V[r0:r1 + 1, c0:c1 + 1] += m * (GV / k)
    return (r0, r1, c0, c1, m)


for t in b.GetTracks():
    if t.GetNetname() != NET:
        continue
    if t.GetClass() == "PCB_VIA":
        p = t.GetPosition()
        stamp_disc((0, 1), mm(p.x), mm(p.y), mm(t.GetWidth(pcbnew.F_Cu)) / 2, via=True)
        continue
    li = LAY.index(t.GetLayer())
    s, e = t.GetStart(), t.GetEnd()
    x1, y1, x2, y2 = mm(s.x), mm(s.y), mm(e.x), mm(e.y)
    n = max(1, int(math.hypot(x2 - x1, y2 - y1) / (G / 2)))
    for k in range(n + 1):
        stamp_disc((li,), x1 + (x2 - x1) * k / n, y1 + (y2 - y1) * k / n, mm(t.GetWidth()) / 2)

pads = {}
for fp in b.GetFootprints():
    for p in fp.Pads():
        if p.GetNetname() != NET:
            continue
        pos = p.GetPosition()
        r = mm(p.GetBoundingBox().GetWidth()) / 2
        lis = tuple(i for i, L in enumerate(LAY) if p.IsOnLayer(L))
        geo = stamp_disc(lis, mm(pos.x), mm(pos.y), r, via=(len(lis) == 2))
        pads.setdefault(fp.GetReference(), []).append((p.GetNumber(), geo, lis))

print(f"grid {NX}x{NY} G={G} copper cells F {C[0].sum()} B {C[1].sum()}")

names, rows = [], []
for ref, lst in pads.items():
    for (num, (r0, r1, c0, c1, m), lis) in lst:
        k = len(names); names.append(f"{ref}.{num}")
        rr, cc = np.nonzero(m)
        for li in lis:
            rows.append(np.stack([np.full(len(rr), k), np.full(len(rr), li), rr + r0, cc + c0], 1))
np.savez_compressed(sys.argv[4], C=C, V=V, G=G, names=np.array(names), cells=np.concatenate(rows))
print("saved", sys.argv[4], len(names), "pads")