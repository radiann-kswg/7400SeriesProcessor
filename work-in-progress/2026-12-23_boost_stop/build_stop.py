"""nixie_iso の下書きに、昇圧を止める回路（止める線、別系統の遮断と保持、点灯を遅らせる部品）と、昇圧の入力の案 A を足した下書き。
card.json と足した部品の pinspec を書き出す。引数: 回路図の出力先（省くと card.json と pinspec と生成器の検査だけ）。
元の nixie_iso と hw/ には何も書かない。高圧の通電・製造は保留。"""
import json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ISO = HERE.parent / "2026-12-22_nixie_iso"
sys.path[:0] = [str(HERE.parents[1] / "scripts"), str(ISO)]
import gen_card
import build_iso
from build_iso import ic, two, spec, P

CARD = "nixie_iso_stop"
NOTE = "端子の順は型番で違う。型番を決めて資料の図を見るまで基板にしない"

def specs():
    return [spec("NPN-EBC", "型番未定", [("E", P), ("B", P), ("C", P)], 50, NOTE),
            spec("PNP-EBC", "型番未定", [("E", P), ("B", P), ("C", P)], 50, NOTE),
            spec("PFET-GDS", "型番未定", [("G", P), ("D", P), ("S", P)], 50, NOTE),
            # 案 A の PS1。元の下書きの同名の pinspec（THM 3 の文字の写し）より、このフォルダのものが先に読まれる
            spec("ISO-DCDC", "Traco Power THM 6 Series データシート Rev. October 8, 2026 p.6", [("+VIN", P), ("-VIN", P), ("+VOUT", P), ("-VOUT", P)], 50,
                 "回路図の番号 1〜4 は仮のまま（生成器が欠番のある外形を表せない）。実物は DIP-24 の単出力の標準の型で、1 = +Vin、23・24 = −Vin、13 = +Vout、12 = −Vout、11・15 は端子なし。"
                 "p.6 の底面図と表を 2026-12-24 に目視した。型番（THM 6-1212）は案 A の候補で、採用は審査で決める。基板にする前に差し替える", "2026-12-24")]

