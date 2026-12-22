"""本体（母板）案 2 改の下地 T0 を作る。KiCad の python で実行: python build_main.py
演算（L, 189 x 210）と制御（R, 297 x 210）の 2 枚。正本ではない（hw\.temp だけ）。
- カードのソケット J1〜J10: mech_j1_holes.csv（plan2kai）の J1.1 に 1 番。番号の並びはカードの J1 を上から見た並びと同じ
  （奇数番が手前の列で右へ、偶数番がその奥 2.54 mm）。標準の PinSocket は向かい合わせ用で番号が鏡になるので、
  パッドが同じ PinHeader_2xNN を代役に置く（ソケットの専用フットプリントは Codex と決める）。
- 支柱の穴: MountingHole_3.2mm_M3 と、銅の禁止範囲（32 角形の頂点の半径 4.03）。作業版の 6 枚は D88_front。
- 帯の接続口: LINK・J11・J12・J13 は右角（Horizontal）のラッチ付き箱形ヘッダ、PWR は XH 4 極、DC はジャックの代役。
- 接続: main_pins.csv（本体 J1〜J13 の端子と信号）。両方の板に出る信号は LINK（main_v2_LINK_trial の奇数番、偶数番は GND）を通す。
出力: main_L_T0.kicad_pcb、main_R_T0.kicad_pcb、build_main_report.txt"""
import os, csv, math, collections
import pcbnew
HERE = os.path.dirname(os.path.abspath(__file__))
FPLIB = r"C:\Program Files\KiCad\10.0\share\kicad\footprints"
MM = pcbnew.FromMM
ORG = (50.0, 50.0)
KEEPOUT_R = 4.03
SLOT = {"alu8": "J1", "mul": "J2", "ram": "J3", "acc": "J4", "bsel": "J5", "rsel": "J6", "ctrl": "J7", "pc": "J8", "clk": "J9", "pmem": "J10"}
BOARDS = {"L": dict(name="演算", w=189, h=210, cards=["alu8", "mul", "ram", "acc", "bsel", "rsel"]),
          "R": dict(name="制御", w=297, h=210, cards=["ctrl", "pc", "clk", "pmem"])}
REV = os.environ.get("CCP_REV", "T2")
# T2（所有者 Q10〜12 = A・A・A、Codex 07:2x の寸法）: 2 枚を 10 mm 空けて共通の台に置き、奥の帯をブリッジ基板でつなぐ。
# 母板の J20 はメスのソケット（代役は PinHeader_2x30 を 90°。パッドは同じ。専用のフットプリントは実物の図と番号で照合してから）。
# 1 番は左 (108, 10.77)、右 (7.34, 10.77)。2 番は 2.54 奥、3 番は 2.54 右。端子は bridge_T2_20261222.csv の L_J20・R_J20。
BRIDGE_CSV = "bridge_T2_20261222.csv"
BRIDGE_X = (95.0, 293.0)  # D93: 198 mm。   # 左の板の原点で。右の板は 189 + 10 = 199 だけずれる
BRIDGE_Y = (0.25, 18.75)
GAP = 10.0
GUIDE = {"L": (99.50, 13.50), "R": (89.50, 14.35)}  # D93 の案内穴 G2（NPTH φ2.50。棒は φ2.0 の絶縁棒、母板面から 26 mm）
SIDE_OF = {j: "L" for j in ["J1", "J2", "J3", "J4", "J5", "J6", "J11"]}
SIDE_OF.update({j: "R" for j in ["J7", "J8", "J9", "J10", "J12", "J13"]})
# 帯の部品: (ref, lib, name, p1x, p1y, rot)。座標は母板の左奥から。rot 90 = 開口が奥向き、-90 = 手前向き
BAND = {"L": [("J20", "Connector_PinHeader_2.54mm", "PinHeader_2x30_P2.54mm_Vertical", 108.00, 10.77, 90),
              ("J21", "Connector_JST", "JST_XH_B4B-XH-A_1x04_P2.50mm_Vertical", 22.58, 12.48, 0),  # T1: DC 入口 J22 の横で左右に分ける
              ("J22", "Connector_BarrelJack", "BarrelJack_Horizontal", 11.79, 13.54, -90),
              ("J11", "Connector_IDC", "IDC-Header_2x30_P2.54mm_Latch_Horizontal", 90.17, 210 - 16.2, -90)],
        "R": [("J20", "Connector_PinHeader_2.54mm", "PinHeader_2x30_P2.54mm_Vertical", 7.34, 10.77, 90),
              ("J21", "Connector_JST", "JST_XH_B4B-XH-A_1x04_P2.50mm_Vertical", 114.69, 12.48, 0),
              # J12・J13 は Codex の照合（06:38）に合わせて右へ 6 mm。電源〜J12・J12〜J13 が各 10 mm、右端まで 16.86 mm
              ("J12", "Connector_IDC", "IDC-Header_2x32_P2.54mm_Latch_Horizontal", 135.18 + 11.52, 16.2, 90),
              ("J13", "Connector_IDC", "IDC-Header_2x05_P2.54mm_Latch_Horizontal", 246.95 + 11.52, 16.2, 90)]}
