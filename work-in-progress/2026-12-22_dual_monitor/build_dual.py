"""第 2 案の監視を 2 組に分け、「良いときだけ L」の出力に替えた比較用の回路。card.json を書き出す。
引数: 回路図の出力先（省くと card.json だけ）。hw/ には何も書かない。
第 2 案（../2026-12-22_power_entry2/build_power.py）の card() を読み、違う部品だけ差し替える。元のファイルは変えない。"""
import json, sys
from pathlib import Path
from runpy import run_path

HERE = Path(__file__).resolve().parent; ROOT = HERE.parents[1]
SRC = run_path(str(HERE.parent / "2026-12-22_power_entry2/build_power.py"))
ic, two = SRC["ic"], SRC["two"]
CARD = "dual_monitor"
OLD = "U2 R8 R9 R10 R11 C8 R12 R13 R14 C9 R15 R16 R17 U5".split()   # 置き換える監視の部品。断予告の分圧 R6・R7・C7 と待ち時間の R18・R19・C10 は残す

def channel(tag, no, ref, sense, top, bottom, rs, rh, cap, tol):
    """1 本の監視。sense を分圧して比較器の − へ、基準を rs で + へ。良いと比較器が L へ引き、rh が基準を少し下げる（戻り幅）。"""
    return [two("R", f"R{no}", f"{top} {tol}", f"{tag} の分圧（上）", sense, tag + "I"), two("R", f"R{no+1}", f"{bottom} {tol}", f"{tag} の分圧（下）。監視線の断線で不許可", tag + "I", "GND"),
            two("C", f"C{no}", cap, f"{tag} の雑音除け", tag + "I", "GND"), two("R", f"R{no+2}", rs, f"{tag} の基準の直列", ref, tag + "F"),
            two("R", f"R{no+3}", rh, f"{tag} の戻り幅", tag + "_n", tag + "F"), two("R", f"R{no+4}", "4.7k", f"{tag} を H（不許可）へ引く", "VCC", tag + "_n")]

