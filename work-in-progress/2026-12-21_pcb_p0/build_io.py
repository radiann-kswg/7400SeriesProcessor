"""7400sCCP8 io カードの基板（未配線）を作る（Git 外の試作。KiCad 10 の python.exe で実行）。

使い方: python.exe build_io.py <proto_dir>
  入力 <proto_dir>/io/io.xml（kicad-cli sch export netlist --format kicadxml）
  出力 <proto_dir>/io/io.kicad_pcb（未配線）と io.dsn
役割カード（build_board.py の行並べ）と違い、io は平置きの基板なので、部品の座標を手で決めている。
座標は基板の左上を原点、x は右、y は手前（mm）。
  奥  : J1（本体へ）・J2（次の基板へ）の 60 極。1 番は左、奇数列が手前。左右端の間に M3 の穴 H1・H2
  中  : C5・RN3・RN2、その手前に U1〜U3（1 番は左下）と C1〜C3
  手前左: J3（reg8_574 を上に重ねて挿す 20 極ソケット。端子の並びはカードの J1 と同じ上面視）と支持穴 H5〜H8、C4
  手前右: RN1・R9、SW1〜8（8 極 DIP スイッチ 1 個。パッドは 1 極のフットプリント 8 個、外形は基板のシルクに描く）と SW9、R1〜8、D8〜D1
  手前の左端: J4（観測用 16 極）
未確認の仮定（ORDER.md に残す）: J1・J2 の実品の外形、J3 のソケットの品種、reg8_574 の外形 52 x 32 mm と支持穴、DIP スイッチの向き。
"""
import sys, os, math
import pcbnew
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_board as bb
import silk_text

MM = pcbnew.FromMM
OX, OY = bb.ORG
CARD = "io"
W, H = 100.0, 96.0
REV = "P2"
LED_X0 = 52.77     # D8 の 1 番（陰極）の x。D1 の外形が右手前の穴 H4 の外形に掛からず、D8 が reg8_574 の角に掛からない位置
NOTE_MMPX = 0.20   # 和文の注記は DotGothic16 の 1 px = 0.20 mm・字枠 3.2 mm（D83。P1 は 0.15 で、ORDER.md と食い違っていた）
P = 2.54
J3_P1 = (17.5, 82.5)                  # J3 の 1 番
MEZZ_P1 = (15.84, 28.26)              # reg8_574 の基板上での J1 の 1 番（build_board.py reg8_574 の結果。外形 52 x 32 mm）
MEZZ_HOLES = ((6.95, 26.99), (45.05, 26.99), (6.95, 4.0), (45.05, 4.0))   # 同じく支柱の穴 H1〜H4。io の H5〜H8 を同じ位置にあける（mezz_check.py で照合）
MX, MY = J3_P1[0] - MEZZ_P1[0], J3_P1[1] - MEZZ_P1[1]
SHADOW = (MX, MY, MX + 52.0, MY + 32.0)  # reg8_574 が上に重なる範囲

_fp_for = bb.fp_for
def fp_for(ref, libpart, pins):
    if libpart.startswith("CONN_60"):
        return "Connector_IDC", "IDC-Header_2x30_P2.54mm_Latch_Vertical"
    if libpart == "SW":
        return "Button_Switch_THT", "SW_DIP_SPSTx01_Slide_9.78x4.72mm_W7.62mm_P2.54mm"
    return _fp_for(ref, libpart, pins)
bb.fp_for = fp_for

def at(fp, pad, x, y, rot=0):
    """端子 pad が (x, y) に来るように置く。"""
    fp.SetOrientationDegrees(rot)
    fp.SetPosition(pcbnew.VECTOR2I(0, 0))
    p = next(q for q in fp.Pads() if q.GetNumber() == pad).GetPosition()
    fp.SetPosition(pcbnew.VECTOR2I(MM(OX + x) - p.x, MM(OY + y) - p.y))