USER_RECTS = {"L": [("操作部（中身は未定）", 109, 191, 184, 203), ("ブリッジ 198x18.5", BRIDGE_X[0], BRIDGE_Y[0], 189, BRIDGE_Y[1])],
              "R": [("D85 名札 46x26", 103, 179, 149, 205), ("ブリッジ 198x18.5", 0, BRIDGE_Y[0], BRIDGE_X[1] - 189 - GAP, BRIDGE_Y[1])]}

# T5 の配置（12/22 08:57 の案、Codex の照合前）: 囲いのために H1・H2 をカードの作業版 P3・P4 と同じ位置へ戻し、
# ctrl を奥へ 11 mm、J12 を右端へ縦向き、J13 を手前の縁（pc と clk の間）、左の J21 を電源入口の右隣へ動かす。
T5 = REV.startswith("T5")
if T5:
    BAND["L"][1] = BAND["L"][1][:3] + (80.50, 12.48, 0)
    BAND["R"][2] = BAND["R"][2][:3] + (297 - 16.2, 155 - 39.37, 0)
    BAND["R"][3] = BAND["R"][3][:3] + (128.5 + 5.08, 210 - 16.2, -90)
    USER_RECTS["L"].append(("電源入口（部品は未定）", 24, 2, 77, 19))
    USER_RECTS["R"][0] = ("D85 名札 46x26", 103, 159, 149, 185)
    if REV >= "T5b":  # 09:22 の給電案: 板間の J21 を JST VH 4 極（3.96 mm、10 A）にする。1 番の位置は同じ
        for s_ in "LR":
            k_ = [k for k, e in enumerate(BAND[s_]) if e[0] == "J21"][0]
            BAND[s_][k_] = ("J21", "Connector_JST", "JST_VH_B4P-VH_1x04_P3.96mm_Vertical") + BAND[s_][k_][3:]

if REV >= "T5c" and T5:  # 09:41 の案: 5 V は右の母板で作り、左は J21 から受ける。左の J22 と入口の枠は無くす
    BAND["L"] = [e for e in BAND["L"] if e[0] != "J22"]
    USER_RECTS["L"] = [r for r in USER_RECTS["L"] if not r[0].startswith("電源入口")]

def read_csv(name):
    with open(os.path.join(HERE, name), encoding="utf-8-sig") as f:
        return list(csv.reader(f))

# 接続
pins = collections.defaultdict(dict)  # pins[ref][pin] = net
nets_side = collections.defaultdict(set)
for r in read_csv("main_pins.csv")[1:]:
    j, p, sig, ver = r[0], r[1], r[2], r[6]
    if "NC" in ver and "独立" in ver:
        continue
    pins[j][p] = sig
    nets_side[sig].add(SIDE_OF[j])
cross = sorted(s for s, v in nets_side.items() if len(v) == 2 and s not in ("VCC", "GND"))
link = {}
for r in read_csv("main_v2_LINK_trial_20261222.csv")[1:]:
    odd, sig, even = int(r[1]), r[2], int(r[3])
    if odd <= 60 and sig != "NC":
        link[str(odd)] = sig; link[str(even)] = "GND"
