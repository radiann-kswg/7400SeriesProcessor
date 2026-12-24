"""右の母板の 12 V 入口・5 V・監視の下書き。card.json と pinspec を書き出す。
引数: 回路図の出力先（省くと card.json と pinspec だけ）。hw/ には何も書かない。"""
import json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CARD = "power_entry"

# 端子表の下書き。どれもメーカー資料の文字を読んだ段階で、頁の図の目視は未了。confidence は目視までの仮の値。
def spec(part, doc, pins, conf=80, note="頁の図は未目視", day="2026-12-22"):
    return dict(part=part, package_pins=len(pins), source=dict(doc_id=doc, checked=day, method=note, confidence=conf),
                pins={str(i): dict(name=n, dir=d) for i, (n, d) in enumerate(pins, 1)})
P = "passive"
SPECS = [
    spec("OKR-T6", "Murata OKR-T/6-W12 series, MDC_OKR-T/6-W12 B07", [("ON/OFF", P), ("+VIN", "power"), ("GND", "ground"), ("+VOUT", P), ("TRIM", P)]),
    spec("LM339", "TI SLCS006Z", [("1OUT", "open_collector"), ("2OUT", "open_collector"), ("VCC", "power"), ("2IN-", "input"), ("2IN+", "input"), ("1IN-", "input"), ("1IN+", "input"),
                                 ("3IN-", "input"), ("3IN+", "input"), ("4IN-", "input"), ("4IN+", "input"), ("GND", "ground"), ("4OUT", "open_collector"), ("3OUT", "open_collector")], 95, "p.4 の Figure 5-1 と Table 5-1 を目視（14 本とも一致）", "2026-12-23"),
    spec("LM4040-LP", "TI SLOS456Q", [("NC/A", P), ("K", P), ("A", P)], 95, "p.4 の Figure 5-3（LP、下から見た図）と Table 5-1 を目視。1 番は開放か陽極へ", "2026-12-23"),
    spec("TL431-LP", "TI SLVS543S", [("REF", P), ("A", P), ("K", P)], 90, "平らな面を手前に置いて上から見ると左から REF・A・K（p.4 の LP の上面図を目視）。番号は KiCad 10 の Package_TO_SOT_THT:TO-92_Inline の穴（平らな面を手前にして左から 1・2・3）と記号 TL431LP に合わせた。同じ資料の Table 5-1 は LP の CATHODE を 1、REF を 3 と数えていて、穴の番号と向きが逆なので、表の番号では配線しない。実物の足での照合はまだ", "2026-12-23"),
    spec("BT152", "WeEn BT152-600R, 2018-09-05, p.2", [("K", P), ("A", P), ("G", P)]),
    spec("NPN-EBC", "onsemi 2N3903/D Rev. 9 (2021-08), p.1", [("E", P), ("B", P), ("C", P)], 90, "2N3904。p.1 の記号と外形の図（TO-92、CASE 29 STYLE 1）を目視: 1 = EMITTER、2 = BASE、3 = COLLECTOR。印字の面を手前、足を下にして左から 1・2・3。この資料には Obsolete の表示がある。別のメーカーの同名品を使うときは、そのメーカーの資料で照合し直す", "2026-12-24"),
    spec("PNP-EBC", "onsemi 2N3906/D Rev. 4 (2010-02), p.1", [("E", P), ("B", P), ("C", P)], 90, "2N3906。p.1 の記号と外形の図（TO-92、CASE 29 STYLE 1）を目視: 1 = EMITTER、2 = BASE、3 = COLLECTOR。印字の面を手前、足を下にして左から 1・2・3", "2026-12-24"),
    spec("SCHOTTKY-SUPPLY", "onsemi 1N5820/D Rev. 11 (2023-11), p.1", [("K", "power_out"), ("A", P)], 90, "1N5822。p.1 を目視: 軸リード（DO-201AD、CASE 267-05 STYLE 1）、帯のある側が陰極（K）。VBULK の唯一の供給元として扱うため、2 端子の DIODE と別に置く", "2026-12-24"),
    spec("INDUCTOR", "10 µH・直流 6 A 以上（型番未選定）", [("1", P), ("2", "power_out")], 80, "極性なし。VIN_U1 の唯一の供給元として扱うため、2 番を供給側に置く"),
    spec("REF5-DIP8", "Linear Technology LT1236 データシート（LT/GP 0695、© 1995）p.2", [("NC", "nc"), ("VIN", "power"), ("NC", "nc"), ("GND", "ground"), ("TRIM", P), ("VOUT", P), ("NC", "nc"), ("NC", "nc")], 95, "p.2 の N8（8-Lead PDIP）の上面図を目視（8 本とも一致）。1・3・7・8 番の NC は中でつながっていて、外に何もつながない。5 番の TRIM は開放で使う。2026-12-24 にメーカー（Analog Devices）の製品の頁から取った版で、1995 年の版のまま", "2026-12-24"),
    spec("FUSE", "5×20 mm の管ヒューズ", [("1", P), ("2", P)], 95, "極性なし"),
]