def pad_xy(fp, pad):
    p = next(q for q in fp.Pads() if q.GetNumber() == pad).GetPosition()
    return round(pcbnew.ToMM(p.x) - OX, 2), round(pcbnew.ToMM(p.y) - OY, 2)

def pad_net(fp, pad):
    return next(q for q in fp.Pads() if q.GetNumber() == pad).GetNetname().lstrip("/")

def ref_at(fp, x, y, just=None):
    """部品番号（KiCad 標準の書体）を横向きで (x, y) に置く。"""
    t = fp.Reference()
    t.SetTextAngleDegrees(0)
    t.SetPosition(pcbnew.VECTOR2I(MM(OX + x), MM(OY + y)))
    if just is not None: t.SetHorizJustify(just)

def ktext(board, s, x, y, size=1.2, layer=pcbnew.F_SilkS):
    t = pcbnew.PCB_TEXT(board); t.SetText(s); t.SetLayer(layer)
    t.SetPosition(pcbnew.VECTOR2I(MM(OX + x), MM(OY + y)))
    t.SetTextSize(pcbnew.VECTOR2I(MM(size), MM(size))); t.SetTextThickness(MM(size * 0.15))
    if layer == pcbnew.B_SilkS: t.SetMirrored(True)
    board.Add(t)

def line(board, x0, y0, x1, y1, layer=pcbnew.F_SilkS, width=0.15):
    s = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_SEGMENT)
    s.SetLayer(layer); s.SetWidth(MM(width))
    s.SetStart(pcbnew.VECTOR2I(MM(OX + x0), MM(OY + y0))); s.SetEnd(pcbnew.VECTOR2I(MM(OX + x1), MM(OY + y1)))
    board.Add(s)

def hole(board, i, x, y):
    fp = pcbnew.FootprintLoad(os.path.join(bb.FPLIB, "MountingHole.pretty"), "MountingHole_3.2mm_M3")
    fp.SetReference(f"H{i}"); fp.SetValue("M3")
    fp.Reference().SetVisible(False); fp.Value().SetVisible(False)
    board.Add(fp); bb.place(fp, OX + x, OY + y)
    z = pcbnew.ZONE(board); z.SetIsRuleArea(True); z.SetLayerSet(pcbnew.LSET.AllCuMask())
    z.SetDoNotAllowTracks(True); z.SetDoNotAllowVias(True); z.SetDoNotAllowZoneFills(True)
    z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False)
    z.SetZoneName(f"H{i} seat")
    o = z.Outline(); o.NewOutline()
    for k in range(32):
        a = 2 * math.pi * k / 32
        o.Append(MM(OX + x + bb.KEEPOUT_R * math.cos(a)), MM(OY + y + bb.KEEPOUT_R * math.sin(a)))
    board.Add(z)

