"""D139〜142 の比較案。pulse.py の最終段に、離脱の記憶と書込み時間の上限を足す。製造不可。

引数なし: 元の回路と比較案の接続を JSON で標準出力へ（check_wdt.mjs の入力）。
引数あり: 指定した新しい場所へ比較用の回路図を書き出す（KiCad のある端末で使う）。
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE.parent / "2026-12-22_order"))
import pulse


def build():
    card = pulse.build()
    part = {c["ref"]: c for c in card["components"]}
    swap = [("U1", "10", "VCC", "FRESH"), ("U2", "10", "VCC", "MATE"), ("U4", "1", "PWR", "PWR_OK"),
            ("U6", "12", "GND", "LOST"), ("U6", "13", "GND", "PX_n"), ("U6", "11", "NC", "FAULT")]
    for ref, pin, old, new in swap:
        assert part[ref]["pins"][pin] == old
        part[ref]["pins"][pin] = new
    part["U6"]["nc"] = {}
    device = json.loads((ROOT / "hw/elec/CD74HCT132.json").read_text(encoding="utf-8"))
    for ref, role, wires in [
        ("U8", "補助の応答と電源の組 B の許可の積、記録済みと応答の積",
         "LINK PWR_B LOST LOST LOST MATE GND LOG_n LINK LOGGED LOG LOG_n LOG_n VCC"),
        ("U9", "書込み時間の上限と電源正常との積、FAULT の反転",
         "TC TC TO_n PWR TO_n PX_n GND PWR_OK PX_n PX_n FRESH FAULT FAULT VCC")]:
        pins = {str(i): n for i, n in enumerate(wires.split(), 1)}
        card["components"].append(dict(ref=ref, part=device["part"], device=device["device"], role=role,
                                       pins=pins, nc={i: "予備" for i, n in pins.items() if n == "NC"}))
    # LOG はゲートの出力になる。開放時 L の抵抗は、外から来る LOGGED へ移す。
    log = next(c for c in card["components"] if c.get("kind") == "R" and "LOG" in c["pins"].values())
    log["pins"]["2"] = "LOGGED"
    for ref, kind, value, role, a, b in [
        ("R14", "R", "10k 1%", "補助が外れたら L（2 本で 1 本の開放に備える）", "LINK", "GND"),
        ("R15", "R", "10k 1%", "補助が外れたら L（2 本で 1 本の開放に備える）", "LINK", "GND"),
        ("R17", "R", "47k", "組 B の線が切れたら不許可", "PWR_B", "GND"),
        ("R16", "R", "4.7k 1%", "書込み時間の測定", "PULSE", "TC"),
        ("C8", "C", "0.1u", "U8 の電源", "VCC", "GND"),
        ("C9", "C", "0.1u", "U9 の電源", "VCC", "GND"),
        ("C10", "C", "1n C0G 5%", "書込み時間の測定", "TC", "GND")]:
        card["components"].append(dict(ref=ref, kind=kind, value=value, role=role, pins={"1": a, "2": b}))
    card["nets"].update(
        LINK="補助の許可応答。受信端で開放時 L", PWR_B="電源監視の組 B の許可。組 A は PWR", LOST="応答なし、または組 B が不許可", MATE="LOST の反転。L で使用済みを立てる",
        FAULT="応答なし、電源異常（A・B）、時間切れのどれか", FRESH="FAULT の反転。L で受付済みを立てる",
        LOGGED="新規の処理中記録を確認済み", LOG_n="記録済みと応答の積の反転", LOG="記録済みで応答あり",
        TC="PULSE からの時間", TO_n="時間切れで L", PX_n="電源正常かつ時間内の反転", PWR_OK="電源正常かつ時間内")
    signals = card["connector"]["signals"]
    signals[signals.index("LOG")] = "LOGGED"
    signals += ["LINK", "PWR_B", "GND"]
    card.update(card="aux_wdt", title="離脱の記憶と書込み時間の上限（比較用）")
    return card


def netlist(card):
    return [dict(ref=c["ref"], part=c["part"], pins=c["pins"]) for c in card["components"] if "part" in c]


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(json.dumps(dict(base=netlist(pulse.build()), plan=netlist(build()))))
        raise SystemExit
    target = Path(sys.argv[1]).resolve()
    if ROOT in (target, *target.parents):
        raise SystemExit("リポジトリの外の新しい場所を指定する")
    sys.path.insert(0, str(ROOT / "scripts"))
    import gen_card
    import wire_sheet
    wire_sheet.LAYOUT["aux_wdt"] = (
        "A2", (17, 45), [(111, 38), (181, 59), (113, 102), (68, 31), (68, 76), (178, 106), (141, 63),
                         (68, 120), (141, 120)],
        {**{f"R{i}": (40, 18 + 7*i) for i in range(1, 16)}, "R17": (40, 130), "R16": (112, 118), "C10": (112, 126)})
    data = build()
    comps, nets, warnings = gen_card.check_card(data)
    if warnings:
        raise ValueError(warnings)
    output = target / "aux_wdt"
    output.mkdir(parents=True, exist_ok=False)
    (output / "sym-lib-table").write_text(
        '(sym_lib_table (version 7) (lib (name "card")(type "KiCad")'
        '(uri "${KIPRJMOD}/card.generated.kicad_sym")(options "")(descr "test")))\n', encoding="utf-8")
    (output / "aux_wdt.kicad_pro").write_text('{"meta":{"version":3}}\n', encoding="utf-8")
    (output / "card.json").write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    gen_card.write_schematic(data["card"], data, comps, wiring=output)
    print(len(nets), "nets", len(comps), "parts")