miss = [s for s in cross if s not in link.values()]
extra = [s for s in set(link.values()) if s != "GND" and s not in cross]
# 59・60 は両端とも独立の未接続（Codex 06:44 の返事）。ネットを付けない。
# 両方の LINK を奥向きの右角ヘッダにして、リボンを板の後ろで 45° 2 回折ると、L の k 番は R の 61-k 番に着く
# （折り返しで線の並びが左右逆になり、奇数と偶数も入れ替わる）。R の端子表はそれに合わせて鏡にする。
if REV in ("T0", "T1"):
    pins["L:J20"] = dict(link)
    pins["R:J20"] = {str(61 - int(k)): v for k, v in link.items()}
else:
    # T2: ブリッジの端子表（上面視、母板番号）。NC は両端ともネットを付けない
    for r in csv.DictReader(open(os.path.join(HERE, BRIDGE_CSV), encoding="utf-8-sig")):
        sig = r["signal"]
        if sig == "NC":
            continue
        pins["L:J20"][r["L_J20"]] = sig
        pins["R:J20"][r["R_J20"]] = sig
    bsig = set(v for v in pins["L:J20"].values() if v != "GND")
    report_bridge = [f"ブリッジの信号 {len(bsig)} 本、境界を越える信号で表に無いもの: {[s for s in cross if s not in bsig]}、"
                     f"表にあって境界を越えないもの: {sorted(s for s in bsig if s not in cross)}",
                     f"左右で同じ信号か: {sorted(pins['L:J20'].values()) == sorted(pins['R:J20'].values())}、"
                     f"GND 左 {list(pins['L:J20'].values()).count('GND')} 右 {list(pins['R:J20'].values()).count('GND')}"]
for side in "LR":
    pins[side + ":J21"] = {"1": "VCC", "2": "GND", "3": "VCC", "4": "GND"}  # 仮
# T1: DC 入口。BarrelJack_Horizontal の 1 = 中心ピン、2 = 外筒、3 = 外筒の切替接点（未接続）。中心が＋は仮で、実部品と AC アダプタの極性で確かめる
pins["J22"] = {"1": "VCC", "2": "GND"}  # J22 は左だけなので板の接頭辞を付けない（wire() の key と同じ形）
holes = {}
for r in csv.DictReader(open(os.path.join(HERE, "mech_j1_holes.csv"), encoding="utf-8-sig")):
    if r["plan"] == "plan2kai":
        holes[r["card"]] = r

if T5:
    for c, r in holes.items():
        x1, xl = float(r["j1_1_x"]), float(r["j1_last_odd_x"])
        for h, x in (("H1", x1 - 8.89), ("H2", xl + 6.35), ("H3", x1 - 8.89), ("H4", xl + 6.35)): r[h + "_x"] = x
        if c == "ctrl":
            for k in ("card_y1", "card_y2", "j1_1_y", "j1_even_row_y", "H1_y", "H2_y", "H3_y", "H4_y"): r[k] = float(r[k]) - 11

def place(fp, x, y, rot=0):
    fp.SetOrientationDegrees(rot)
    fp.SetPosition(pcbnew.VECTOR2I(MM(ORG[0] + x), MM(ORG[1] + y)))

def add_rect(board, layer, x1, y1, x2, y2, w=0.1):
    s = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_RECT); s.SetLayer(layer); s.SetWidth(MM(w))
    s.SetStart(pcbnew.VECTOR2I(MM(ORG[0] + x1), MM(ORG[1] + y1))); s.SetEnd(pcbnew.VECTOR2I(MM(ORG[0] + x2), MM(ORG[1] + y2)))
    board.Add(s)

def add_text(board, s, x, y, size=1.5, layer=pcbnew.User_1):
    t = pcbnew.PCB_TEXT(board); t.SetText(s); t.SetLayer(layer)
    t.SetPosition(pcbnew.VECTOR2I(MM(ORG[0] + x), MM(ORG[1] + y)))
    t.SetTextSize(pcbnew.VECTOR2I(MM(size), MM(size))); t.SetTextThickness(MM(size * 0.15))
    t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_LEFT); board.Add(t)

report = [f"両方の板に出る信号 {len(cross)} 本: {' '.join(cross)}", f"LINK の試案に無い信号: {miss}", f"LINK の試案にあって境界を越えない信号: {sorted(extra)}"]
if REV not in ("T0", "T1"):
    report += report_bridge
