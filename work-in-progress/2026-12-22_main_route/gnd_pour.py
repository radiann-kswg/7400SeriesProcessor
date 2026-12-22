"""T2: 配線済みの板に GND の面（表・裏）を張り、両面に面がある所へつなぎのビアを打つ。
使い方: CCP_REV=T2 python gnd_pour.py L|R [ビアの間隔 mm]
入力 main_<side>_<REV>_routed.kicad_pcb、出力 main_<side>_<REV>_pour.kicad_pcb"""
import os, sys, math, pcbnew
REV = os.environ.get("CCP_REV", "T2")
side = sys.argv[1]
PITCH = float(sys.argv[2]) if len(sys.argv) > 2 else 5.0
here = os.path.dirname(os.path.abspath(__file__))
b = pcbnew.LoadBoard(os.path.join(here, f"main_{side}_{REV}_routed.kicad_pcb"))
MM = pcbnew.FromMM; mm = pcbnew.ToMM
gnd = b.FindNet("GND")
bb = b.GetBoardEdgesBoundingBox()
X0, Y0, X1, Y1 = mm(bb.GetLeft()), mm(bb.GetTop()), mm(bb.GetRight()), mm(bb.GetBottom())

def make_zone(layer):
    z = pcbnew.ZONE(b)
    z.SetLayer(layer); z.SetNet(gnd); z.SetZoneName(f"GND {b.GetLayerName(layer)}")
    # 端子の列の間に信号が通るので、間隔と最小幅を規則の下限近くまで詰め、熱逃げの足は 1 本でもよい（.kicad_dru）
    z.SetLocalClearance(MM(0.25)); z.SetMinThickness(MM(0.2))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
    z.SetThermalReliefGap(MM(0.25)); z.SetThermalReliefSpokeWidth(MM(0.4))
    # 最初は島を残して張り、島にもつなぎのビアを打つ。最後に島を消す設定で張り直す
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_NEVER)
    o = z.Outline(); o.NewOutline()
    for (x, y) in ((X0, Y0), (X1, Y0), (X1, Y1), (X0, Y1)):
        o.Append(MM(x), MM(y))
    b.Add(z)
    return z

zones = [make_zone(pcbnew.F_Cu), make_zone(pcbnew.B_Cu)]
filler = pcbnew.ZONE_FILLER(b)
filler.Fill(b.Zones())

def solid(z, layer, x, y, r):
    if not z.HitTestFilledArea(layer, pcbnew.VECTOR2I(MM(x), MM(y))):
        return False
    for k in range(12):
        a = 2 * math.pi * k / 12
        if not z.HitTestFilledArea(layer, pcbnew.VECTOR2I(MM(x + r * math.cos(a)), MM(y + r * math.sin(a)))):
            return False
    return True

# つなぎのビア: 両面とも半径 0.75 mm（ビア 0.8 の外側に 0.35）が面の中に入る格子点
n = 0
y = Y0 + PITCH / 2
while y < Y1:
    x = X0 + PITCH / 2
    while x < X1:
        if solid(zones[0], pcbnew.F_Cu, x, y, 0.75) and solid(zones[1], pcbnew.B_Cu, x, y, 0.75):
            v = pcbnew.PCB_VIA(b)
            v.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
            v.SetWidth(MM(0.8)); v.SetDrill(MM(0.4)); v.SetNet(gnd)
            v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
            b.Add(v); n += 1
        x += PITCH
    y += PITCH
# 格子に当たらなかった島: 両面に面がある点を 0.5 mm 刻みで探し、島ごとに 1 個打つ
vias_now = [t for t in b.GetTracks() if t.GetClass() == "PCB_VIA" and t.GetNetname() == "GND"]
n2 = 0
for zi, L in ((0, pcbnew.F_Cu), (1, pcbnew.B_Cu)):
    ps = zones[zi].GetFilledPolysList(L)
    for i in range(ps.OutlineCount()):
        ol = ps.Outline(i)
        if abs(ol.Area()) / 1e12 < 3.0:
            continue
        one = pcbnew.SHAPE_POLY_SET(); one.AddOutline(ol)
        if any(one.Contains(v.GetPosition()) for v in vias_now):
            continue
        obb = ol.BBox()
        placed = False
        yy = mm(obb.GetTop()) + 0.25
        while yy < mm(obb.GetBottom()) and not placed:
            xx = mm(obb.GetLeft()) + 0.25
            while xx < mm(obb.GetRight()):
                if one.Contains(pcbnew.VECTOR2I(MM(xx), MM(yy))) and \
                        solid(zones[0], pcbnew.F_Cu, xx, yy, 0.75) and solid(zones[1], pcbnew.B_Cu, xx, yy, 0.75):
                    v = pcbnew.PCB_VIA(b)
                    v.SetPosition(pcbnew.VECTOR2I(MM(xx), MM(yy)))
                    v.SetWidth(MM(0.8)); v.SetDrill(MM(0.4)); v.SetNet(gnd)
                    v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
                    b.Add(v); vias_now.append(v); n2 += 1
                    placed = True
                    break
                xx += 0.5
            yy += 0.5
n += n2
print(f"島へのビア {n2} 個")
for z in zones:
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
filler.Fill(b.Zones())
# 島どうしをつないだだけのビアは、島が消えると宙に浮く。どちらの面にも乗っていないビアを外して張り直す
drop = []
for v in vias_now:
    p = v.GetPosition()
    if not zones[0].HitTestFilledArea(pcbnew.F_Cu, p) and not zones[1].HitTestFilledArea(pcbnew.B_Cu, p):
        drop.append(v)
for v in drop:
    b.Remove(v)
n -= len(drop)
print(f"宙に浮いたビアを外す {len(drop)} 個")
if drop:
    filler.Fill(b.Zones())
out = os.path.join(here, f"main_{side}_{REV}_pour.kicad_pcb")
b.Save(out)
area = [z.CalculateFilledArea() / 1e12 for z in zones]
print(f"{side}: GND の面 表 {area[0]:.0f} mm²・裏 {area[1]:.0f} mm²、つなぎのビア {n} 個（間隔 {PITCH} mm） -> {os.path.basename(out)}")
