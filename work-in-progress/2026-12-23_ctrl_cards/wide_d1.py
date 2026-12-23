"""clk の D1（RGB LED、仮の外形）の穴の並びとランドを広げた写しを作る。審査前の基板用で、製造に使わない。
KiCad の python.exe wide_d1.py <元.kicad_pcb> <先.kicad_pcb> <穴の並び> <穴> <ランドの幅>   （採用値は 1.50 0.90 1.30。ランドの長さ 1.80 mm と列の中心は変えない）"""
import shutil, sys
import pcbnew

src, out = sys.argv[1:3]
pitch, drill, width = map(float, sys.argv[3:6])
MM = pcbnew.FromMM
shutil.copy(src, out)                      # 元の .kicad_dru を読ませない（塗り直しで面の間隔が縮む）
b = pcbnew.LoadBoard(out)
f = b.FindFootprintByReference("D1")
pads = sorted(f.Pads(), key=lambda p: int(p.GetNumber()))
assert len(pads) == 4
pos = [p.GetPosition() for p in pads]
c = pcbnew.VECTOR2I(sum(p.x for p in pos) // 4, sum(p.y for p in pos) // 4)
d = pos[3] - pos[0]
L = (d.x ** 2 + d.y ** 2) ** .5
for k, p in enumerate(pads):
    s = MM(pitch) * (k - 1.5) / L
    p.SetPosition(pcbnew.VECTOR2I(int(c.x + d.x * s), int(c.y + d.y * s)))
    p.SetDrillSize(pcbnew.VECTOR2I(MM(drill), MM(drill)))
    p.SetSize(pcbnew.VECTOR2I(MM(width), MM(1.8)))
f.SetFPIDAsString(f"LED_RGB_P{pitch}_D{drill}W{width}")
b.BuildConnectivity()
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
pcbnew.SaveBoard(out, b)
