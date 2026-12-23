"""右の母板の 12 V 入口を 1 枚にまとめた図（第 3 案）。card.json と pinspec を書き出す。
引数: 回路図の出力先（省くと card.json だけ）。hw/ には何も書かない。
監視 2 組の図（../2026-12-22_dual_monitor/build_dual.py）の card() を読み、降圧器・J10 の手前・表示への 12 V だけ差し替える。元のファイルは変えない。"""
import json, sys
from pathlib import Path
from runpy import run_path

HERE = Path(__file__).resolve().parent; ROOT = HERE.parents[1]
D = run_path(str(HERE.parent / "2026-12-22_dual_monitor/build_dual.py")); ic, two = D["ic"], D["two"]
CARD = "power_entry3"
SPEC = dict(part="PTN78020W", package_pins=7, source=dict(doc_id="TI SLTS228C (2011-08)", checked="2026-12-23", method="5 頁の端子図と端子表を目視", confidence=95),
            pins={str(i): dict(name=n, dir=d) for i, (n, d) in enumerate((("GND", "ground"), ("VI", "power"), ("INHIBIT", "passive"), ("ADJUST", "passive"), ("SENSE", "passive"), ("VO", "passive"), ("GND", "ground")), 1)})
GONE = ("R4",)                                       # OKR-T/6 の微調整の下限。PTN では使わない
VALUE = dict(C2=("10u 25V X7R", "降圧器の入力。U1 の 2・1 番から 12.7 mm 以内。12 V での実効 2.2 µF 以上。増やすと、上側の短絡のとき 5 V へ移る電気も増える"), C3=("470u 10V", "降圧器の出力。非セラミック 330 µF 以上（資料の条件）"),
             R3=("19.1k 0.1% 25ppm", "出力の設定（主）。個体に合わせて 18.2k・19.1k・19.6k から選ぶ"), RV1=("1k 25 回転", "出力の微調整。J10 と REF5 の差で合わせる"),
             R45=("10.1k 0.1%", None), R65=("10.1k 0.1%", None))

def card():
    d = D["card"](); d.update(card=CARD, title="右の母板の 12 V 入口・5 V・監視 2 組（第 3 案）")
    c = [x for x in d["components"] if x["ref"] not in GONE]
    for i, x in enumerate(c):
        if x["ref"] == "U1": c[i] = ic("U1", "PTN78020W", "PTN78020WAH", "12 V から 5 V。3 番は開放で動作、Q1 が L に引くと停止", "GND VIN_U1 EN TRIM VCC VCC GND", "VIN_U1")
        if x["ref"] in VALUE:
            v, role = VALUE[x["ref"]]; x["value"] = v; x["role"] = role or x["role"]
        if x["ref"] == "R3": x["pins"] = {"1": "TRIM", "2": "TRIM_W"}   # RV1 と直列
    c += [
        two("L", "L2", "10u 2A 20m 以下", "降圧器だけが止まったとき、J10 の下がりを遅らせる", "VCC", "VJ10"),
        two("DIODE", "D6", "1N5822", "降圧器の出口が短絡したとき、J10 側の電気を右へ逃がす", "VCC", "VJ10"),
        two("CP", "C19", "220u 10V", "J10 側の保持。ESR は悪い側で 50 mΩ 以下", "VJ10", "GND"), two("CP", "C20", "220u 10V", "同じ品を並列にして ESR を半分にする", "VJ10", "GND"),
        ic("F2", "FUSE", "T1 A 250 V", "表示の側の短絡で F1 を切らない", "VBULK VDISP")]
    d["components"] = c
    d["nets"].update(VJ10="J10 の 1・72 番だけに送る 5 V。VCC の面につながない", VDISP="ニキシー表示の絶縁電源 PS1 への 12 V", TRIM="出力の設定。コンデンサをつながない（資料）", TRIM_W="微調整との間")
    d["extra_connectors"] += [dict(ref="J25", note="J10 の 1・72 番と GND へ。板の中の接続で、部品ではない", signals="VJ10 VJ10 GND GND".split()),
                              dict(ref="J26", note="表示の J7 へ（カバーのスイッチを通す）", signals="VDISP GND".split())]
    d["notes"] = ["審査前。hw/ に入れない。現行の図面の入口に 12 V をつながない。", "左の母板では J21 の 5 番を 5 V の一番遠い側、6 番を GND につなぐ。", "R3・RV1 は U1 の 4・7 番のすぐ横に置く。"]
    return d

if __name__ == "__main__":
    data = card()
    def dump(p, x): p.write_text(json.dumps(x, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    (HERE / "pinspec").mkdir(exist_ok=True); dump(HERE / "pinspec/PTN78020W.json", SPEC); dump(HERE / "card.json", data)
    sys.path.insert(0, str(ROOT / "scripts"))
    import gen_card
    gen_card.PASSIVES["L"] = ("1", "2")
    gen_card.PINSPEC_DIRS[:0] = [HERE / "pinspec", HERE.parent / "2026-12-22_dual_monitor/pinspec", HERE.parent / "2026-12-22_power_entry2/pinspec"]
    gen_card.PINSPEC_DIRS.append(ROOT.parent / "7400SeriesCollection/pcb-demo/_carrier/pinspec")   # サブモジュール未取得のとき
    comps, nets, warnings = gen_card.check_card(data)
    print(f"部品 {len(comps)}、ネット {len(nets)}、警告 {len(warnings)}")
    for w in warnings: print(" ", w)
    if len(sys.argv) > 1:
        out = Path(sys.argv[1]).resolve(); (out / CARD).mkdir(parents=True, exist_ok=True); gen_card.CARDS = out
        gen_card.write_wiring(CARD, data, comps, nets, warnings); sch = gen_card.write_schematic(CARD, data, comps); cli = gen_card.find_cli()
        if cli: n = gen_card.run_erc(cli, sch); print(f"ERC 違反 {n} 件"); warnings += ["ERC"] * n
    raise SystemExit(bool(warnings))
