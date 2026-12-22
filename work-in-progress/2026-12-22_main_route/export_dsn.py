"""DSN を書き出す。CCP_REV で版、CCP_SUF で元の板の接尾辞（例 _vcc）を選ぶ。.kicad_pro が同じ名前で要る（線幅の設定）"""
import os, pcbnew
REV = os.environ.get("CCP_REV", "T1")
SUF = os.environ.get("CCP_SUF", "")
for s in ("L", "R"):
    b = pcbnew.LoadBoard(f"main_{s}_{REV}{SUF}.kicad_pcb")
    print(s, pcbnew.ExportSpecctraDSN(b, f"main_{s}_{REV}{SUF}.dsn"))