def card():
    d = SRC["card"](); d.update(card=CARD, title="電源監視 2 組・良いときだけ L（比較用）")
    c = [x for x in d["components"] if x["ref"] not in OLD]
    for x in c:
        if x["ref"] == "R20": x["pins"]["1"] = "LEFT_OK"
    right = ("100", "9.53k", "100", "150k", "10n", "1%"); left = ("9.53k", "10.2k", "1k", "470k", "2.2n", "0.1%")
    vcc = ("10k", "10k", "1k", "470k", "220p", "0.1%")   # 2.5 V の基準と比べる。5 V の基準は 12 V が下がると一緒に下がるので、断予告の代わりにならない
    for s, base, r5, r25 in (("A", 40, "REF5", "VREF"), ("B", 60, "REF5B", "VREFB")):
        c += channel(s + "R", base, r5, "SENSE_R", *right) + channel(s + "V", base + 5, r25, "VCC", *vcc) + channel(s + "L", base + 10, r25, "SENSE_L", *left)
    c += [
        ic("U2", "LM339", "LM339AN", "組 A: 左・コイルの手前・J10 と、左の待ち時間", "AL_n AV_n VBULK AVI AVF ALI ALF ARI ARF VREF TIMER GND TMO AR_n", "VBULK"),
        ic("U7", "LM339", "LM339AN", "組 B: 左・コイルの手前・J10 と、12 V の断予告", "BL_n BV_n VBULK BVI BVF BLI BLF BRI BRF PFI PFF GND PF_n BR_n", "VBULK"),
        two("C", "C15", "100n 25V", "U7 の電源", "VBULK", "GND"),
        two("R", "R36", "1k 1%", "断予告の基準の直列", "VREFB", "PFF"), two("R", "R8", "130k 1%", "断予告の戻り幅", "PF_n", "PFF"), two("R", "R15", "4.7k", "PF を H（不許可）へ引く", "VCC", "PF_n"),
        two("R", "R31", "4.7k", "組 B の基準の電流", "VBULK", "VREFB"), ic("U10", "LM4040-LP", "LM4040A25ILP", "組 B の 2.5 V の基準", "GND VREFB GND"), two("C", "C16", "100n", "組 B の基準", "VREFB", "GND"),
        ic("U9", "REF5-DIP8", "LT1236ACN8-5", "組 B の 5 V の基準", "NC VBULK NC GND NC REF5B NC NC", "VBULK",
           n1="資料が接続を禁じる", n3="資料が接続を禁じる", n5="調整に使わない", n7="資料が接続を禁じる", n8="資料が接続を禁じる"), two("C", "C17", "100n 25V", "U9 の電源", "VBULK", "GND"),
        two("R", "R32", "100k", "待ち時間が切れたら、または U2 が無給電なら H", "VBULK", "TMO"), two("R", "R33", "100k", "Q1 のベース", "TMO", "Q1B"),
        ic("U8", "74x4002", "CD74HC4002E", "組 A: 3 本と断予告が全部 L のときだけ H。残り半分は左の待ち時間を戻す", "PWR_A AR_n AV_n AL_n PF_n NC GND NC AL_n AL_n AL_n AL_n LEFT_OK VCC", n6="端子なし", n8="端子なし"),
        two("C", "C18", "100n", "U8 の電源", "VCC", "GND"),
        two("R", "R34", "100k", "U8 の挿し忘れで不許可", "PWR_A", "GND"), two("R", "R35", "100k", "U5 の挿し忘れで不許可", "PWR_B", "GND"),
        ic("U5", "74x4002", "CD74HC4002E", "組 B: 3 本と断予告が全部 L のときだけ H。残り半分は表示", "PWR_B BR_n BV_n BL_n PF_n NC GND NC BR_n BV_n BL_n PF_n PWR_LED VCC", n6="端子なし", n8="端子なし"),
    ]
    for old in ("VL_OK", "VR_OK", "VLI", "VRI", "PWR"): d["nets"].pop(old)
    for s in "AB":
        for k, t in (("R", "J10"), ("V", "コイルの手前の 5 V"), ("L", "左の 5 V")):
            d["nets"].update({f"{s}{k}_n": f"組 {s}: {t} が良いときだけ L", f"{s}{k}I": f"組 {s}: {t} の比較点", f"{s}{k}F": f"組 {s}: {t} の基準"})
        d["nets"][f"PWR_{s}"] = f"組 {s} の 3 本と断予告がどれも良いとき H。受ける側は PWR_A と PWR_B の両方を要求する"
    d["nets"].update(LEFT_OK="左の 5 V が良い。待ち時間を戻す", PF_n="12 V が足りているときだけ L", PFF="断予告の基準", TMO="待ち時間が切れると H", VREFB="組 B の 2.5 V の基準", REF5B="組 B の 5.000 V の基準")
    d["extra_connectors"][1].update(note="監視の出力。3・4 番は組ごとの許可で、板の上ではまとめない。食い違えば片方の故障。7 番は J10 の VCC の端子から戻す", signals="VCC GND PWR_A PWR_B PF_n GND SENSE_R REF5".split())
    d["components"] = c
    return d

if __name__ == "__main__":
    data = card()
    def dump(p, x): p.write_text(json.dumps(x, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    dump(HERE / "card.json", data)
    sys.path.insert(0, str(ROOT / "scripts"))
    import gen_card
    gen_card.PINSPEC_DIRS[:0] = [HERE / "pinspec", HERE.parent / "2026-12-22_power_entry2/pinspec"]
    gen_card.PINSPEC_DIRS.append(ROOT.parent / "7400SeriesCollection/pcb-demo/_carrier/pinspec")   # サブモジュール未取得のとき
    comps, nets, warnings = gen_card.check_card(data)
    print(f"部品 {len(comps)}、ネット {len(nets)}、警告 {len(warnings)}")
    for w in warnings: print(" ", w)
    if len(sys.argv) > 1:
        out = Path(sys.argv[1]).resolve(); (out / CARD).mkdir(parents=True, exist_ok=True); gen_card.CARDS = out
        gen_card.write_wiring(CARD, data, comps, nets, warnings); sch = gen_card.write_schematic(CARD, data, comps); cli = gen_card.find_cli()
        if cli: n = gen_card.run_erc(cli, sch); print(f"ERC 違反 {n} 件"); warnings += ["ERC"] * n
    raise SystemExit(bool(warnings))
