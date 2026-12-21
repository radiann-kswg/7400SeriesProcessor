"""Restore net classes and file names in hw/cards/<card>/pcb/<card>.kicad_pro.
python.exe fix_pro.py <card.kicad_pro>"""
import sys, os, json, copy
p = sys.argv[1]
card = os.path.splitext(os.path.basename(p))[0]
d = json.load(open(p, encoding="utf-8"))
d["meta"]["filename"] = card + ".kicad_pro"
ns = d["net_settings"]
default = [c for c in ns["classes"] if c["name"] == "Default"][0]
default.update({"track_width": 0.3, "clearance": 0.2, "via_diameter": 0.7, "via_drill": 0.35})
pwr = copy.deepcopy(default)
pwr.update({"name": "PWR", "track_width": 0.6, "clearance": 0.2, "via_diameter": 0.8, "via_drill": 0.4, "priority": 0})
ns["classes"] = [default, pwr]
ns["netclass_patterns"] = [{"netclass": "PWR", "pattern": "VCC"}, {"netclass": "PWR", "pattern": "GND"}]
d["sheets"] = []
if isinstance(d.get("schematic"), dict):
    d["schematic"]["top_level_sheets"] = []
json.dump(d, open(p, "w", encoding="utf-8", newline="\n"), indent=2, ensure_ascii=False)
open(p, "a", encoding="utf-8", newline="\n").write("\n")
print(card, "ok", [c["name"] for c in ns["classes"]])
