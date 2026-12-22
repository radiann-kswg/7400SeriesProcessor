"""母板の試作版に .kicad_pro を作り、ネットクラス（既定 0.3 mm、PWR = VCC・GND）を入れる。
.kicad_pcb だけでは線幅の設定が残らず、DSN が 0.2 mm になるため（Codex 07:0x の指摘）。
KiCad の python で実行: python make_pro.py <REV> <PWR の線幅 mm>。雛形は同じフォルダの *_routed.kicad_pro。"""
import sys, os, json, copy, glob
HERE = os.path.dirname(os.path.abspath(__file__))
rev, pw = sys.argv[1], float(sys.argv[2])
tpl = sorted(glob.glob(os.path.join(HERE, "*_routed.kicad_pro")))[0]
for s in "LR":
    name = f"main_{s}_{rev}"
    d = json.load(open(tpl, encoding="utf-8"))
    d["meta"]["filename"] = name + ".kicad_pro"
    ns = d["net_settings"]
    default = [c for c in ns["classes"] if c["name"] == "Default"][0]
    default.update({"track_width": 0.3, "clearance": 0.2, "via_diameter": 0.7, "via_drill": 0.35})
    pwr = copy.deepcopy(default)
    pwr.update({"name": "PWR", "track_width": pw, "clearance": 0.2, "via_diameter": 0.8, "via_drill": 0.4, "priority": 0})
    ns["classes"] = [default, pwr]
    ns["netclass_patterns"] = [{"netclass": "PWR", "pattern": "VCC"}, {"netclass": "PWR", "pattern": "GND"}]
    out = os.path.join(HERE, name + ".kicad_pro")
    json.dump(d, open(out, "w", encoding="utf-8", newline="\n"), indent=2, ensure_ascii=False)
    print(name, "PWR", pw, "->", os.path.basename(out))
