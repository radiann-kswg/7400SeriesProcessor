"""near.py board REF.PAD radius: list copper near a pad (absolute coordinates, mm)"""
import sys, math
import pcbnew
b = pcbnew.LoadBoard(sys.argv[1]); mm = pcbnew.ToMM
for spec in sys.argv[3:]:
    ref, num = spec.split(".")
    p = [q for q in b.FindFootprintByReference(ref).Pads() if q.GetNumber() == num][0]
    x, y = mm(p.GetPosition().x), mm(p.GetPosition().y); R = float(sys.argv[2])
    print(f"== {spec} [{p.GetNetname()}] ({x:.2f},{y:.2f}) dia {mm(p.GetSize().x):.2f}")
    for f in b.GetFootprints():
        for q in f.Pads():
            qx, qy = mm(q.GetPosition().x), mm(q.GetPosition().y)
            if math.hypot(qx - x, qy - y) < R and q is not p:
                print(f"  pad {f.GetReference()}.{q.GetNumber()} {q.GetNetname()} ({qx:.2f},{qy:.2f})")
    for t in b.GetTracks():
        s, e = t.GetStart(), t.GetEnd()
        ax, ay, bx, by = mm(s.x), mm(s.y), mm(e.x), mm(e.y)
        L2 = (bx-ax)**2 + (by-ay)**2
        u = 0 if L2 == 0 else max(0, min(1, ((x-ax)*(bx-ax) + (y-ay)*(by-ay))/L2))
        d = math.hypot(ax+u*(bx-ax)-x, ay+u*(by-ay)-y)
        if d < R:
            k = "via" if t.GetClass() == "PCB_VIA" else ("F" if t.GetLayer() == pcbnew.F_Cu else "B")
            print(f"  {k} {t.GetNetname()} ({ax:.2f},{ay:.2f})-({bx:.2f},{by:.2f}) w{mm(t.GetWidth()) if k!='via' else 0:.2f} d{d:.2f}{' locked' if t.IsLocked() else ''}")