def card():
    d = build_iso.card()
    part = {c["ref"]: c for c in d["components"]}
    # ---- 案 A: 絶縁電源を 500 mA の品に替え、昇圧の入力に直列 30 Ω ----
    part["PS1"].update(device="THM 6-1212", role="二次側の唯一の電源（案 A。入力は遮断の後）")
    part["PS1"]["pins"]["1"] = part["C30"]["pins"]["1"] = "V12P"
    # ---- 別系統の遮断と保持（一次側）: SEC_OK_n が L の間だけ PS1 の入力を通す。V12C を入れた直後だけ C61 が通す ----
    assert part["U21"]["pins"]["13"] == "GND" and part["U21"]["pins"]["19"] == "SEC_OK_n" and part["U21"]["nc"].pop("7")
    part["U21"]["pins"]["7"] = "HOLD"                       # 2A2 = GND、2OE_n = SEC_OK_n なので、二次側が正常な間だけ H
    d["components"] += [
        ic("Q21", "PFET-GDS", "型番未定（P チャネル、VDSS 30 V 以上、VGS ±20 V、VGS(th) −1〜−4 V、TO-220）", "PS1 の入力を切る", "HOLD_G V12P V12C"),
        two("R", "R61", "10k", "Q22 が引かないとき Q21 を切る", "V12C", "HOLD_G"),
        ic("Q22", "NPN-EBC", "型番未定（NPN 小信号、hFE 70 以上、VCEO 30 V 以上）", "Q21 のゲートを引く", "GND HOLD_B HOLD_G"),
        two("R", "R62", "3.9k", "保持の電流", "HOLD", "HOLD_B"), two("R", "R63", "4.7k", "U21 が出していないとき Q22 を切る", "HOLD_B", "GND"),
        two("R", "R65", "10k", "切れている間、Q21 の漏れで PS1 の入力が上がらないようにする", "V12P", "GND"),
        two("CP", "C61", "150u 25V", "V12C を入れた直後だけ Q22 を入れる（起動の窓）", "V12C", "ST"),
        two("R", "R64", "10k", "起動の窓の電流", "ST", "HOLD_B"),
        two("DIODE", "D61", "1N4148", "V12C が切れたとき C61 を放電する", "ST", "GND"),
        # ---- 止める線（二次側）: 二次側の 5 V が U18 のしきい値より高いときだけ L に引く。モジュール側の引上げは基板の外（notes） ----
        two("R", "R60", "30 1% 7W", "昇圧の入力の電流を抑える（案 A）", "V12S", "V12M"),
        ic("Q11", "NPN-EBC", "型番未定（NPN 小信号、hFE 70 以上、VCEO 30 V 以上）", "昇圧を止める線を L に引く", "SD_E SD_B BST_SHDN"),
        two("R", "R55", "3.3k 1%", "Q11 のベースの電流。U18・Q12 が通ったままになったときに残る粗い検出（上）", "SD_C", "SD_B"), two("R", "R56", "1.5k 1%", "Q12 が切れているとき Q11 を切る。粗い検出（下）", "SD_B", "GNDS"),
        # 鋭い検出: 監視（U17）と別の基準電圧 IC。5 V がしきい値を超えると U18 が引き、Q12 が Q11 のベースへ 5 V を渡す
        ic("U18", "TL431-LP", "TL431BCLP", "止める線のための 5 V の検出（監視の U17 と別）", "SD_R GNDS SD_K"),
        two("R", "R58", "10k 1%", "止める線の検出（上）", "V5S", "SD_R"), two("R", "R59", "15k 1%", "止める線の検出（下）", "SD_R", "GNDS"),
        ic("Q12", "PNP-EBC", "型番未定（PNP 小信号、hFE 70 以上、VCEO 30 V 以上）", "U18 が引いたとき Q11 のベースへ 5 V を渡す", "V5S SD_PB SD_C"),
        two("R", "R67", "360", "U18 がしきい値の手前で流す電流では Q12 を入れない。入り始めの電流を 1 mA 以上にする", "V5S", "SD_PB"), two("R", "R68", "220", "U18 の電流を抑える", "SD_PB", "SD_K"),
        two("R", "R69", "1M", "切り替わりに幅を持たせ、止める線が中間の電圧にとどまらないようにする", "SD_C", "SD_R"),
        two("R", "R57", "56", "止める線が電源に触れたときの電流を抑える", "SD_E", "GNDS"),
        # ---- 点灯を遅らせる: 電源を入れた直後だけ D62 が監視の入力を押さえる。C63 が上がると D62 は逆向きになり、監視から離れる ----
        two("DIODE", "D62", "1N4148", "電源を入れた直後、監視の入力を押さえる（K = DLY）", "DLY", "OKR"),
        two("CP", "C63", "100u 16V", "点灯を遅らせる時間を決める", "DLY", "GNDS"),
        two("R", "R66", "22k", "C63 を 5 V まで上げて D62 を監視から離す", "V5S", "DLY"),
        two("DIODE", "D63", "1N4148", "二次側の 5 V が切れたとき C63 を放電する（K = V5S）", "V5S", "DLY"),
        # ---- 遅れを掛け直す（README の候補 (e)。所有者 2026-12-24 09:06 の決定で、条件つきで足した）: 止める線の検出が放している間、Q13 が C63 を放電する ----
        # 検出が引いている間（Q12 が通って SD_C が H）は Q14 が Q13 のベースを落とすので、ふだんは C63 に触れない。二次側 12 V から駆動するので、5 V の底によらない
        ic("Q13", "NPN-EBC", "型番未定（NPN 小信号、hFE 70 以上、VCEO 30 V 以上、IC 100 mA 以上）", "昇圧が止まっている間、C63 を放電する", "GNDS DLY_B DLY_C"),
        two("R", "R70", "100", "C63 の放電の電流を抑える", "DLY", "DLY_C"),
        two("R", "R71", "47k", "Q13 のベースの電流（二次側 12 V から）", "V12S", "DLY_B"),
        ic("Q14", "NPN-EBC", "型番未定（NPN 小信号、hFE 70 以上、VCEO 30 V 以上）", "検出が引いている間、Q13 を切る", "GNDS DLY_HB DLY_B"),
        two("R", "R72", "47k", "Q14 のベースの電流（SD_C から）", "SD_C", "DLY_HB")]
    # ---- 監視（U17）: 基準電圧 ±0.5 % の等級に決め、R52 を 12.1 kΩ に。等級を決めない「TL431」と 12 kΩ では、誤差を両側に取ると正常と見る下限が 4.75 V を超える ----
    assert part["U17"]["device"] == "TL431" and part["R52"]["value"] == "12k 1%"
    part["U17"]["device"] = "TL431BCLP"; part["R52"]["value"] = "12.1k 1%"
    # R54 を 910 Ω に: U14 の LED が光り始める陰極の電流を 1 mA 以上にして、TL431 の動的インピーダンスの規定（1〜100 mA）の範囲に入れる。R53 を 120 Ω に: 基準電圧が下限の個体でも、陰極を基準電圧より下げずに要る電流を流せるようにする
    assert part["R53"]["value"] == "130" and part["R54"]["value"] == "1k"
    part["R53"]["value"] = "120"; part["R54"]["value"] = "910"
    d["nets"] |= {"V12P": "PS1 の入力。遮断の後", "HOLD": "二次側が正常な間だけ H（U21 の空きの出力）", "HOLD_B": "Q22 のベース", "HOLD_G": "Q21 のゲート。L で通す",
                  "ST": "起動の窓のコンデンサの先", "V12M": "昇圧モジュールの入力。直列抵抗の後", "BST_SHDN": "昇圧を止める線。H で停止、L で動作", "SD_B": "Q11 のベース", "SD_E": "Q11 のエミッタ",
                  "SD_R": "止める線の検出の入力（U18）", "SD_K": "U18 の陰極", "SD_PB": "Q12 のベース", "SD_C": "Q12 のコレクタ。5 V がしきい値より高い間だけ 5 V", "DLY": "点灯を遅らせるコンデンサ",
                  "DLY_C": "Q13 のコレクタ", "DLY_B": "Q13 のベース。検出が引いている間は Q14 が L に落とす", "DLY_HB": "Q14 のベース"}
    for c in d["extra_connectors"]:
        if c["ref"] == "J6":
            c.update(note="二次側。昇圧モジュールの入力へ。3 番は止める線、4 番は 2 本めの戻り。4 極にして J4（3 極）と差し違えられないようにする。線の途中のヒューズの定格は見直し中",
                     signals=["V12M", "GNDS", "BST_SHDN", "GNDS"])
    d.update(card=CARD, title="ニキシー陽極切替（絶縁形）に昇圧を止める回路を足した下書き")
    d["notes"] += ["昇圧モジュールの端子台で、SHDN と 5-12V の間に 10 kΩ を付ける（基板の外）。止める線が切れたら止まる向きにするため。値はモジュールの SHDN—GND 間の抵抗を測って決める。",
                   "止める線は MAX1771 の汎用モジュール用（H で停止）。NCH6300HV は向きが逆なので、この線を共用しない。",
                   "V12C を切ってから入れ直すまで 3 秒あける。早すぎると起動せず、切れたままになる（安全側）。"]
    return d

if __name__ == "__main__":
    data = card()
    (HERE / "pinspec").mkdir(exist_ok=True)
    def dump(p, x): p.write_text(json.dumps(x, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    for s in specs(): dump(HERE / "pinspec" / (s["part"] + ".json"), s)
    dump(HERE / "card.json", data)
    gen_card.PINSPEC_DIRS[:0] = [HERE / "pinspec", ISO / "pinspec"]
    comps, nets, warnings = gen_card.check_card(data)
    # 陰極は接続口どうしを結ぶだけで、部品は別カードの nixie_141 にある（元の下書きと同じ）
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
