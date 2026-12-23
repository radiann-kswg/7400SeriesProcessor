"""ニキシーの陽極切替を、ロジック側と信号・電源とも絶縁した形の下書き。card.json と pinspec を書き出す。
引数: 回路図の出力先（省くと card.json と pinspec だけ）。hw/ には何も書かない。"""
import copy, json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CARD = "nixie_iso"
sys.path.insert(0, str(ROOT / "scripts"))
import gen_card
P = "passive"

def spec(part, doc, pins, conf, note, day="2026-12-22"):
    return dict(part=part, package_pins=len(pins), source=dict(doc_id=doc, checked=day, method=note, confidence=conf),
                pins={str(i): dict(name=n, dir=d) for i, (n, d) in enumerate(pins, 1)})
def specs():
    # 二次側の IC は電源と戻りが VCC・GND ではないので、端子の番号と名前はそのままで電源の種類だけ passive にした写しを使う
    s = copy.deepcopy(gen_card.load_pinspec("74x14")[0]); s["part"] = "74x14-ISO"
    s["note"] = "74x14 の写し。二次側の V5S・GNDS で使うため、電源と GND の種類だけ passive にした。"
    for p in s["pins"].values():
        if p["dir"] in ("power", "ground"): p["dir"] = P
    ltv = json.loads((HERE.parent / "2026-12-22_panel/pinspec/LTV-851.json").read_text(encoding="utf-8"))
    return [s, ltv,
        spec("TL431-LP", "TI SLVS543S", [("REF", P), ("A", P), ("K", P)], 90, "平らな面を手前に置いて上から見ると左から REF・A・K（p.4 の LP の上面図を目視）。番号は KiCad 10 の Package_TO_SOT_THT:TO-92_Inline の穴（平らな面を手前にして左から 1・2・3）と記号 TL431LP に合わせた。同じ資料の Table 5-1 は LP の CATHODE を 1、REF を 3 と数えていて、穴の番号と向きが逆なので、表の番号では配線しない。実物の足での照合はまだ", "2026-12-23"),
        spec("7805-TO220", "KiCad 10 の L7805", [("VI", P), ("GND", P), ("VO", P)], 70, "KiCad の記号だけが根拠"),
        spec("ISO-DCDC", "TRACO THM 3-1212（2026-10-08 版、文字）", [("+VIN", P), ("-VIN", P), ("+VOUT", P), ("-VOUT", P)], 50, "番号は回路図の中だけの仮のもの。実物は DIP-24 で 1 が +Vin、23・24 が −Vin、13 が +Vout、12 が −Vout、11・15 は端子なし。基板にする前に差し替える")]

def ic(ref, part, device, role, wires, **nc):
    return dict(ref=ref, part=part, device=device, role=role, pins={str(i): n for i, n in enumerate(wires.split(), 1)}, nc={k[1:]: v for k, v in nc.items()})
def two(kind, ref, value, role, a, b): return dict(ref=ref, kind=kind, value=value, role=role, pins={"1": a, "2": b})

