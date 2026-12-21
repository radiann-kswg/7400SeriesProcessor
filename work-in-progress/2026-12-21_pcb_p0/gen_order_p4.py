"""P3（mul は P4）の ORDER.md を作る。支柱の穴の銅禁止を GND 面まで 4.01 mm に広げ、J1 の部品番号を右端へ移した版。部品・外形・穴・配線の経路は P1 のまま。
python3 gen_order_p4.py <parts.json> <measure.json> <out_repo_dir> <card>...
parts.json は端末の dump_parts.py、measure.json は fab_rev.ps1 の出力から拾った値。"""
import json, collections, os, sys
parts_json, measure_json, OUT = sys.argv[1:4]
ONLY = sys.argv[4:]
d = json.load(open(parts_json, encoding='utf-8'))
M = json.load(open(measure_json, encoding='utf-8'))
REV = {"mul": "P4"}  # 書いていないカードは P3
TITLE = {"mul": "mul カード（4 bit × 4 bit 乗算器）", "alu8": "alu8 カード（8 bit ALU）", "ram": "ram カード（16 × 8 bit RAM）",
         "acc": "acc カード（A レジスタ）", "rsel": "rsel カード（R バスの選択とゼロ判定）", "bsel": "bsel カード（B 入力の選択と表示）"}
P0 = {"mul": "61 × 36", "alu8": "81 × 57", "ram": "94 × 36", "acc": "71 × 46", "rsel": "94 × 59"}
FIVE = "[先行 5 枚の回路審査](../../../../work-in-progress/2026-12-21_reviewed_five.md)"
BSEL = "[bsel・io の回路審査](../../../../work-in-progress/2026-12-21_reviewed_bsel_io.md)"
NOTE_FONT = "DotGothic16 v1.101 の 1 px = 0.20 mm・字枠 3.2 mm"
LOGO_SVG = "[採用された輪郭](../../main/silk/LustrousTechnica-Instrument.svg)"
LED = {
 "acc": f"- [x] D1〜D8 の下に A0〜A7、列の左に「H で点灯」を、どちらも {NOTE_FONT} で印刷した（[設計書](../DESIGN.md)の指定）。上位桁 A7 を左にした",
 "rsel": f"- [x] D1〜D8 の下に R0〜R7、列の左に「0 点灯」を、どちらも {NOTE_FONT} で印刷した（[設計書](../DESIGN.md)の指定。00h で全点灯）。上位桁 R7 を左にした",
 "bsel": f"- [x] D1〜D8 の下に B0〜B7、列の左に「H で点灯」を、どちらも {NOTE_FONT} で印刷した（[設計書](../DESIGN.md)の「シルクには信号名と点灯極性を記す」による）。上位桁 B7 を左にした",
}
EXTRA_A = {
 "mul": [],
 "alu8": ["- [ ] U1・U2 の下の型番は `card.json` の `device` どおり SN74S181NC と印刷してある。手持ちの現物の刻印（末尾の記号）と照合した", "- [x] U1・U2（SN74S181N）の列間隔が 15.24 mm（600 mil）であることを手持ちの現物で確かめた。2026-12-21 に所有者が足の外側どうしを測って約 16.1 mm。TI の外形図では 600 mil 品の列の幅が 14.99〜15.49 mm（足先は 0〜15° 開く）、本体の幅が 13.21〜14.22 mm、300 mil 品は足先の外側でも 10.80 mm 以下なので、600 mil 品と判定した。基板の 600 mil の DIP-24 ソケットのままでよい"],
 "ram": [], "acc": [LED["acc"]], "rsel": [LED["rsel"]], "bsel": [LED["bsel"]],
}
EXTRA_F = {}
# 逆向き＋1 列ずれ（Codex の検査 work-in-progress/2026-12-21_pcb_pair.md 3 章）: 重なる極数と、本体の VCC と向き合うカード側
REVERSE = {"alu8": ("38/40", "F6・F7"), "mul": ("22/24", "P6・P7"), "ram": ("26/28", "DO6・DO7"), "acc": ("20/22", "A6"),
           "bsel": ("34/36", "B7"), "rsel": ("38/40", "J1 の 38 番 GND（本体の 1 番 VCC と向き合う。逆側もカードの 1 番 VCC が本体の 38 番 GND と向き合う）")}