def layout(board, fps, comps):
    # --- 奥: 60 極 2 個 ---
    at(fps["J1"], "1", 13.17, 7.80, 90)
    at(fps["J2"], "1", 13.17, 25.58, 90)
    hole(board, 1, 4.0, 15.42); hole(board, 2, 96.0, 15.42)
    hole(board, 3, 4.0, H - 4.0); hole(board, 4, 96.0, H - 4.0)
    # --- 中: 引上げと IC ---
    at(fps["C5"], "1", 4.5, 34.2, 0)
    at(fps["RN3"], "1", 15.71, 33.0, 0)     # 2〜7 番が IR8..11・INRD_n・OSTB_n の列の真下
    at(fps["RN2"], "1", 30.95, 36.6, 0)     # 2〜9 番が A0..A7 の列の真下
    ic_y = 48.6
    for ref, x, cref, cx in (("U1", 9.36, "C1", 5.4), ("U2", 37.30, "C2", 32.23), ("U3", 62.70, "C3", 58.9)):
        at(fps[ref], "1", x, ic_y, 90)
        at(fps[cref], "1", cx, 47.3, 90)
        ref_at(fps[cref], cx, 39.6)
    # --- 手前左: reg8_574 を挿す J3 と支持穴 ---
    at(fps["J3"], "1", J3_P1[0], J3_P1[1], 90)
    for i, (hx, hy) in enumerate(MEZZ_HOLES, start=5):
        hole(board, i, MX + hx, MY + hy)
    at(fps["C4"], "1", 16.0, 75.6, 0)
    # --- 手前右: スイッチ ---
    at(fps["RN1"], "1", 80.32, 55.2, 180)   # 2〜9 番が SW1〜8 の列の真上（INSW0 が右）
    ref_at(fps["RN1"], 56.7, 55.2)        # 本体の左。上は U3 の型番、下は注記の行
    at(fps["R9"], "1", 84.9, 55.2, 0)
    # SW1〜8 は 8 極の DIP スイッチ 1 個、SW9 は 1 極。回路図は 1 極ずつなので、パッドは 1 極のフットプリントを並べ、
    # 外形は基板のシルクに描く。フットプリントの図形は消すと pcbnew の Python が壊れるので、Eco1.User へ移す
    for k in range(1, 10):
        fp = fps[f"SW{k}"]
        for g in fp.GraphicalItems():
            if g.GetClass() == "PCB_SHAPE" and g.GetLayer() in (pcbnew.F_SilkS, pcbnew.F_CrtYd):
                g.SetLayer(pcbnew.Eco1_User)
        fp.Models().clear()
        fp.SetFPIDAsString("SW_DIP_SPSTx01_W7.62mm_P2.54mm_pads")   # 図形を外したので、ライブラリ名を付けない（DRC のライブラリ照合の対象外）
        if k < 9:
            fp.Reference().SetVisible(False)
            at(fp, "1", 60.0 + (8 - k) * P, 62.0, 270)
    at(fps["SW9"], "1", 88.0, 62.0, 270)
    ref_at(fps["SW9"], 88.0, 72.3)
    for xs in ([60.0 + i * P for i in range(8)], [88.0]):
        x0, x1, y0, y1 = min(xs) - 2.36, max(xs) + 2.36, 60.92, 70.70   # 部品の外形 9.78 mm x (2.54 n + 2.18) mm
        for ax, ay, bx, by in ((x0, y0, x1, y0), (x1, y0, x1, y1), (x1, y1, x0, y1), (x0, y1, x0, y0)):
            line(board, ax, ay, bx, by, width=0.12)
        for x in xs:                                                        # つまみの溝
            for ax, ay, bx, by in ((x - 0.6, 63.9, x + 0.6, 63.9), (x + 0.6, 63.9, x + 0.6, 67.72), (x + 0.6, 67.72, x - 0.6, 67.72), (x - 0.6, 67.72, x - 0.6, 63.9)):
                line(board, ax, ay, bx, by, width=0.12)
    ktext(board, "SW1-8", 61.6, 58.7, size=1.0)
    ktext(board, "ON", 55.8, 69.6, size=1.0)      # ON は手前側（閉じると 0。つまみを奥へ倒すと 1）
    ktext(board, "ON", 92.4, 69.6, size=1.0)
    # --- 手前右: LED（OUT7 が左） ---
    led_y = 88.6   # reg8_574 の右手前の角（53.66, 86.24）と D8 の外形（上端 led_y - 2.25）が平面で重ならない位置
    for k in range(1, 9):
        kx = LED_X0 + (8 - k) * 5.08          # カソード（1 番）
        at(fps[f"D{k}"], "1", kx, led_y, 0)
        ref_at(fps[f"D{k}"], kx + 1.27, 94.9)
        at(fps[f"R{k}"], "1", kx + P, 76.55, 270)
    at(fps["J4"], "1", 11.0, 92.0, 90)
    # 外形
    rect = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_RECT)
    rect.SetLayer(pcbnew.Edge_Cuts); rect.SetWidth(MM(0.1))
    rect.SetStart(pcbnew.VECTOR2I(MM(OX), MM(OY))); rect.SetEnd(pcbnew.VECTOR2I(MM(OX + W), MM(OY + H)))
    board.Add(rect)
    # --- シルク ---
    # 書体の使い分け（所有者決定 2026-12-21）: でんきチップは大きい英数字（カード名・IC の型番）だけ。
    # 和文・LED とスイッチの桁・版の行は DotGothic16。部品番号と 1 番印は KiCad 標準
    tw = silk_text.add(board, "7400sCCP8 IO", OX + 33.0, OY + 91.0, 0.20)
    if 33.0 + tw > 52.6: raise SystemExit(f"カード名が LED の左に入らない: {tw:.1f} mm")
    rev = f"J1 rev A/PCB {REV} 2026-12-21"
    silk_text.add(board, rev, OX + 90.0, OY + 14.2, bb.REV_MMPX, align="right", font="dotg")
    ref_at(fps["J1"], 20.0, 13.1); silk_text.add(board, "本体へ", OX + 22.0, OY + 11.5, NOTE_MMPX, font="dotg")
    ref_at(fps["J2"], 20.0, 17.2); silk_text.add(board, "次の基板へ", OX + 22.0, OY + 15.6, NOTE_MMPX, font="dotg")
    ref_at(fps["J3"], 29.0, 76.9)
    ref_at(fps["J4"], 12.0, 87.0)
    for ref in ("U1", "U2", "U3"):
        l, t, r_, b = bb.bbox(fps[ref])
        name = comps[ref]["value"]
        mmpx = 0.20 if silk_text.width_px(name) * 0.20 <= r_ - l - 4.0 else 0.15
        w = silk_text.add(board, name, (l + r_) / 2, b + 0.4, mmpx, align="center")
        ref_at(fps[ref], (l + r_) / 2 - OX - w / 2 - 0.6, b - OY + 0.4 + 6 * mmpx, pcbnew.GR_TEXT_H_ALIGN_RIGHT)
        print(f"ic {ref} {name} {mmpx} mm/px width {w:.1f}")
    # reg8_574 が重なる範囲（四隅の印と名前）。ロゴを置かないよう Cmts.User に範囲を残す
    sl, st, sr, sb = SHADOW
    for cx, cy, dx, dy in ((sl, st, 1, 1), (sr, st, -1, 1), (sl, sb, 1, -1), (sr, sb, -1, -1)):
        line(board, cx, cy, cx + 6.0 * dx, cy); line(board, cx, cy, cx, cy + 6.0 * dy)
    silk_text.add(board, "REG8_574", OX + (sl + sr) / 2, OY + 64.0, 0.20, align="center")
    c = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_RECT); c.SetLayer(pcbnew.Cmts_User); c.SetWidth(MM(0.1))
    c.SetStart(pcbnew.VECTOR2I(MM(OX + sl), MM(OY + st))); c.SetEnd(pcbnew.VECTOR2I(MM(OX + sr), MM(OY + sb)))
    board.Add(c)
    # スイッチの桁と向き
    for k in range(1, 9):
        silk_text.add(board, str(k - 1), OX + 60.0 + (8 - k) * P, OY + 71.4, 0.20, align="center", font="dotg")
    silk_text.add(board, "IN", OX + 58.6, OY + 71.4, 0.20, align="right", font="dotg")
    silk_text.add(board, "ON で 0", OX + 66.0, OY + 57.1, NOTE_MMPX, font="dotg")
    w9 = silk_text.add(board, "ON で出力", OX + 88.0, OY + 57.1, NOTE_MMPX, align="center", font="dotg")
    if 88.0 + w9 / 2 > W - 1.5: raise SystemExit(f"SW9 の注記が基板の右に入らない: {w9:.1f} mm")
    # LED の桁と点灯の向き
    for k in range(1, 9):
        silk_text.add(board, str(k - 1), OX + LED_X0 + (8 - k) * 5.08 + 1.27, OY + led_y + 2.3, 0.20, align="center", font="dotg")
    wl = silk_text.add(board, "OUT H で点灯", OX + 51.0, OY + led_y - 1.6, NOTE_MMPX, align="right", font="dotg")
    if 51.0 - wl < 31.0: raise SystemExit(f"LED の注記が J4 の右に入らない: {wl:.1f} mm")
    # 1 番印（表と裏）
    for x, y in ((11.5, 12.6), (11.5, 30.4), (14.9, 82.5), (8.7, 92.0)):   # J1・J2 はフットプリントの三角印の左
        ktext(board, "1", x, y)
    for x, y in ((11.3, 7.80), (11.3, 25.58), (15.3, 82.5), (8.9, 92.0)):   # 裏はパッドの左
        ktext(board, "1", x, y, layer=pcbnew.B_SilkS)

