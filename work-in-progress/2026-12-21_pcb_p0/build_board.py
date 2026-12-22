"""7400sCCP8 役割カードの試作基板を作る（Git 外の試作。KiCad 10 の python.exe で実行）。

使い方: python.exe build_board.py <card> <proto_dir>
  <proto_dir>/<card>/<card>.xml   kicad-cli sch export netlist --format kicadxml の出力
  出力: <proto_dir>/<card>/<card>.kicad_pcb（未配線）と <card>.dsn
規格の叩き台（Codex と未合意）:
  - J1 は 2.54 mm 2 列ピンヘッダ。基板の下辺に横置き、奇数番が下辺側。裏から挿す（パッドの並びは本体のソケットと同じ上面視）。
  - M3 支柱穴は J1 の 1 番を原点に H1(-7.62,-1.27)・H2(最終奇数番 +5.08,-1.27)、上辺側 H3・H4 は同じ x。H1 だけ 1 番側へ 2.54 mm 外へずらして非対称（D14）。
  - IC は全数ソケット（_Socket の外形）、1 番は左下にそろえる。
"""
import sys, os, math
import xml.etree.ElementTree as ET
import pcbnew
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import silk_text

FPLIB = r"C:\Program Files\KiCad\10.0\share\kicad\footprints"
MM = pcbnew.FromMM
ORG = (100.0, 100.0)  # 基板の左上（KiCad 座標、mm）
LED_LABEL = {"acc": ("A", "H で点灯"), "bsel": ("B", "H で点灯"), "rsel": ("R", "0 点灯")}  # LED の桁名と点灯の向き（DESIGN.md の指定）
IC_NAME_LANE = 3.2  # IC の行の下に取る型番の帯（0.4 + 文字 2.4 + 0.4 mm）
TEST_LANE = 6.0  # mul の J1 の上の空きの帯。P2 までは書体の試験パターンを置いた。配線を変えないために高さだけ残す
TEST_PATTERN = False  # 試験パターンを刷るか。発注用のデータには入れない（所有者の指示 2026-12-21）
J1_GAP_EXTRA = {'ram': 2.0, 'bsel': 2.0, 'rsel': 2.0}  # 自動配線が J1 の手前で詰まったカードは、J1 の上の通り道を広げる（mm）
NOTE_FONT = "dotg"  # LED の列の左の和文注記の書体（dotg = DotGothic16、denki = でんきチップ）。幅はどちらでも DotGothic16 の分を取る
PCB_REV = {"mul": "P4", "reg8_574": "P2", "acc": "P4", "rsel": "P4"}  # 基板の版（シルクの版の行と製造データの名前）。書いていないカードは P3
LABEL_MMPX = 0.20  # LED の信号名（DotGothic16）の 1 px の大きさ
REV_MMPX = 0.15  # 版の行（DotGothic16）の 1 px の大きさ
KEEPOUT_D = 8.0  # 支柱の穴のまわりの銅の禁止範囲の直径（mm）。M3 の座金 7 mm に 0.5 mm の余裕
KEEPOUT_R = 4.03  # 禁止範囲を描く 32 角形の頂点の半径（mm）。内接円の半径 4.03 cos(π/32) = 4.0106 が 4.0 を下回らないようにする（Codex の指摘 2026-12-21）

def fp_for(ref, libpart, pins):
    """型番・種別から Footprint を選ぶ（提案の対応表）。"""
    if libpart.startswith("CONN_"):
        n = int(libpart.split("_")[1])
        return "Connector_PinHeader_2.54mm", f"PinHeader_2x{n//2:02d}_P2.54mm_Vertical"
    if libpart.startswith("RN"):
        return "Resistor_THT", f"R_Array_SIP{len(pins)}"
    if libpart == "C":
        return "Capacitor_THT", "C_Disc_D5.0mm_W2.5mm_P5.00mm"
    if libpart == "CP":
        return "Capacitor_THT", "CP_Radial_D5.0mm_P2.00mm"
    if libpart == "LED":
        return "LED_THT", "LED_D3.0mm"
    if libpart == "R":
        return "Resistor_THT", "R_Axial_DIN0207_L6.3mm_D2.5mm_P7.62mm_Horizontal"
    n = len(pins)
    wide = libpart in ("74x181",)  # SN74S181N は 600 mil（TI MPDI008。300 mil の MPDI006B は NOT IN PRODUCTION）。現物で要確認
    w = "15.24" if wide else "7.62"
    return "Package_DIP", f"DIP-{n}_W{w}mm_Socket"

