"""hw/cards/<card>/pcb/<card>.kicad_pcb から、ORDER.md に書く寸法と部品の一覧を parts.json に出す。
python.exe dump_parts.py alu8 ram ..."""
import json, os, sys, pcbnew
here = os.path.dirname(os.path.abspath(__file__))
hw = os.path.normpath(os.path.join(here, "..", ".."))
out = {}
for c in sys.argv[1:]:
    b = pcbnew.LoadBoard(os.path.join(hw, "cards", c, "pcb", c + ".kicad_pcb"))
    bb = b.GetBoardEdgesBoundingBox()
    rows = []
    for fp in b.GetFootprints():
        rows.append({"ref": fp.GetReference(), "value": fp.GetValue(), "fp": str(fp.GetFPID().GetUniStringLibId()),
                     "x": round(pcbnew.ToMM(fp.GetPosition().x) - 100, 2), "y": round(pcbnew.ToMM(fp.GetPosition().y) - 100, 2)})
    out[c] = {"w": round(pcbnew.ToMM(bb.GetWidth()) - 0.1, 1), "h": round(pcbnew.ToMM(bb.GetHeight()) - 0.1, 1),
              "vias": sum(1 for t in b.GetTracks() if t.Type() == pcbnew.PCB_VIA_T), "parts": rows}
json.dump(out, open(os.path.join(here, "parts.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("ok", list(out))