FPNAME = {
 "Package_DIP:DIP-24_W15.24mm_Socket": "DIP-24 ソケット 600 mil",
 "Package_DIP:DIP-20_W7.62mm_Socket": "DIP-20 ソケット 300 mil",
 "Package_DIP:DIP-16_W7.62mm_Socket": "DIP-16 ソケット 300 mil",
 "Package_DIP:DIP-14_W7.62mm_Socket": "DIP-14 ソケット 300 mil",
 "Capacitor_THT:C_Disc_D5.0mm_W2.5mm_P5.00mm": "積層セラミック、足の間隔 5.0 mm",
 "Capacitor_THT:CP_Radial_D5.0mm_P2.00mm": "電解、Ø5 mm・足の間隔 2.0 mm",
 "LED_THT:LED_D3.0mm": "Ø3 mm 砲弾形（1 番が陰極）",
 "Resistor_THT:R_Array_SIP9": "SIP-9 集合抵抗（共通端子が 1 番）",
 "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P7.62mm_Horizontal": "1/4 W アキシャル抵抗、足の間隔 7.62 mm",
}
def hdr(fp):
    n = fp.split("_2x")[1].split("_")[0]
    return f"2.54 mm 2 列ピンヘッダ 2×{int(n)}（カード裏へ出す）"