def card():
    free = "使わないゲート"
    c = [
        # ---- 一次側（ロジック側、VCC・GND） ----
        ic("U20", "74x240", "SN74ACT240N", "桁の LED を L で吸い込む。二次側の 5 V が無いと全桁を切る",
           "SEC_OK_n AN1 LK8 AN2 LK7 AN3 LK6 AN4 LK5 GND AN5 LK4 AN6 LK3 AN7 LK2 AN8 LK1 SEC_OK_n VCC"),
        ic("U21", "74x240", "SN74ABT240AN", "BCD と小数点の LED を L で吸い込む",
           "SEC_OK_n BCD0 NC BCD1 NC BCD2 NC BCD3 LK9 GND DP_LED LKB3 GND LKB2 GND LKB1 GND LKB0 SEC_OK_n VCC", n3=free, n5=free, n7=free),
        two("C", "C20", "0.1u", "U20 の電源", "VCC", "GND"), two("C", "C21", "0.1u", "U21 の電源", "VCC", "GND"), two("CP", "C22", "47u", "LED の電流の変動を受ける", "VCC", "GND"),
        two("R", "R40", "10k", "二次側の 5 V が無いとき H（全桁消灯）", "VCC", "SEC_OK_n"),
        two("R", "R39", "2.2k", "ケーブルが抜けたとき小数点を切る", "DP_LED", "GND")]
    for i in range(1, 9):
        c += [two("R", f"R{30+i}", "2.2k", f"ケーブルが抜けたとき {i} 桁目を切る", f"AN{i}", "GND"),
              two("R", f"R{20+i}", "200", f"{i} 桁目の LED 電流", "VCC", f"LA{i}"),
              ic(f"U{i}", "LTV-851", "LTV-851", f"{i} 桁目の陽極を入れる。1・2 番が一次側", f"LA{i} LK{i} EM{i} HV"),
              two("R", f"R{10+i}", "15k", f"{i} 桁目の陽極の電流", f"EM{i}", f"TA{i}")]
    c += [two("R", "R29", "240", "小数点の LED 電流", "VCC", "LA9"),
          ic("U9", "LTV-851", "LTV-851", "小数点の陰極を引く。1・2 番が一次側", "LA9 LK9 GNDS DPK_R"),
          two("R", "R19", "10k", "小数点の電流", "DPK", "DPK_R")]
    for b in range(4):
        c += [two("R", f"R{41+b}", "390", f"BCD{b} の LED 電流", "VCC", f"LAB{b}"),
              ic(f"U{10+b}", "LTV-851", "LTV-851", f"BCD{b} を渡す。1・2 番が一次側", f"LAB{b} LKB{b} GNDS BC{b}_n"),
              two("R", f"R{45+b}", "4.7k", f"BCD{b} の受け", "V5S", f"BC{b}_n")]
    c += [
        # ---- 境界をまたぐもの（上の U1〜U13 のほか） ----
        ic("U14", "LTV-851", "LTV-851", "二次側の 5 V が正常なら点灯を許す。向きが逆で、1・2 番が二次側、3・4 番が一次側", "OKA OKK GND SEC_OK_n"),
        ic("PS1", "ISO-DCDC", "THM 3-1212", "二次側の唯一の電源", "V12C GND V12S GNDS"),
        two("C", "C30", "22u 25V", "PS1 の入力", "V12C", "GND"), two("R", "R50", "4.7k", "切った後の V12C を下げる", "V12C", "GND"),
        # ---- 二次側（V12S・V5S・GNDS と高圧） ----
        two("C", "C31", "10u 25V", "PS1 の出力", "V12S", "GNDS"),
        ic("U16", "7805-TO220", "7805（TO-220）", "陰極選択 IC の 5 V", "V12S GNDS V5S"),
        two("C", "C32", "0.33u", "U16 の入力", "V12S", "GNDS"), two("C", "C33", "10u", "U16 の出力", "V5S", "GNDS"),
        ic("U15", "74x14-ISO", "型番未定（CMOS 入力、IOL 4 mA 以上）", "BCD を元の極性に戻し、74x141 を駆動する",
           "BC0_n BCDS0 BC1_n BCDS1 BC2_n BCDS2 GNDS BCDS3 BC3_n NC GNDS NC GNDS V5S", n10=free, n12=free),
        two("C", "C34", "0.1u", "U15 の電源", "V5S", "GNDS"),
        two("R", "R51", "10k 1%", "二次側 5 V の監視（上）", "V5S", "OKR"), two("R", "R52", "12k 1%", "二次側 5 V の監視（下）", "OKR", "GNDS"),
        ic("U17", "TL431-LP", "TL431", "二次側 5 V の監視", "OKR GNDS OKK"),
        two("R", "R53", "130", "U14 の LED 電流", "V5S", "OKA"), two("R", "R54", "1k", "U17 の待機電流で LED を光らせない", "OKA", "OKK"),
        two("R", "R1", "470k", "高圧の放電 A（上）", "HV", "HVA"), two("R", "R2", "470k", "高圧の放電 A（下）", "HVA", "GNDS"),
        two("R", "R3", "470k", "高圧の放電 B（上）", "HV", "HVB"), two("R", "R4", "470k", "高圧の放電 B（下）", "HVB", "GNDS"),
        two("DIODE", "D1", "P6KE200A", "昇圧器の異常で高圧が上がり続けるのを止める", "HV", "GNDS")]
    tube = lambda i: dict(ref=f"J{10+i}", note=f"{i} 桁目 IN-12B。番号は管の端子番号", signals=[f"TA{i}"] + [f"K{k}" for k in (0, 9, 8, 7, 6, 5, 4, 3, 2, 1)] + ["DPK"])
    nets = {"AN1..8": "走査回路から。H で点灯", "DP_LED": "走査回路から。H で小数点", "BCD0..3": "走査回路から。桁の値", "LK1..9": "桁と小数点の LED の陰極側", "LA1..9": "桁と小数点の LED の陽極側",
        "LKB0..3": "BCD の LED の陰極側", "LAB0..3": "BCD の LED の陽極側", "SEC_OK_n": "二次側の 5 V が正常なら L", "V12C": "カバーのスイッチを通った 12 V",
        "V12S": "二次側の 12 V", "V5S": "二次側の 5 V", "GNDS": "二次側の戻り。GND とつながない", "BC0..3_n": "絶縁の後の BCD。反転", "BCDS0..3": "二次側の BCD",
        "OKR": "監視の比較点", "OKA": "U14 の LED の陽極側", "OKK": "U14 の LED の陰極側", "HV": "高圧（約 180 V）", "HVA": "放電抵抗 A の中点", "HVB": "放電抵抗 B の中点",
        "EM1..8": "陽極のフォトカプラの出力", "TA1..8": "管の陽極", "K0..9": "数字の陰極（全桁共通）", "DPK": "小数点の陰極（全桁共通）", "DPK_R": "小数点の抵抗の先"}
    return dict(card=CARD, title="ニキシー陽極切替（絶縁形、下書き）", roles=["NIXIE"], status="draft",
        notes=["Codex の審査前。hw/ に入れない。高圧の通電・製造は保留。", "一次側（VCC・GND・V12C）と二次側（V5S・V12S・GNDS・高圧）を銅箔でも部品でもつながない。またぐのは U1〜U14 と PS1 だけ。",
               "nixie_141 は変更せず、J3 と J2 につないで二次側の 5 V で使う。", "高圧側の接続口は、低圧側と極数か形の違うものを使い、差し違えられないようにする。"],
        nets=nets, connector=dict(ref="J5", note="一次側。nixie_scan の J3 と同番。一次側の 5 V はここから", signals=["BCD0", "BCD1", "BCD2", "BCD3", "GND", "VCC"]),
        extra_connectors=[dict(ref="J1", note="一次側。nixie_scan の J4 と同番", signals=[f"AN{i}" for i in range(1, 9)] + ["DP_LED", "GND"]),
            dict(ref="J7", note="一次側。カバーのスイッチを通った 12 V", signals=["V12C", "GND"]),
            dict(ref="J3", note="二次側。nixie_141 の J1 と同番", signals=["BCDS0", "BCDS1", "BCDS2", "BCDS3", "GNDS", "V5S"]),
            dict(ref="J2", note="二次側。nixie_141 の J2 と同番", signals=[f"K{k}" for k in (*range(1, 10), 0)]),
            dict(ref="J6", note="二次側。昇圧モジュールの入力へ。線の途中に T125 mA のヒューズ", signals=["V12S", "GNDS"]),
            dict(ref="J4", note="二次側。昇圧器の出力から。中央は空き", signals=["HV", "NC", "GNDS"], nc={"2": "高圧と戻りを離すための空き"}),
            *[tube(i) for i in range(1, 9)]],
        components=c)

