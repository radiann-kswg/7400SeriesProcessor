"""pad_fix.py in.kicad_pcb out.kicad_pcb JOB [JOB ...]
  nofill:REF.PAD:F|B  keep the GND fill away from the pad on one layer (the pad must be tied to GND on the other)
  unstub:REF.PAD      delete the unlocked GND tracks that start at the pad (before routing it again with maze.py)"""
import sys, math, pcbnew
mm, MM = pcbnew.ToMM, pcbnew.FromMM
b = pcbnew.LoadBoard(sys.argv[1])
for job in sys.argv[3:]:
    kind, pad, *rest = job.split(":")
    ref, num = pad.split(".")
    p = [q for q in b.FindFootprintByReference(ref).Pads() if q.GetNumber() == num][0]
    x, y = mm(p.GetPosition().x), mm(p.GetPosition().y)
    if kind == "nofill":
        z = pcbnew.ZONE(b)
        z.SetIsRuleArea(True)
        z.SetDoNotAllowZoneFills(True)
        z.SetDoNotAllowTracks(False); z.SetDoNotAllowVias(False); z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False)
        z.SetLayer(pcbnew.F_Cu if rest[0] == "F" else pcbnew.B_Cu); z.SetZoneName(f"no fill {pad}")
        o = z.Outline(); o.NewOutline()
        rr = mm(p.GetBoundingBox().GetWidth()) / 2 + 0.4
        for k in range(24):
            o.Append(MM(x + rr * math.cos(k * math.pi / 12)), MM(y + rr * math.sin(k * math.pi / 12)))
        b.Add(z); print("nofill", pad, rest[0])
    else:
        hit = [t for t in b.GetTracks() if t.GetClass() != "PCB_VIA" and t.GetNetname() == "GND" and not t.IsLocked()
               and any(math.hypot(mm(q.x) - x, mm(q.y) - y) < 0.02 for q in (t.GetStart(), t.GetEnd()))]
        for t in hit: b.Delete(t)
        print("unstub", pad, len(hit))
b.Save(sys.argv[2])
