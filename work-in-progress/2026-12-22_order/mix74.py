"""D36 の配分候補を card.json から再計数。正本と発注 BOM は書き換えない。"""
from collections import Counter
import csv
import json
from pathlib import Path
import sys

WIP = Path(__file__).resolve().parent.parent
HW = WIP.parent / "hw/cards"

# 異なる役割での重複も避ける。左欄はカードと参照番号。現行型番はファイルから読む。
PLAN = {
    "clk.U5": "SN74ALS74AN",
    "ctrl.U4": "CD74HCT74E",
    "ctrl.U13": "SN74LS74AN",
    "pmem.U13": "SN74HCT74N",
    "nixie_scan.U15": "TC74HC74AP",
    "hex_view2.U15": "SN74AHCT74N",
    "acc.U2": "SN74ALS240AN",
    "ram.U3": "SN74LS240N",
    "pmem.U6": "SN74HCT240N",
    "pmem.U7": "SN74AHCT240N",
    "nixie_scan.U11": "MC74F240N",
    "hex_view2.U1": "MC74HCT240AN",
    "hex_view2.U2": "TC74HC240AP",
    "hex_view2.U3": "SN74AC240N",
    "nixie_iso.U20": "SN74ACT240N",
    "nixie_iso.U21": "SN74ABT240AN",
}


def placements():
    drafts = [WIP / ("2026-12-22_" + name) / "card.json" for name in (
        "panel/cards/nixie_scan", "hex_view2", "nixie_iso")]
    for f in [*sorted(HW.glob("*/card.json")), *drafts]:
        board = json.loads(f.read_text(encoding="utf8"))
        for c in board["components"]:
            if c.get("part") in {"74x74", "74x240"}:
                yield board["card"] + "." + c["ref"], c, f in drafts


def check(rows, plan):
    assert Counter(key for key, _, _ in rows) == Counter(plan.keys())
    assert len(set(plan.values())) == len(plan), "実型番の重複"
    for key, c, _ in rows:
        n = 14 if c["part"] == "74x74" else 20
        assert len(c["pins"]) == n
        assert c["pins"][str(n)] == "VCC" and c["pins"][str(n//2)] == "GND"
        assert ("240" in plan[key]) == (n == 20)
    # 数値計算が依存する配線と元の型番が変われば再審査。
    parts = {k: c for k, c, _ in rows}
    for k in ("ctrl.U4", "ctrl.U13", "clk.U5"):
        assert parts[k]["device"] == "SN74ALS74AN"
    assert [p for p, net in parts["ctrl.U4"]["pins"].items() if net == "RST_n"] == ["4", "10"]
    assert parts["ctrl.U13"]["pins"]["1"] == "RST_n"
    assert parts["ctrl.U13"]["pins"]["3"] == "ACK"
    assert set(parts["nixie_scan.U15"]["pins"].values()) == {
        "VCC", "LAST", "OSC", "POR_n", "BLANK", "NC", "GND"}
    for b in ("acc.U2", "ram.U3", "clk.U5", "pmem.U13"):
        assert plan[b] == parts[b]["device"]


def estimates():
    # mA。元の電流集計と各データシートの条件は mix74.md 参照。
    def values(path):
        card = json.loads((path / "card.json").read_text(encoding="utf8"))
        return {c["ref"]: c.get("value") for c in card["components"]}

    pmem = values(HW / "pmem")
    assert pmem["RN2"] == pmem["RN3"] == "8x1.3k 5%"
    iso = values(WIP / "2026-12-22_nixie_iso")
    assert all(iso[f"R{i}"] == "200" for i in range(21, 29))
    assert all(iso[f"R{i}"] == "390" for i in range(41, 45))
    assert iso["R29"] == "240" and iso["R39"] == "2.2k"
    ls_only = 3.803 - .4 + .8
    both = ls_only - 2 * .4 + 2 * .001
    assert both < 4 < ls_only
    print(f"RST_n: LS only {ls_only:.3f} mA (reject), HCT+LS {both:.3f} mA / 4 mA")
    ir = (5.25 - 1.6) / (1.3 * .95)
    assert ir < min(6, 8)
    print(f"pmem LED: {ir:.3f} mA/pin, {ir*8:.3f} mA/group")
    # 電流の一次選別。VF 下限は仮定、U21 の VOL は 0.55 V で再評価する。
    digit, dp, bcd = [(5.25 - 1) * 1000 / (r * .95) for r in (200, 240, 390)]
    assert digit < 24 and max(dp, bcd) < 64
    print(f"iso: U20 {digit:.2f} mA, U21 {dp + 4*bcd:.2f} mA total (one digit only)")


if __name__ == "__main__":
    rows = list(placements())
    check(rows, PLAN)
    estimates()
    print(Counter((c["part"], "draft option" if draft else "hw") for _, c, draft in rows))
    if len(sys.argv) == 2:
        with Path(sys.argv[1]).open("x", encoding="utf-8-sig", newline="") as out:
            w = csv.writer(out)
            w.writerow(["範囲", "位置", "機能", "現行", "配分候補（発注不可）", "扱い"])
            for key, c, draft in rows:
                w.writerow(["比較案" if draft else "hw", key, c["part"], c["device"], PLAN[key],
                            "維持" if c["device"] == PLAN[key] else "要再審査"])