def load_netlist(path):
    root = ET.parse(path).getroot()
    comps = {}
    for c in root.iter("comp"):
        comps[c.get("ref")] = {"value": c.findtext("value"), "part": c.find("libsource").get("part"), "pins": {}}
    nets = {}
    for n in root.find("nets").findall("net"):
        name = n.get("name").lstrip("/")
        for node in n.findall("node"):
            comps[node.get("ref")]["pins"][node.get("pin")] = name
            nets.setdefault(name, []).append((node.get("ref"), node.get("pin")))
    return comps, nets

def bbox(fp):
    b = fp.GetCourtyard(pcbnew.F_CrtYd).BBox() if fp.GetCourtyard(pcbnew.F_CrtYd).OutlineCount() else fp.GetBoundingBox(False)
    return (pcbnew.ToMM(b.GetLeft()), pcbnew.ToMM(b.GetTop()), pcbnew.ToMM(b.GetRight()), pcbnew.ToMM(b.GetBottom()))

def place(fp, x, y, rot=0):
    fp.SetOrientationDegrees(rot)
    fp.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))

def build(card, proto):
    d = os.path.join(proto, card)
    comps, nets = load_netlist(os.path.join(d, card + ".xml"))
    board = pcbnew.BOARD()
    ds = board.GetDesignSettings()
    nc = ds.m_NetSettings.GetDefaultNetclass()
    nc.SetClearance(MM(0.2)); nc.SetTrackWidth(MM(0.3)); nc.SetViaDiameter(MM(0.7)); nc.SetViaDrill(MM(0.35))
    ds.m_MinClearance = MM(0.15); ds.m_TrackMinWidth = MM(0.15); ds.m_ViasMinSize = MM(0.6); ds.m_MinThroughDrill = MM(0.3)
    ds.m_CopperEdgeClearance = MM(0.4); ds.m_HoleToHoleMin = MM(0.5); ds.m_HoleClearance = MM(0.25)
    try:
        ns = ds.m_NetSettings
        pwr = pcbnew.NETCLASS("PWR"); pwr.SetClearance(MM(0.2)); pwr.SetTrackWidth(MM(0.6))
        pwr.SetViaDiameter(MM(0.8)); pwr.SetViaDrill(MM(0.4))
        ns.SetNetclass("PWR", pwr)
        ns.SetNetclassPatternAssignment("VCC", "PWR"); ns.SetNetclassPatternAssignment("GND", "PWR")
        print("netclass PWR set")
    except Exception as e:
        print("netclass PWR skipped:", e)
    netinfo = {}
    for i, name in enumerate(sorted(nets), start=1):
        ni = pcbnew.NETINFO_ITEM(board, name, i)
        board.Add(ni); netinfo[name] = ni
    fps = {}
    for ref, c in comps.items():
        lib, name = fp_for(ref, c["part"], c["pins"])
        fp = pcbnew.FootprintLoad(os.path.join(FPLIB, lib + ".pretty"), name)
        if fp is None:
            raise SystemExit(f"{ref}: footprint {lib}:{name} が無い")
        fp.SetReference(ref); fp.SetValue(c["value"])
        fp.SetFPIDAsString(f"{lib}:{name}")
        board.Add(fp)
        for pad in fp.Pads():
            net = c["pins"].get(pad.GetNumber())
            if net: pad.SetNet(netinfo[net])
        fps[ref] = fp
    return board, fps, comps, nets

