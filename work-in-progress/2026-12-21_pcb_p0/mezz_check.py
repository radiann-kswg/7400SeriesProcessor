"""io の J3 と支持穴 H5〜H8 が、重ねるカード（reg8_574）の J1 と支柱の穴 H1〜H4 に合うかを照合する。
python.exe mezz_check.py <io.kicad_pcb> <reg8_574.kicad_pcb>
どちらも上面視。カードの J1 は裏から挿すが、パッドの並びは上面視なので、鏡像にせずそのまま重ねる。"""
import sys, pcbnew
def load(path):
    b = pcbnew.LoadBoard(path)
    return {f.GetReference(): f for f in b.GetFootprints()}
def pads(fp):
    return {p.GetNumber(): (pcbnew.ToMM(p.GetPosition().x), pcbnew.ToMM(p.GetPosition().y)) for p in fp.Pads()}
def pos(fp):
    return pcbnew.ToMM(fp.GetPosition().x), pcbnew.ToMM(fp.GetPosition().y)
io, card = load(sys.argv[1]), load(sys.argv[2])
j3, j1 = pads(io["J3"]), pads(card["J1"])
dx, dy = j3["1"][0] - j1["1"][0], j3["1"][1] - j1["1"][1]
worst = 0.0
for n in sorted(j1, key=int):
    e = max(abs(j3[n][0] - j1[n][0] - dx), abs(j3[n][1] - j1[n][1] - dy)); worst = max(worst, e)
hw = 0.0
for a, b in (("H5", "H1"), ("H6", "H2"), ("H7", "H3"), ("H8", "H4")):
    pa, pb = pos(io[a]), pos(card[b])
    hw = max(hw, abs(pa[0] - pb[0] - dx), abs(pa[1] - pb[1] - dy))
# 180 度回して重ねたとき（逆差し）に J1 が J3 に重なるか
cx = sum(pos(card[h])[0] for h in ("H1", "H2", "H3", "H4")) / 4; cy = sum(pos(card[h])[1] for h in ("H1", "H2", "H3", "H4")) / 4
rev = min(abs((2 * cx - j1[n][0]) - j1[m][0]) + abs((2 * cy - j1[n][1]) - j1[m][1]) for n in j1 for m in j1)
print(f"mezz: pins {len(j1)} worst pad offset {worst:.3f} mm, holes worst offset {hw:.3f} mm, reversed nearest pad distance {rev:.2f} mm")
sys.exit(0 if worst < 0.005 and hw < 0.005 else 1)
