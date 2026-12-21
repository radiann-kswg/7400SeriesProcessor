"""回路図から出したネットリスト（kicadxml）と基板のパッドの接続を突き合わせる。
python.exe parity.py <netlist.xml> <board.kicad_pcb>
回路図の Footprint は空のままなので、KiCad の parity の代わりに部品と端子ごとのネット名を比べる。"""
import sys
import xml.etree.ElementTree as ET
import pcbnew

xml_path, pcb_path = sys.argv[1:3]
root = ET.parse(xml_path).getroot()
sch_parts = {c.get("ref"): c.findtext("value") for c in root.iter("comp")}
sch = {}
for net in root.iter("net"):
    name = net.get("name").lstrip("/")
    nodes = net.findall("node")
    for n in nodes:
        sch[(n.get("ref"), n.get("pin"))] = "" if (name.startswith("unconnected-") or len(nodes) == 1) else name

board = pcbnew.LoadBoard(pcb_path)
brd = {}
brd_parts = {}
for fp in board.GetFootprints():
    ref = fp.GetReference()
    if ref.startswith("H") or (fp.GetAttributes() & pcbnew.FP_BOARD_ONLY):
        continue  # 支柱の穴と、基板専用の図形（io の 8 極 DIP スイッチの外形）は回路図に無い
    brd_parts[ref] = fp.GetValue()
    for p in fp.Pads():
        brd[(ref, p.GetNumber())] = p.GetNetname().lstrip("/")
# 1 端子だけのネットは基板では無名でもよい
for k, v in list(brd.items()):
    if v.startswith("unconnected-"):
        brd[k] = ""

errs = []
for r in sorted(set(sch_parts) ^ set(brd_parts)):
    errs.append(f"部品の過不足 {r}")
for r in sorted(set(sch_parts) & set(brd_parts)):
    if sch_parts[r] != brd_parts[r]:
        errs.append(f"値の違い {r}: {sch_parts[r]} / {brd_parts[r]}")
for k in sorted(set(sch) | set(brd)):
    a, b = sch.get(k), brd.get(k)
    if k[0] not in brd_parts or k[0] not in sch_parts:
        continue
    if (a or "") != (b or ""):
        errs.append(f"端子 {k[0]}.{k[1]}: 回路図 {a!r} / 基板 {b!r}")
print(f"parts {len(brd_parts)} pads {len(brd)} mismatches {len(errs)}")
for e in errs[:40]:
    print(" ", e)
sys.exit(1 if errs else 0)
