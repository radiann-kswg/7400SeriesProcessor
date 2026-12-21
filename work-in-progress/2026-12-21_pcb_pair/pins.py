"""版 A の端子と KiCad XML を照合し、マザーボードの同番表を出す。"""
import csv
from pathlib import Path
import sys
from xml.etree import ElementTree

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts import gen_card as g


def check(name, roots):
    sources = [root / name for root in roots if (root / name / "board.xml").is_file()]
    if len(sources) != 1:
        raise ValueError(f"{name} の XML は 1 個必要。検出数 {len(sources)}")
    folder = sources[0]
    sch = name + ".kicad_sch"
    if (folder / "source" / sch).read_bytes() != (g.ROOT / "hw/cards" / name / sch).read_bytes():
        raise ValueError(f"{name} の検査コピーが現行図と異なる")
    data = g.load_card(name)
    parts, _, warnings = g.check_card(data)
    if warnings:
        raise ValueError(warnings)
    refs = {p["def"]["ref"]: p["def"]["pins"] for p in parts}
    for j in g.connectors(data):
        refs[j["ref"]] = {str(i): net for i, net in enumerate(j["signals"], 1)}
    if data.get("interconnect") == "boundary":
        refs["X1"] = g.interface_pins(data)
    expected = {(ref, pin): sig for ref, pins in refs.items() for pin, sig in pins.items()}
    xml = ElementTree.parse(folder / "board.xml")
    if sorted(c.get("ref") for c in xml.findall("components/comp")) != sorted(refs):
        raise ValueError(f"{name} の部品番号が不一致")
    actual = {}
    for net in xml.findall("nets/net"):
        sig = net.attrib["name"].removeprefix("/")
        if sig.startswith("unconnected-"):
            if len(net) != 1:
                raise ValueError(f"{name} の NC が独立していない")
            sig = g.NC
        elif sig == g.NC:
            raise ValueError(f"{name} に NC という接続ネットがある")
        for node in net.findall("node"):
            pin = node.attrib["ref"], node.attrib["pin"]
            if pin in actual:
                raise ValueError(f"{name} の {pin} が重複")
            actual[pin] = sig
    if actual != expected:
        raise ValueError(f"{name} の端子差分 {sorted(actual.items() ^ expected.items())[:10]}")
    return refs


def compare(roots):
    rows = []
    main = check("main", roots)
    for jack in g.connectors(g.load_card("main")):
        ref = jack["ref"]
        mate = jack["mate"]
        card = {"loader": "loader_port", "panel": "panel_port"}.get(mate, mate)
        peer = check(card, roots)
        if peer["J1"] != main[ref] or (card == "io" and peer["J2"] != peer["J1"]):
            raise ValueError(f"{ref} と {card} の端子順を確認")
        if card == "io":
            reg = check("reg8_574", roots)
            for pins, clock, data, out in ((peer["J3"], "OSTB8_n", "A", "OUT"), (reg["J1"], "CLK", "D", "Q")):
                order = ["VCC", "GND", clock, "OE_n"] + [f"{bus}{i}" for bus in (data, out) for i in range(8)]
                if list(pins.values()) != order:
                    raise ValueError(f"直挿し端子の {clock} 側の割当を確認")
        for pin, sig in main[ref].items():
            reserved = ref in ("J11", "J12") and int(pin) in range(28, 45, 2)
            if reserved and sig != "GND":
                raise ValueError(f"{ref}.{pin} の帰路が GND でない")
            kind = "独立NC" if sig == g.NC else "GND* → GND" if reserved else "同番"
            rows.append((ref, pin, sig, card, "J1", pin, kind))
    nc = {(row[0], row[1]) for row in rows if row[2] == g.NC}
    if len(rows) != 488 or nc != {("J10", "75"), ("J12", "61")}:
        raise ValueError("版 A の極数または NC と一致しない")
    return rows


if __name__ == "__main__":
    checked = compare([Path(p) for p in sys.argv[1:]])
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["本体", "端子", "信号", "相手", "接続口", "端子", "版A"])
    writer.writerows(checked)
