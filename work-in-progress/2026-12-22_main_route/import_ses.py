"""SES を取り込み、別名で保存する。元の main_X_<REV><SUF>.kicad_pcb は変えない。KiCad の python で実行
（CCP_REV で版、既定 T1。CCP_SUF で元の板の接尾辞、例 _vcc。SES は main_X_<REV><SUF>.ses）。"""
import os, pcbnew
HERE = os.path.dirname(os.path.abspath(__file__))
REV = os.environ.get("CCP_REV", "T1")
SUF = os.environ.get("CCP_SUF", "")
for s in os.environ.get("CCP_SIDES", "LR"):
    b = pcbnew.LoadBoard(os.path.join(HERE, f"main_{s}_{REV}{SUF}.kicad_pcb"))
    vcc0 = sum(1 for t in b.GetTracks() if t.GetNetname() == "VCC")
    ok = pcbnew.ImportSpecctraSES(b, os.path.join(HERE, f"main_{s}_{REV}{SUF}.ses"))
    out = os.path.join(HERE, f"main_{s}_{REV}_routed.kicad_pcb")
    vcc1 = sum(1 for t in b.GetTracks() if t.GetNetname() == "VCC")
    b.Save(out)
    print(s, "import", ok, "tracks", len(b.GetTracks()), f"VCC {vcc0} -> {vcc1}", "->", os.path.basename(out))