def report(fps):
    """列をそろえた相手どうしが同じネットかを出す（配置の思い違いの検査）。"""
    bad = 0
    def same(a, b, what):
        nonlocal bad
        na, nb = pad_net(fps[a[0]], a[1]), pad_net(fps[b[0]], b[1])
        xa, xb = pad_xy(fps[a[0]], a[1]), pad_xy(fps[b[0]], b[1])
        ok = na == nb and (what != "col" or abs(xa[0] - xb[0]) < 0.01)
        if not ok:
            bad += 1; print(f"  NG {a[0]}.{a[1]} {na} {xa} / {b[0]}.{b[1]} {nb} {xb}")
    for n in range(1, 61):
        same(("J1", str(n)), ("J2", str(n)), "col")
    for i in range(2, 8): same(("RN3", str(i)), ("J2", str(2 * i + 1)), "col")
    for i in range(2, 10): same(("RN2", str(i)), ("J2", str(2 * i + 13)), "col")
    for k in range(1, 9):
        sw = fps[f"SW{k}"]
        insw = "1" if pad_net(sw, "1") != "GND" else "2"
        if insw != "1": print(f"  note SW{k}: 1 番が GND"); bad += 1
        same(("RN1", str(k + 1)), (f"SW{k}", insw), "col")
        d = fps[f"D{k}"]
        if pad_net(d, "1") != "GND": print(f"  note D{k}: 1 番が GND でない"); bad += 1
        r = fps[f"R{k}"]
        rl = "2" if pad_net(r, "2") == pad_net(d, "2") else "1"
        if rl != "2": print(f"  note R{k}: LED 側が 1 番"); bad += 1
        same((f"R{k}", rl), (f"D{k}", "2"), "col")
    for ref, pad in (("J1", "1"), ("J1", "2"), ("J1", "3"), ("J1", "59"), ("J2", "1"), ("J3", "1"), ("J3", "2"), ("J3", "19"), ("J4", "1"), ("J4", "2"), ("J4", "15"),
                     ("U1", "1"), ("U1", "8"), ("U1", "16"), ("U3", "10"), ("SW1", "1"), ("SW1", "2"), ("SW8", "1"), ("SW9", "1"), ("SW9", "2"),
                     ("D8", "1"), ("D1", "2"), ("R8", "1"), ("R8", "2"), ("RN1", "1"), ("RN1", "9"), ("C5", "1"), ("C1", "1"), ("C1", "2"), ("C4", "2")):
        print(f"  {ref}.{pad} {pad_xy(fps[ref], pad)} {pad_net(fps[ref], pad)}")
    for k in range(1, 9):
        print(f"  D{k} {pad_net(fps[f'D{k}'], '2')} R{k} {pad_net(fps[f'R{k}'], '1')} SW{k} {pad_net(fps[f'SW{k}'], '1')}")
    print("alignment NG", bad)

if __name__ == "__main__":
    proto = sys.argv[1]
    board, fps, comps, nets = bb.build(CARD, proto)
    layout(board, fps, comps)
    report(fps)
    out = os.path.join(proto, CARD, CARD + ".kicad_pcb")
    pcbnew.SaveBoard(out, board)
    ok = pcbnew.ExportSpecctraDSN(board, os.path.join(proto, CARD, CARD + ".dsn"))
    print(f"{CARD}: {W:.0f} x {H:.0f} mm, comps {len(comps)}, nets {len(nets)}, dsn {ok}")