for c in ONLY:
    v, m = d[c], M[c]
    parts = sorted([p for p in v["parts"] if not p["ref"].startswith("H")], key=lambda p: (p["ref"].rstrip("0123456789"), int(''.join(ch for ch in p["ref"] if ch.isdigit()))))
    groups = collections.OrderedDict()
    for p in parts:
        fp = p["fp"]
        assert p["ref"].startswith("J") or fp in FPNAME, fp
        if p["ref"].startswith("U"): key = (FPNAME[fp], "")
        elif p["ref"].startswith("J"): key = (hdr(fp), "")
        elif p["ref"].startswith("D"): key = (FPNAME[fp], "黄" if "Yellow" in p["value"] else p["value"])
        else: key = (FPNAME[fp], p["value"])
        groups.setdefault(key, []).append(p["ref"])
    rows = [f"| {', '.join(refs)} | {name} | {value or '—'} | {len(refs)} |" for (name, value), refs in groups.items()]
    ics = [f"{p['ref']} {p['value']}" for p in parts if p["ref"].startswith("U")]
    j1 = [p for p in parts if p["ref"] == "J1"][0]
    npins = int(j1["fp"].split("_2x")[1].split("_")[0]) * 2
    review = BSEL if c == "bsel" else FIVE
    size = f"{v['w']:.0f} × {v['h']:.0f}"
    R = REV.get(c, "P3")
    silk = "版の行" + ("と LED の信号名" if c in LED else "") + "を DotGothic16 に替え、メーカーロゴを足した"
    if c == "mul":
        hist = f"P2 はシルクだけの変更（{silk}）。P3 で J1 の上の帯にあった書体の試験パターンを外した（2026-12-21 の所有者の指示: 点検用の文字は発注用のデータに入れない。配線を変えないために帯の高さ 6 mm は空きのまま残した）"
        old = "P0〜P3"
    else:
        hist = f"P2 はシルクだけの変更（{silk}）"
        old = ("P0〜P2" if c in P0 else "P1・P2")
    rev = (f"- 版: {R}（2026-12-21）。直前の版からの変更は 2 つ。(1) 支柱の穴 4 個の銅の禁止範囲を広げた（32 角形の頂点の半径 4.00 → 4.03 mm。GND 面の端が穴の中心から 3.98 → 4.01 mm になり、半径 4.0 mm の内側に銅が無い。[独立検査](../../../../work-in-progress/2026-12-21_pcb_p23_audit.md)の指摘）。"
           f"(2) J1 の部品番号を左端から右端（最終番と H2 の間）へ移した（左端では 1 番印と重なっていた）。部品の位置・外形・穴・配線の経路は P1 と同じで、変わったのは表裏の GND 面の穴まわりと表のシルク。{hist}。{old} の ZIP は発注に使わない")
    if c in P0:
        rev += f"。P0 から P1 への変更は、支柱の穴のまわりの銅の禁止、IC の型番、J1 の 1 番印を表と裏の両方へ、外形 {P0[c]} → {size} mm"
    px = "1 px = 0.15 mm と 0.20 mm"
    fonts = "でんきチップと DotGothic16 "
    txt = f"""# {TITLE[c]}の PCB 発注チェックリスト（{R}）

[`collection/pcb-demo/ORDER_CHECKLIST.md`](../../../../collection/pcb-demo/ORDER_CHECKLIST.md) から、裸基板（PCB だけ）の発注に当てはまる項目を写した。部品実装（PCBA）の項目は適用外（D38: 挿入部品・IC 全数ソケット・全数手はんだ）。**発注前の A〜E がすべて確認済みになるまで発注しない。** 発注・支払い・JLCPCB へのログインは所有者だけが行う。

- 対象: 7400sCCP8 の {c} カード 1 枚。状態 reviewed（2026-12-21、{review}）
- 基板: [`{c}.kicad_pcb`]({c}.kicad_pcb)（KiCad 10.0.9）、設計規則 [`{c}.kicad_dru`]({c}.kicad_dru)。作り方と道具は [基板の作業ログ](../../../../work-in-progress/2026-12-21_pcb_p0_claude.md)
{rev}
- 製造データ: Git に入れない。`hw/.temp/fab/7400sCCP8_{c}_{R}_2026-12-21_gerber.zip`（Gerber 7 層、Excellon のドリル PTH・NPTH）
- 仕様: 2 層 FR-4、板厚 1.6 mm、外形 {size} mm、最小線幅 0.30 mm、最小穴 0.35 mm（ビア {v['vias']} 個）、銅箔と基板端の間 0.5 mm 以上、両面 GND 面
- 発注日:
- 発注枚数:

---

## A. 設計データ

- [x] status が reviewed。基板化は reviewed のカードだけ（AGENTS.md）
- [x] 回路図の部品と端子ごとのネットを基板のパッドと照合して差分 0（{m['pads']} 端子）。回路図の Footprint 欄が空なので、KiCad の parity の代わりに `parity.py` で照合した
- [x] IC は全数 DIP ソケットの外形（{', '.join(ics)}）。各ソケットの切り欠きと 1 番の角パッドを 3D 表示で確かめた
- [x] 書体の使い分けは 2026-12-21 の所有者決定どおり。でんきチップ（x8y12pxDenkiChip v1.100）は大きい英数字（カード名と IC の型番）だけ、和文・LED の信号名・版の行は DotGothic16（v1.101）、部品番号と 1 番印は KiCad 標準の 1.0 mm 以上（[D83](../../../../docs/REQUIREMENTS.md)）
- [x] シルクのカード名はでんきチップの 1 px = 0.20 mm・字枠 2.4 mm。その下の版の行（J1 の版、PCB の版と日付）は DotGothic16 の 1 px = 0.15 mm・字枠 2.4 mm。J1 の 1 番印は J1 の 1 番の左に、表と裏の両方へ置いた。J1 の部品番号は右端（最終番と H2 の間）に置き、1 番印と離した
- [x] 各ソケットのすぐ下に IC の型番（`card.json` の `device` の全文）をでんきチップの 1 px = 0.20 mm で印刷した。U 番号・切り欠きの印・1 番の角パッドは標準の表示のまま（[D84](../../../../docs/REQUIREMENTS.md)）
- [x] メーカーロゴ（LustrousTechnica Instrument）を表の空きに高さ 10.0 mm・幅 9.0 mm で印刷した。{LOGO_SVG}を縮めただけで、形は変えていない。場所は基板の左上から ({m['logo'][0]:.1f}, {m['logo'][1]:.1f}) mm。部品の外形・部品番号・ほかのシルク・ビア・支柱の禁止範囲に重ねていない（配線の上には掛かる）
- [ ] ロゴは原寸（高さ 20.25 mm）の約半分なので、レンズの細い隙間（原寸で約 0.25 mm、この大きさで約 0.12 mm）はつぶれる見込み。刷り上がりを現物で確かめた
""" + "\n".join(EXTRA_A[c]) + ("\n" if EXTRA_A[c] else "") + f"""- [ ] M3 支柱の穴（Ø3.2 mm の NPTH 4 個）の位置と径を実部品で確かめた。いまの値は J1 の 1 番を原点にした仮置き: H1 (−8.89, −1.27)、H2 (最後の奇数番 + 6.35, −1.27)、H3・H4 は H1・H2 と同じ x で上辺から 4.0 mm。D14 の非対称は H1 だけを 1 番側へ 2.54 mm 外へずらしたもの。高さ 11 mm、穴径、ずらし量、逆向きで通電端子より先に支柱が当たるか、隣のスロットとの干渉は未確認。非対称の穴だけでは電気接触を止められない
- [ ] 逆向き（手前の H1 と H2 を入れ替える 180° 回転）では J1 が 1 列（2.54 mm）ずれ、{REVERSE[c][0]} 極のパッドの中心が本体側と重なる。このとき本体の VCC と向き合うカード側は {REVERSE[c][1]}（[取付の検査記録](../../../../work-in-progress/2026-12-21_pcb_pair.md) 3 章。電気接触を実証したものではない）。無通電で、通常の逆向きとこの 1 列ずれの両方について、接点が触れる前に嵌合品の端の壁・キー・支柱で止まるかを実物で確かめた。止まらないなら案内板かキー付きの部品を決めてから取付を確定する
- [ ] 支柱とねじの実寸・公差で両面の座面を照合し、金具と配線の絶縁を確認した。各穴の中心から半径 4.0 mm の中に配線・ビア・GND 面を置いていない（穴の中心から最寄りの配線の銅端まで {m['seat']}、GND 面まで 4.01 mm。加工の公差は含まない設計値）。座金や支柱の座面が直径 8.0 mm を超えるなら範囲を広げて配線をやり直す。裏面に置く J1 の向きは実装面からも確認した
- [ ] J1（{npins} 極）の嵌合品の部品図で、1 番の位置・向き・嵌合高さを本体側と照合した（所有者決定: 1 番印と嵌合の向きは発注前の配置確認で見る）
- [ ] J1 はヘッダの樹脂部をカードの裏に置き、表ではんだ付けしてピンを裏へ出す。パッドの並びは本体のソケットを上から見た並びと同じ。この向きを [版 A の端子表](../../../../docs/design/J1.md) と本体の図で照合した

## B. 検証

- [x] ERC 0（{review}）
- [x] 回路図と基板の端子照合 0 件（A の 2 項目め）
- [x] DRC 0・未配線 0（`kicad-cli pcb drc --severity-all`、`{c}.kicad_dru` を適用）
- [x] KiCad 標準の文字は高さ 1.0 mm・線 0.15 mm 以上。{fonts}は 1 px ごとの塗りつぶし図形で入れてあり（{px}）、DRC の文字の検査は効かない。線と隙間のつぶれは Gerber ビューアと現物で見る（D の 2 項目め）
- [x] Edge.Cuts が閉じた長方形
- [x] 銅箔と基板端の間が 0.5 mm 以上（DRC の規則と GND 面の設定。配線は基板端から {m['track_edge']} mm 以上、パッドは {m['pad_edge']} mm 以上離れている）
- [x] 最小線幅が 0.25 mm 以上（信号 0.30 mm、VCC・GND 0.60 mm）
- [x] 支柱の穴 4 個のまわり直径 8.0 mm に配線・ビア・GND 面が無い（KiCad のルールエリアは頂点の半径 4.03 mm の 32 角形。`seat_check.py` で GND 面まで 4.01 mm）
- 適用外: 工具穴とマスク開口（組立なし）、V-cut（単体）

## C. 部品（手はんだ。JLCPCB には渡さない）

- 適用外: LCSC 部品番号、Basic と Extended の区別、組立在庫（PCB だけの発注）
- [ ] 下の部品表の外形どおりの部品をそろえた。足の間隔が外形と違うものは、穴とランドを直してから発注する
- [ ] J1 のヘッダの長さを、本体との間隔（約 11 mm、未確定）に合わせて選んだ

| 記号 | 部品と外形 | 値 | 数 |
|---|---|---|---:|
""" + "\n".join(rows) + f"""

## D. 製造データ

- [x] Gerber（F.Cu・B.Cu・F.Mask・B.Mask・F.Silkscreen・B.Silkscreen・Edge.Cuts）とドリル（PTH・NPTH、mm）を出した
- [ ] JLCPCB の Gerber ビューアで全層を見て、外形・穴・シルクの向き・表裏の 1 番印・型番・和文・ロゴを確かめた（発注画面で所有者）
- 適用外: BOM・CPL（組立なし）

## E. 発注

- [ ] A の未確認の項目（支柱の穴と座面、逆向きの挿し間違い、J1 の嵌合と向き）を解決し、必要なら基板を直して B と D をやり直した
- [ ] 仕様を 2 層・1.6 mm・最小枚数で入れ、ほかは標準のままにした
- [ ] Muse の見積もりと対象 ZIP の版・仕様・数量が一致し、第 1 弾の全回の基板製造費＋送料が計 45,000 円以内（D20、部品別枠）
- [ ] 発注と支払いは所有者が行った

## F. 発注後

- [ ] 届いた基板の外形・穴、ソケットとヘッダの挿さり具合、本体との嵌合を確かめた
""" + "\n".join(EXTRA_F.get(c, [])) + ("\n" if EXTRA_F.get(c) else "") + """- [ ] 通電前の導通と、通電・動作の確認結果を記録した
- [ ] 見積もりの内訳は公開リポジトリに書かず、`.private/` に残した
"""
    os.makedirs(f"{OUT}/hw/cards/{c}/pcb", exist_ok=True)
    open(f"{OUT}/hw/cards/{c}/pcb/ORDER.md", "w", encoding="utf-8", newline="\n").write(txt)
    print(c, len(txt.splitlines()))