for side, B in BOARDS.items():
    board = pcbnew.BOARD()
    ds = board.GetDesignSettings()
    nc = ds.m_NetSettings.GetDefaultNetclass()
    nc.SetClearance(MM(0.2)); nc.SetTrackWidth(MM(0.3)); nc.SetViaDiameter(MM(0.7)); nc.SetViaDrill(MM(0.35))
    ds.m_MinClearance = MM(0.15); ds.m_TrackMinWidth = MM(0.15); ds.m_ViasMinSize = MM(0.6); ds.m_MinThroughDrill = MM(0.3)
    ds.m_CopperEdgeClearance = MM(0.4); ds.m_HoleToHoleMin = MM(0.5); ds.m_HoleClearance = MM(0.25)
    try:
        ns = ds.m_NetSettings
        pwr = pcbnew.NETCLASS("PWR"); pwr.SetClearance(MM(0.2)); pwr.SetTrackWidth(MM(0.6)); pwr.SetViaDiameter(MM(0.8)); pwr.SetViaDrill(MM(0.4))
        ns.SetNetclass("PWR", pwr); ns.SetNetclassPatternAssignment("VCC", "PWR"); ns.SetNetclassPatternAssignment("GND", "PWR")
    except Exception as e:
        report.append(f"netclass PWR skipped: {e}")
    refs = [SLOT[c] for c in B["cards"]] + [b[0] for b in BAND[side]]
    used = set()
    for ref in refs:
        key = side + ":" + ref if ref in ("J20", "J21") else ref
        used |= set(pins.get(key, {}).values())
    netinfo = {}
    for i, name in enumerate(sorted(used), start=1):
        ni = pcbnew.NETINFO_ITEM(board, name, i); board.Add(ni); netinfo[name] = ni
    def wire(fp, ref):
        key = side + ":" + ref if ref in ("J20", "J21") else ref
        pm = pins.get(key, {})
        for pad in fp.Pads():
            n = pm.get(pad.GetNumber())
            if n: pad.SetNet(netinfo[n])
    # カードのソケット（代役 PinHeader、90° で奇数番が右へ、偶数番が奥）
    for c in B["cards"]:
        r = holes[c]; ref = SLOT[c]; n = int(r["j1_pins"])
        name = f"PinHeader_2x{n // 2:02d}_P2.54mm_Vertical"
        fp = pcbnew.FootprintLoad(os.path.join(FPLIB, "Connector_PinHeader_2.54mm.pretty"), name)
        fp.SetReference(ref); fp.SetValue(f"{c} socket {n}"); fp.SetFPIDAsString(f"Connector_PinHeader_2.54mm:{name}")
        board.Add(fp); place(fp, float(r["j1_1_x"]), float(r["j1_1_y"]), 90); wire(fp, ref)
        p1 = [p for p in fp.Pads() if p.GetNumber() == "1"][0]; p2 = [p for p in fp.Pads() if p.GetNumber() == "2"][0]; p3 = [p for p in fp.Pads() if p.GetNumber() == "3"][0]
        d2 = (pcbnew.ToMM(p2.GetPosition().x - p1.GetPosition().x), pcbnew.ToMM(p2.GetPosition().y - p1.GetPosition().y))
        d3 = (pcbnew.ToMM(p3.GetPosition().x - p1.GetPosition().x), pcbnew.ToMM(p3.GetPosition().y - p1.GetPosition().y))
        if abs(d2[0]) > 0.01 or abs(d2[1] + 2.54) > 0.01 or abs(d3[0] - 2.54) > 0.01 or abs(d3[1]) > 0.01:
            report.append(f"{ref}: 番号の並びが合わない p2 {d2} p3 {d3}")
        add_text(board, c, float(r["card_x1"]) + 3, float(r["card_y1"]) + 8, 3.0)
        add_rect(board, pcbnew.User_2, float(r["card_x1"]), float(r["card_y1"]), float(r["card_x2"]), float(r["card_y2"]), 0.2)
        for h in ("H1", "H2", "H3", "H4"):
            hx, hy = float(r[h + "_x"]), float(r[h + "_y"])
            mh = pcbnew.FootprintLoad(os.path.join(FPLIB, "MountingHole.pretty"), "MountingHole_3.2mm_M3")
            mh.SetReference(f"{ref}{h}"); mh.SetValue("M3"); mh.Reference().SetVisible(False); mh.Value().SetVisible(False)
            board.Add(mh); place(mh, hx, hy)
            z = pcbnew.ZONE(board); z.SetIsRuleArea(True); z.SetLayerSet(pcbnew.LSET.AllCuMask())
            z.SetDoNotAllowTracks(True); z.SetDoNotAllowVias(True); z.SetDoNotAllowZoneFills(True)
            z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False); z.SetZoneName(f"{ref}{h} seat")
            o = z.Outline(); o.NewOutline()
            for k in range(32):
                a = 2 * math.pi * k / 32
                o.Append(MM(ORG[0] + hx + KEEPOUT_R * math.cos(a)), MM(ORG[1] + hy + KEEPOUT_R * math.sin(a)))
            board.Add(z)
    for ref, lib, name, x, y, rot in BAND[side]:
        fp = pcbnew.FootprintLoad(os.path.join(FPLIB, lib + ".pretty"), name)
        fp.SetReference(ref); fp.SetValue({"J20": "LINK 2x30" if REV in ("T0", "T1") else "BRIDGE 2x30 socket", "J21": "PWR", "J22": "DC", "J11": "io 2x30", "J12": "loader 2x32", "J13": "panel 2x05"}[ref])
        fp.SetFPIDAsString(f"{lib}:{name}")
        board.Add(fp); place(fp, x, y, rot); wire(fp, ref)
        if ref == "J20" and "PinHeader" in name:
            pp = {p.GetNumber(): p.GetPosition() for p in fp.Pads()}
            d2 = (pcbnew.ToMM(pp["2"].x - pp["1"].x), pcbnew.ToMM(pp["2"].y - pp["1"].y))
            d3 = (pcbnew.ToMM(pp["3"].x - pp["1"].x), pcbnew.ToMM(pp["3"].y - pp["1"].y))
            p1 = (round(pcbnew.ToMM(pp["1"].x) - ORG[0], 3), round(pcbnew.ToMM(pp["1"].y) - ORG[1], 3))
            report.append(f"[{side}] J20 1 番 {p1}、2 番の向き {d2}、3 番の向き {d3}")
    if REV not in ("T0", "T1"):
        gh = pcbnew.FootprintLoad(os.path.join(FPLIB, "MountingHole.pretty"), "MountingHole_2.5mm")
        gh.SetReference("H90"); gh.SetValue("bridge guide 2.5"); gh.Reference().SetVisible(False); gh.Value().SetVisible(False)
        gh.SetFPIDAsString("MountingHole:MountingHole_2.5mm")
        board.Add(gh); place(gh, *GUIDE[side])
    for (s, x1, y1, x2, y2) in USER_RECTS[side]:
        add_rect(board, pcbnew.User_2, x1, y1, x2, y2, 0.2); add_text(board, s, x1 + 1, y1 + 3, 2.0)
    add_rect(board, pcbnew.Edge_Cuts, 0, 0, B["w"], B["h"], 0.1)
    add_text(board, f"7400sCCP8 main {side} ({B['name']}) {REV} trial {B['w']}x{B['h']}", 5, B["h"] + 5, 3.0)
    out = os.path.join(HERE, f"main_{side}_{REV}.kicad_pcb")
    pcbnew.SaveBoard(out, board)
    # 数える
    cnt = collections.Counter()
    for n in used:
        cnt[n] = 0
    for fp in board.GetFootprints():
        for pad in fp.Pads():
            if pad.GetNetname():
                cnt[pad.GetNetname()] += 1
    single = sorted(n for n, k in cnt.items() if k == 1)
    report.append(f"[{side}] {B['name']} {B['w']}x{B['h']}: 部品 {len(board.GetFootprints())}、ネット {len(used)}、端子 {sum(cnt.values())}、1 端子だけのネット {len(single)}: {' '.join(single)}")
open(os.path.join(HERE, "build_main_report.txt"), "w", encoding="utf-8").write("\n".join(report) + "\n")
print("\n".join(report))