if __name__ == "__main__":
    data = card()
    (HERE / "pinspec").mkdir(exist_ok=True)
    def dump(p, d): p.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    for s in specs(): dump(HERE / "pinspec" / (s["part"] + ".json"), s)
    dump(HERE / "card.json", data)
    gen_card.PINSPEC_DIRS.insert(0, HERE / "pinspec")
    comps, nets, warnings = gen_card.check_card(data)
    # 陰極は接続口どうしを結ぶだけで、部品は別カードの nixie_141 にある
    known = [w for w in warnings if any(w == f"コネクタ信号 K{k} はどの部品にも接続されていない" for k in range(10))]
    warnings = [w for w in warnings if w not in known]
    print(f"部品 {len(comps)}、ネット {len(nets)}、既知の警告 {len(known)}（陰極は別カード）、そのほかの警告 {len(warnings)}")
    for w in warnings: print(" ", w)
    if len(sys.argv) > 1:
        out = Path(sys.argv[1]).resolve(); (out / CARD).mkdir(parents=True, exist_ok=True)
        gen_card.CARDS = out
        gen_card.write_wiring(CARD, data, comps, nets, known + warnings)
        sch = gen_card.write_schematic(CARD, data, comps)
        cli = gen_card.find_cli()
        if cli:
            n = gen_card.run_erc(cli, sch); print(f"ERC 違反 {n} 件"); warnings += ["ERC"] * n
    raise SystemExit(bool(warnings))