def ic(ref, part, device, role, wires, supply=None, **nc):
    pins = {str(i): n for i, n in enumerate(wires.split(), 1)}
    d = dict(ref=ref, part=part, device=device, role=role, pins=pins, nc={k[1:]: v for k, v in nc.items()})
    return d | (dict(supply=supply) if supply else {})
def two(kind, ref, value, role, a, b):
    return dict(ref=ref, kind=kind, value=value, role=role, pins={"1": a, "2": b})

def card():
    comps = [
        # 入口
        ic("F1", "FUSE", "速断 3.15 A 250 V", "過電流とクローバ動作時の遮断", "VIN12 FUSED"),
        two("SW", "SW1", "3 A 以上・直流", "電源スイッチ", "FUSED", "VIN"),
        two("R", "R1", "4.7k", "切った後の VIN を下げる", "VIN", "GND"),
        ic("D1", "SCHOTTKY-SUPPLY", "1N5822", "逆接を止め、入力が落ちたとき C1 の逆流を止める", "VBULK VIN"),
        two("CP", "C1", "1000u 25V", "断予告から降圧器が止まるまでの保持", "VBULK", "GND"),
        ic("L1", "INDUCTOR", "10 µH 6 A 以上、15 A で 7 µH 以上", "降圧器の上側が短絡したとき、5 V へ流れ込む電流の立ち上がりを抑える", "VBULK VIN_U1"),
        two("R", "R30", "2.2 1W", "L1 と C2 の共振を抑える", "VBULK", "VIN_U1"), two("C", "C2", "22u 25V", "降圧器の入力。増やすと短絡時に 5 V へ移る電気も増える", "VIN_U1", "GND"),
        two("DIODE", "D3", "P6KE15A", "入力のサージ。D1 の後に置き、逆接でヒューズを飛ばさない", "VBULK", "GND"),
        two("R", "R2", "2.2k", "12 V の通電表示", "VBULK", "LED12"), two("LED", "D4", "黄", "12 V の通電表示", "GND", "LED12"),
        # 降圧
        ic("U1", "OKR-T6", "OKR-T/6-W12-C", "12 V から 5 V", "EN VIN_U1 GND VCC TRIM", "VIN_U1"),
        two("R", "R3", "274 0.1%", "出力の設定（主）", "TRIM", "GND"),
        two("R", "R4", "3.6k 1%", "出力の設定（微調整の下限）", "TRIM", "TRIM_W"),
        two("R", "RV1", "10k 25 回転", "出力の微調整。J10 と REF5 の差で合わせる", "TRIM_W", "GND"),
        two("CP", "C3", "220u 10V", "降圧器の出力", "VCC", "GND"), two("C", "C4", "10u 10V", "降圧器の出力", "VCC", "GND"),
        # 基準と監視
        two("R", "R5", "4.7k", "基準の電流", "VBULK", "VREF"),
        ic("U3", "LM4040-LP", "LM4040A25ILP", "断予告・左の監視・待ち時間の基準", "GND VREF GND"),
        two("C", "C5", "100n", "基準", "VREF", "GND"),
        ic("U6", "REF5-DIP8", "LT1236ACN8-5", "J10 の監視の基準。出力の調整もこれを基準にする", "NC VBULK NC GND NC REF5 NC NC", "VBULK",
           n1="資料が接続を禁じる", n3="資料が接続を禁じる", n5="調整に使わない", n7="資料が接続を禁じる", n8="資料が接続を禁じる"),
        two("C", "C14", "100n 25V", "U6 の電源", "VBULK", "GND"),
        ic("U2", "LM339", "LM339AN", "断予告、左右の 5 V、左の 5 V が無いときの停止",
           "VL_OK PF_n VBULK VREF PFI VREF VLI REF5 VRI TIMER VREF GND EN VR_OK", "VBULK"),
        two("C", "C6", "100n 25V", "U2 の電源", "VBULK", "GND"),
        two("R", "R6", "29.4k 1%", "断予告の分圧（上）", "VBULK", "PFI"), two("R", "R7", "10.2k 1%", "断予告の分圧（下）", "PFI", "GND"),
        two("R", "R8", "1M", "断予告の戻り幅", "PF_n", "PFI"), two("C", "C7", "2.2n", "断予告", "PFI", "GND"),
        two("R", "R9", "9.53k 0.1%", "左の分圧（上）", "SENSE_L", "VLI"), two("R", "R10", "10.2k 0.1%", "左の分圧（下）。断線で L", "VLI", "GND"),
        two("R", "R11", "2.2M", "左の戻り幅", "VL_OK", "VLI"), two("C", "C8", "2.2n", "左の監視", "VLI", "GND"),
        two("R", "R12", "100 1%", "しきい値を REF5 より 1.0% 上へ置く", "SENSE_R", "VRI"), two("R", "R13", "10.2k 1%", "同じ分圧の下。監視線の断線で L", "VRI", "GND"),
        two("R", "R14", "150k 1%", "右の戻り幅", "VR_OK", "VRI"), two("C", "C9", "10n", "右の監視。1 µs", "VRI", "GND"),
        two("R", "R15", "10k", "H へ引く", "VCC", "PF_n"), two("R", "R16", "10k", "H へ引く", "VCC", "VL_OK"), two("R", "R17", "10k", "H へ引く", "VCC", "VR_OK"),
        # 左が立たなければ止める
        two("R", "R18", "100k", "待ち時間", "VBULK", "TIMER"), two("R", "R19", "47k", "待ち時間", "TIMER", "GND"), two("C", "C10", "2.2u", "待ち時間", "TIMER", "GND"),
        ic("Q2", "NPN-EBC", "2N3904", "左の 5 V が正常なら待ち時間を戻す", "GND Q2B TIMER"), two("R", "R20", "220k", "Q2 のベース", "VL_OK", "Q2B"),
        two("R", "R21", "100k", "J21 が抜けたら H", "VBULK", "LOOP"), two("R", "R22", "100k", "Q1 のベース", "LOOP", "Q1B"),
        ic("Q1", "NPN-EBC", "2N3904", "J21 が抜けていたら降圧器を止める", "GND Q1B EN"),
        # 合成
        ic("U5", "74x11", "SN74HC11N", "三つがそろったときだけ H", "PF_n VL_OK PWR VCC VCC PWR_LED GND NC GND GND GND PWR VR_OK VCC", n8="使わないゲート。入力は GND"),
        two("C", "C11", "100n", "U5 の電源", "VCC", "GND"),
        two("R", "R23", "1k", "許可の表示", "PWR_LED", "LEDOK"), two("LED", "D5", "緑", "電源の許可", "GND", "LEDOK"),
        # 過電圧（監視とは別の部品で閉じる）
        two("R", "R24", "11.8k 0.1%", "過電圧の分圧（上）", "VCC", "OVR"), two("R", "R25", "10k 0.1%", "過電圧の分圧（下）", "OVR", "GND"), two("C", "C12", "220p", "過電圧の雑音除け", "OVR", "GND"),
        ic("U4", "TL431-LP", "TL431BCLP", "過電圧の判定", "OVR GND OVK"),
        two("R", "R26", "1k", "U4 が働くまで Q3 を切る", "VCC", "OVB"), two("R", "R27", "220", "Q3 のベース", "OVB", "OVK"),
        ic("Q3", "PNP-EBC", "2N3906", "サイリスタのゲートを押す", "VCC OVB OVG"),
        two("R", "R28", "47", "ゲートの電流", "OVG", "SCRG"), two("R", "R29", "220", "漏れで点弧させない", "SCRG", "GND"), two("C", "C13", "22n", "雑音で点弧させない", "SCRG", "GND"),
        ic("D2", "BT152", "BT152-600R", "5 V を短絡してヒューズを切る", "GND VCC SCRG"),
    ]
    nets = dict(VIN12="J22 の中心。12 V", FUSED="ヒューズの後", VIN="スイッチの後", VBULK="D1 の後の保持電源。下がり始めを断予告が見る", LED12="表示の陽極",
        EN="降圧器の許可。開放で動作、L で停止", TRIM="出力の設定", TRIM_W="微調整の途中", VREF="2.5 V の基準", REF5="5.000 V の基準", VIN_U1="降圧器の入力", PFI="断予告の比較点", VLI="左の比較点", VRI="右の比較点",
        PF_n="断予告。L で予告", VL_OK="左の 5 V が正常で H", VR_OK="右の J10 の 5 V が正常で H", TIMER="左の 5 V を待つ時間", LOOP="左の母板で GND へ落とす折返し。抜けると H",
        Q1B="Q1 のベース", Q2B="Q2 のベース", SENSE_L="左の母板の 5 V を測る線", SENSE_R="右の J10 の 5 V を測る線", PWR="両側の電源が正常で予告が無い。L で実行と書込みを禁止",
        PWR_LED="表示用の同じ信号", LEDOK="表示の陽極", OVR="過電圧の比較点", OVB="Q3 のベース", OVK="U4 の出力", OVG="Q3 のコレクタ", SCRG="サイリスタのゲート")
    return dict(card=CARD, title="右の母板の 12 V 入口・5 V・監視（下書き）", roles=[], status="draft",
        notes=["Codex の審査前。hw/ に入れない。現行の図面の入口に 12 V をつながない。", "左の母板では J21 の 5 番を 5 V の一番遠い側、6 番を GND につなぐ。"],
        nets=nets, connector=dict(ref="J21", note="左の母板へ。5 V・GND 各 2 極と監視線 2 本", signals="VCC VCC GND GND SENSE_L LOOP".split()),
        extra_connectors=[dict(ref="J22", note="12 V の入口。中心が +", signals=["VIN12", "GND"]),
                          dict(ref="J24", note="監視の出力。7 番は J10 の VCC の端子から戻す。8 番は出力を合わせるときの測定点", signals="VCC GND PWR PF_n VL_OK VR_OK SENSE_R REF5".split())],
        components=comps)

if __name__ == "__main__":
    data = card()
    (HERE / "pinspec").mkdir(exist_ok=True)
    def dump(p, d): p.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    for s in SPECS: dump(HERE / "pinspec" / (s["part"] + ".json"), s)
    dump(HERE / "card.json", data)
    sys.path.insert(0, str(ROOT / "scripts"))
    import gen_card
    gen_card.PINSPEC_DIRS.insert(0, HERE / "pinspec")
    comps, nets, warnings = gen_card.check_card(data)
    print(f"部品 {len(comps)}、ネット {len(nets)}、警告 {len(warnings)}")
    for w in warnings: print(" ", w)
    if len(sys.argv) > 1:
        out = Path(sys.argv[1]).resolve(); (out / CARD).mkdir(parents=True, exist_ok=True)
        gen_card.CARDS = out
        gen_card.write_wiring(CARD, data, comps, nets, warnings)
        sch = gen_card.write_schematic(CARD, data, comps)
        cli = gen_card.find_cli()
        if cli:
            n = gen_card.run_erc(cli, sch); print(f"ERC 違反 {n} 件"); warnings += ["ERC"] * n
    raise SystemExit(bool(warnings))