def layout(board, fps, comps, card):
    """行に並べる: 1 行目 IC（各 IC の左にパスコン）、2 行目 そのほか、3 行目 J1。"""
    ics = sorted([r for r in fps if r.startswith("U")], key=lambda r: int(r[1:]))
    caps = sorted([r for r in fps if r.startswith("C") and comps[r]["part"] == "C"], key=lambda r: int(r[1:]))
    others = sorted([r for r in fps if r not in ics and r not in caps and r != "J1"],
                    key=lambda r: ({"CP": 0, "RN": 1, "R": 2, "LED": 3}.get(comps[r]["part"][:2] if comps[r]["part"].startswith("RN") else comps[r]["part"], 9), r[:1], int(''.join(ch for ch in r if ch.isdigit()))))
    gap = 2.0
    # 1 行目
    row1 = []
    for i, u in enumerate(ics):
        if i < len(caps): row1.append((caps[i], 90))
        row1.append((u, 90))
    for extra in caps[len(ics):]:
        others.insert(0, extra)
    MAXW = 92.0
    def units_of(row, grouped):
        # grouped: パスコンと IC を 1 組として折り返す
        units, cur = [], []
        for ref, rot in row:
            cur.append((ref, rot))
            if not grouped or ref.startswith("U"):
                units.append(cur); cur = []
        if cur: units.append(cur)
        return units
    # LED は上位桁を左にして 1 列にまとめる（D1 が 0 桁目）
    leds = sorted([r for r in others if comps[r]["part"] == "LED"], key=lambda r: -int(r[1:]))
    others = [r for r in others if r not in leds]
    rows = []
    led_row_index = None
    for row, grouped in ((row1, True), ([(r, 0) for r in others], False), ([(r, 0) for r in leds], False)):
        if row and row[0][0] in leds:
            led_row_index = len(rows)
        line, x = [], 0.0
        for unit in units_of(row, grouped):
            wsum = 0.0
            for ref, rot in unit:
                place(fps[ref], 0, 0, rot); l, t, r, b = bbox(fps[ref]); wsum += (r - l) + gap
            if line and x + wsum - gap > MAXW:
                rows.append(line); line, x = [], 0.0
            line += unit; x += wsum
        if line: rows.append(line)
    placed_rows = []
    for ri, row in enumerate(rows):
        x = 0.0; items = []
        for ref, rot in row:
            fp = fps[ref]; place(fp, 0, 0, rot)
            l, t, r, b = bbox(fp)
            items.append((ref, rot, x - l, -t, r - l, b - t))
            x += (r - l) + gap
        extra = 3.2 if (led_row_index is not None and ri >= led_row_index and row[0][0] in leds) else 0.0
        if any(ref.startswith("U") for ref, _ in row):
            extra += IC_NAME_LANE
        placed_rows.append((items, x - gap, max([it[5] for it in items] or [0]) + extra))
    # J1
    j1 = fps["J1"]; place(j1, 0, 0, 90)
    npins = len(j1.Pads())
    pitch = 2.54
    span = (npins // 2 - 1) * pitch
    hole_left, hole_right = 8.89, 6.35  # H1 だけ 2.54 mm 外へ（非対称）
    jwidth = span + hole_left + hole_right + 2 * 3.5
    W = max([pr[1] for pr in placed_rows] + [jwidth]) + 2 * 3.0
    if leds and LED_LABEL.get(card):
        # LED の列の左に和文の注記（DotGothic16、0.20 mm/px）が入る幅を取る
        led_w = [pr[1] for pr in placed_rows if pr[0][0][0] in leds][0]
        note_w = silk_text.width_px(LED_LABEL[card][1], "dotg") * 0.20
        W = max(W, note_w + 2.6 + led_w + 3.0)
    W = math.ceil(W)
    note_w = note_w if (leds and LED_LABEL.get(card)) else 0.0
    y = 3.0 + 4.5  # 上辺の支柱穴の帯
    for items, width, height in placed_rows:
        x0 = (W - width) / 2
        if note_w and items[0][0] in leds:
            x0 = max(x0, note_w + 2.6)  # 注記が左に入るだけ LED の列を右へ寄せる
        for ref, rot, dx, dy, w, h in items:
            place(fps[ref], ORG[0] + x0 + dx, ORG[1] + y + dy, rot)
        y += height + 2.0
    test_y = None
    if card == "mul":
        test_y = y; y += TEST_LANE
    jy = y + 1.27 + 1.0 + J1_GAP_EXTRA.get(card, 0.0)  # 偶数列
    jy_odd = jy + pitch
    jx1 = (W - span) / 2 + (hole_left - hole_right) / 2
    place(j1, ORG[0] + jx1, ORG[1] + jy_odd, 90)
    # J1 の部品番号は右端の外（最終番と H2 の間）へ。標準の位置は左端で、1 番印と重なる（P2・mul P3 までは重なっていた）
    j1.Reference().SetPosition(pcbnew.VECTOR2I(MM(ORG[0] + jx1 + span + 2.7), MM(ORG[1] + jy_odd - 1.27)))
    H = math.ceil(jy_odd + 1.27 + 2.0)
    holes = [(jx1 - hole_left, jy_odd - 1.27), (jx1 + span + hole_right, jy_odd - 1.27)]
    holes += [(holes[0][0], 4.0), (holes[1][0], 4.0)]
    for i, (hx, hy) in enumerate(holes, start=1):
        fp = pcbnew.FootprintLoad(os.path.join(FPLIB, "MountingHole.pretty"), "MountingHole_3.2mm_M3")
        fp.SetReference(f"H{i}"); fp.SetValue("M3")
        fp.Reference().SetVisible(False); fp.Value().SetVisible(False)
        board.Add(fp); place(fp, ORG[0] + hx, ORG[1] + hy)
        # 支柱の座面の下に銅を置かない（配線・ビア・ベタ禁止、直径 KEEPOUT_D）。座面の実寸は未確定
        z = pcbnew.ZONE(board); z.SetIsRuleArea(True); z.SetLayerSet(pcbnew.LSET.AllCuMask())
        z.SetDoNotAllowTracks(True); z.SetDoNotAllowVias(True); z.SetDoNotAllowZoneFills(True)
        z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False)
        z.SetZoneName(f"H{i} seat")
        o = z.Outline(); o.NewOutline()
        for k in range(32):
            a = 2 * math.pi * k / 32
            o.Append(MM(ORG[0] + hx + KEEPOUT_R * math.cos(a)), MM(ORG[1] + hy + KEEPOUT_R * math.sin(a)))
        board.Add(z)
    # 外形
    rect = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_RECT)
    rect.SetLayer(pcbnew.Edge_Cuts); rect.SetWidth(MM(0.1))
    rect.SetStart(pcbnew.VECTOR2I(MM(ORG[0]), MM(ORG[1]))); rect.SetEnd(pcbnew.VECTOR2I(MM(ORG[0] + W), MM(ORG[1] + H)))
    board.Add(rect)
    # シルク
    def text(s, x, y, size=1.2, layer=pcbnew.F_SilkS):
        t = pcbnew.PCB_TEXT(board); t.SetText(s); t.SetLayer(layer)
        t.SetPosition(pcbnew.VECTOR2I(MM(ORG[0] + x), MM(ORG[1] + y)))
        t.SetTextSize(pcbnew.VECTOR2I(MM(size), MM(size))); t.SetTextThickness(MM(size * 0.15))
        t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_LEFT); board.Add(t)
    # 書体の使い分け（所有者決定 2026-12-21）: でんきチップは大きい英数字（カード名・IC の型番）だけ。
    # 和文、LED の信号名、版の行は DotGothic16。部品番号と 1 番印は KiCad 標準
    silk_text.add(board, f"7400sCCP8 {card.upper()}", ORG[0] + holes[2][0] + 4.5, ORG[1] + 0.9, 0.20)
    rev = f"J1 rev A/PCB {PCB_REV.get(card, 'P3')} 2026-12-21"
    rev_w = silk_text.width_px(rev, "dotg") * REV_MMPX
    if rev_w > holes[3][0] - holes[2][0] - 9.0:
        # 幅の狭いカード（reg8_574）は日付を刷らない。日付は ORDER.md に残す
        rev = rev.rsplit(" ", 1)[0]
        rev_w = silk_text.width_px(rev, "dotg") * REV_MMPX
    if rev_w > holes[3][0] - holes[2][0] - 9.0:
        raise SystemExit(f"版の行が上の支柱の間に入らない: {rev_w:.1f} mm")
    silk_text.add(board, rev, ORG[0] + holes[2][0] + 4.5, ORG[1] + 3.7, REV_MMPX, font="dotg")
    print(f"rev line {rev_w:.1f} mm of {holes[3][0] - holes[2][0] - 9.0:.1f}")
    # IC の型番（card.json の device 全文）をソケットのすぐ下にでんきチップで入れる（所有者決定 2026-12-21）。
    # U 番号と 1 番・切り欠きは標準の表示を残す。0.20 mm/px が入らなければ 0.15 mm/px
    for ref in sorted((r for r in fps if r.startswith("U")), key=lambda r: int(r[1:])):
        l, t, r_, b = bbox(fps[ref])
        name = comps[ref]["value"]
        mmpx = 0.20 if silk_text.width_px(name) * 0.20 <= r_ - l else 0.15
        if silk_text.width_px(name) * mmpx > r_ - l:
            raise SystemExit(f"{ref} {name}: 型番がソケットの幅に入らない")
        silk_text.add(board, name, (l + r_) / 2, b + 0.4, mmpx, align="center")
        print(f"ic {ref} {name} {mmpx} mm/px")
    if test_y is not None and TEST_PATTERN:
        # 書体の試験パターン（U1）。左 3 つがでんきチップの英数字（DC）、右 3 つが DotGothic16 の和文と英数字（DG）。
        # 札の数字は 1 px の大きさ（0.15・0.20・0.25 mm）。下端をそろえる
        samples = [("denki", "74S08", "DC"), ("dotg", "点灯A8", "DG")]
        sizes = (0.15, 0.20, 0.25)
        tgap = 1.5
        total = sum(silk_text.width_px(sx, f) * m for f, sx, _ in samples for m in sizes) + tgap * (len(samples) * len(sizes) - 1)
        tx = (W - total) / 2
        for f, sx, tag in samples:
            for m in sizes:
                w = silk_text.add(board, sx, ORG[0] + tx, ORG[1] + test_y + 4.0 - silk_text.rows(f) * m, m, font=f)
                t = pcbnew.PCB_TEXT(board); t.SetText(f"{tag}{int(round(m * 100))}"); t.SetLayer(pcbnew.F_SilkS)
                t.SetPosition(pcbnew.VECTOR2I(MM(ORG[0] + tx + w / 2), MM(ORG[1] + test_y + 4.0 + 0.4 + 0.5)))
                t.SetTextSize(pcbnew.VECTOR2I(MM(1.0), MM(1.0))); t.SetTextThickness(MM(0.15)); board.Add(t)
                tx += w + tgap
        if (W - total) / 2 < 1.5:
            raise SystemExit(f"試験パターンが基板の幅に入らない: {total:.1f} mm")
        print(f"test lane y {test_y:.2f} width {total:.2f} left {(W - total) / 2:.2f}")
    # 1 番印は J1 の 1 番の左（外形線と支柱の禁止範囲の間）。表と裏の両方に置く
    for layer in (pcbnew.F_SilkS, pcbnew.B_SilkS):
        t = pcbnew.PCB_TEXT(board); t.SetText("1"); t.SetLayer(layer)
        t.SetPosition(pcbnew.VECTOR2I(MM(ORG[0] + jx1 - 2.6), MM(ORG[1] + jy_odd)))
        t.SetTextSize(pcbnew.VECTOR2I(MM(1.2), MM(1.2))); t.SetTextThickness(MM(0.18))
        if layer == pcbnew.B_SilkS: t.SetMirrored(True)
        board.Add(t)
    # LED の桁名と点灯の向き（DESIGN.md の指定）
    led_label = LED_LABEL.get(card)
    if leds and led_label:
        xs = []
        for r in leds:
            c = fps[r].GetPosition(); cx = pcbnew.ToMM(c.x) - ORG[0] + 1.27; cy = pcbnew.ToMM(c.y) - ORG[1]
            # 信号名は DotGothic16。LED の外形の下端（中心から 2.25 mm）のすぐ下に置く
            silk_text.add(board, f"{led_label[0]}{int(r[1:]) - 1}", ORG[0] + cx, ORG[1] + cy + 2.3, LABEL_MMPX, align="center", font="dotg")
            xs.append(cx)
        c = fps[leds[0]].GetPosition()
        # 和文の注記は NOTE_FONT の書体。0.20 mm/px が入らなければ下限の 0.15 mm/px
        right = min(xs) - 3.3
        npx = silk_text.width_px(led_label[1], NOTE_FONT)
        mmpx = 0.20 if right - npx * 0.20 >= 1.5 else 0.15
        silk_text.add(board, led_label[1], ORG[0] + right, pcbnew.ToMM(c.y) - silk_text.rows(NOTE_FONT) / 2 * mmpx, mmpx, align="right", font=NOTE_FONT)
        print(f"note {led_label[1]} {mmpx} mm/px left {right - npx * mmpx:.2f}")
    return W, H

def add_zones(board, W, H, gnd):
    for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
        z = pcbnew.ZONE(board); z.SetLayer(layer); z.SetNet(gnd)
        z.SetLocalClearance(MM(0.3)); z.SetMinThickness(MM(0.25))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
        o = z.Outline(); o.NewOutline()
        for x, y in ((0, 0), (W, 0), (W, H), (0, H)):
            o.Append(MM(ORG[0] + x), MM(ORG[1] + y))
        board.Add(z)

if __name__ == "__main__":
    card, proto = sys.argv[1], sys.argv[2]
    board, fps, comps, nets = build(card, proto)
    W, H = layout(board, fps, comps, card)
    out = os.path.join(proto, card, card + ".kicad_pcb")
    pcbnew.SaveBoard(out, board)
    ok = pcbnew.ExportSpecctraDSN(board, os.path.join(proto, card, card + ".dsn"))
    print(f"{card}: {W} x {H} mm, comps {len(comps)}, nets {len(nets)}, dsn {ok}")
