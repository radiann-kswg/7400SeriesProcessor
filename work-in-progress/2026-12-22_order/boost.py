"""D4・D123・D124。外付け昇圧モジュールの仮配線と電圧範囲を机上で照合する。"""
import json
from pathlib import Path

ISO = Path(__file__).resolve().parent.parent / "2026-12-22_nixie_iso/card.json"


def check_boundary(card):
    """モジュール内部で入力と出力の戻りが直結でも、両方とも二次側であること。"""
    con = {c["ref"]: c["signals"] for c in card["extra_connectors"]}
    parts = {c["ref"]: c for c in card["components"]}
    supply = parts["PS1"]
    assert supply["part"] == "ISO-DCDC"
    assert supply["pins"] == {"1": "V12C", "2": "GND", "3": "V12S", "4": "GNDS"}
    assert con["J7"] == ["V12C", "GND"]
    assert con["J6"] == ["V12S", "GNDS"]
    assert con["J4"] == ["HV", "NC", "GNDS"]
    assert "2" in next(j for j in card["extra_connectors"] if j["ref"] == "J4")["nc"]
    assert parts["U16"]["pins"] == {"1": "V12S", "2": "GNDS", "3": "V5S"}
    assert con["J3"][-2:] == ["GNDS", "V5S"]
    # 仮に昇圧器の全端子が導通しても、一次側とつながらないかを調べる。
    connected = set(con["J6"] + con["J4"]) - {"NC"}
    groups = []
    for c in card["components"]:
        p = c["pins"]
        if c.get("part") in ("ISO-DCDC", "LTV-851"):
            groups.extend(({p["1"], p["2"]}, {p["3"], p["4"]}))
        else:
            groups.append(set(p.values()) - {"NC"})
    while True:
        n = len(connected)
        for group in groups:
            if connected & group:
                connected.update(group)
        if len(connected) == n:
            break
    assert not connected.intersection(con["J7"] + con["J1"] + card["connector"]["signals"])


def window(nominal, tolerance):
    return nominal * (1 - tolerance), nominal * (1 + tolerance)


def test():
    card = json.loads(ISO.read_text(encoding="utf8"))
    check_boundary(card)
    for ref, i in [("J6", 0), ("J6", 1), ("J4", 0), ("J4", 1), ("J4", 2)]:
        bad = json.loads(ISO.read_text(encoding="utf8"))
        next(j for j in bad["extra_connectors"] if j["ref"] == ref)["signals"][i] = "GND"
        try:
            check_boundary(bad)
        except AssertionError:
            continue
        raise AssertionError((ref, i))
    # コネクタ表に現れない部品経由の迂回も検出する。
    card["components"].append({"ref": "FAULT", "pins": {"1": "GNDS", "2": "GND"}})
    try:
        check_boundary(card)
    except AssertionError:
        print("J6 / J4: secondary only, 5/5 pin faults and 1 bypass detected")
    else:
        raise AssertionError("GND bypass")
    # 9～12 V 入力を仮定した場合。PS1 の出力精度・過渡を保証する値ではない。
    for v in (12, 10.5):
        low, high = window(v, .10)
        print(f"{v:g} V ±10% -> {low:.2f}..{high:.2f} V, within 9..12 V: {9 <= low and high <= 12}")
    worst = window(178, .03)[1]
    print(f"178 V +3% = {worst:.2f} V, within 183 V: {worst <= 183}")
    print("HOLD: module, PS1, load release, transients, faults and insulation unverified")


if __name__ == "__main__":
    test()
