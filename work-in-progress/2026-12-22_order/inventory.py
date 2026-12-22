"""1 台分。リポジトリ直下から KiCad 10 の Python で実行。元の PCB は保存しない。"""
from collections import Counter, defaultdict
from pathlib import Path
import hashlib
import json
import re
import sys

import pcbnew

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.gen_card import load_card, connectors


def inspect(name, folder, items):
    data = load_card(name)
    components = {r["ref"]: r for r in data["components"]}
    for c in connectors(data):
        pins = {str(i): net for i, net in enumerate(c["signals"], 1)}
        components[c["ref"]] = dict(kind="J", value=f"{len(pins)} 極", pins=pins)
    pcb = folder / "pcb" / (name + ".kicad_pcb")
    info = {"status": data["status"], "pins": 0, "todo": []}
    footprints = {}
    if pcb.exists():
        board = pcbnew.LoadBoard(str(pcb))
        for fp in board.GetFootprints():
            ref = fp.GetReference()
            if ref.startswith("H"):
                continue
            assert ref not in footprints
            footprints[ref] = fp
        assert components.keys() == footprints.keys(), name
        info["sha256"] = hashlib.sha256(pcb.read_bytes()).hexdigest()
        order = (pcb.parent / "ORDER.md").read_text("utf8")
        info["rev"] = re.search(r"P[0-9]+", order.splitlines()[0]).group()
        for line in order.splitlines():
            if line.startswith("## "):
                section = line[3]
            if line.startswith("- [ ] ") and section in "ABCDE":
                info["todo"].append([section, line[6:]])
    nc = set()
    for ref, part in components.items():
        kind = part.get("kind", "IC")
        val = part.get("device", part.get("value"))
        pins = part["pins"]
        shape = "外形未確定"
        if footprints:
            fp = footprints[ref]
            shape = str(fp.GetFPID().GetLibItemName())
            if kind != "J":
                assert val == fp.GetValue(), (name, ref, val)
            pads = {str(p.GetNumber()): str(p.GetNetname()) for p in fp.Pads()}
            assert pads.keys() == pins.keys() and len(fp.Pads()) == len(pins)
            for pin, net in pins.items():
                actual = pads[pin]
                if net == "NC":
                    assert actual.startswith("unconnected-(") and actual not in nc
                    nc.add(actual)
                else:
                    assert actual == net, (name, ref, pin, actual, net)
                info["pins"] += 1
        if kind == "IC":
            if val == "SN74ABT574A":
                val = "SN74ABT574AN"
            if footprints:
                assert shape.startswith(f"DIP-{len(pins)}_") and shape.endswith("_Socket")
            package = shape.removesuffix("_Socket") if footprints else f"DIP-{len(pins)} 幅未確認"
            items["ソケット", package, shape].append([name, ref])
            shape = package
        if kind == "RN":
            ohms = re.search(r"[\d.]+k", val)[0]
            val = f"{ohms}Ω × {len(pins)-1} 共通1番"
        if kind == "LED" and "Yellow" in val:
            val = "黄"
        if kind == "SW" and name == "io":
            val = "1回路 ON/OFF"
        if kind == "J":
            if (name == "io" and ref == "J3") or (name == "main" and int(ref[1:]) <= 10):
                val += " 受け側（嵌合品要確認）"
            elif name not in ("io", "loader_port", "panel_port", "main", "nixie_141"):
                val += " ピン側（裏向き）"
        items[kind, val, shape].append([name, ref])
    info["nc"] = len(nc)
    return info


def collect():
    items = defaultdict(list)
    boards = {}
    for f in sorted((ROOT / "hw/cards").glob("*/card.json")):
        boards[f.parent.name] = inspect(f.parent.name, f.parent, items)
    # Q49〜51。7 桁の試験機から部品を外さず、試作の管・ソケット・フォトカプラを計上。
    name = "nixie_anode"
    if name in boards:
        raise ValueError("陽極基板を取り込んだら J11〜18 の二重計上を解消してください")
    panel = ROOT / "work-in-progress/2026-12-22_panel/cards/nixie_anode/card.json"
    draft = json.loads(panel.read_text("utf8"))
    optos = [c for c in draft["components"] if c.get("device") == "LTV-851"]
    assert sorted(c["ref"] for c in optos) == [f"U{i}" for i in range(1, 10)]
    for c in optos:
        assert len(c["pins"]) == 4
        items["フォトカプラ", c["device"], "PDIP-4・桁 8 ＋ 小数点 1"].append([name, c["ref"]])
    sockets = [c for c in draft["extra_connectors"]
               if c["ref"] in {f"J{i}" for i in range(11, 19)}]
    assert sorted(c["ref"] for c in sockets) == [f"J{i}" for i in range(11, 19)]
    boards[name] = {"status": "draft", "pins": 0, "nc": 0, "todo": []}
    for i, socket in enumerate(sorted(sockets, key=lambda c: c["ref"]), 1):
        assert socket["signals"] == [f"TA{i}", "K0", *[f"K{n}" for n in range(9, 0, -1)], "DPK"]
        items["管", "IN-12B", "小数点あり"].append([name, socket["ref"]])
    key = ("管ソケット", "IN-12B 用一体型（PL31A-P 候補）", "12 接点・端子形状と取付寸法を確認後に選定")
    items[key] = [[name, c["ref"]] for c in sockets] + [["予備", str(i)] for i in (1, 2)]
    # D4。全桁共用の外付け品。旧機の電源基板・絶縁電源 PS1 は含めない。
    items["昇圧モジュール", "ニキシー用市販 DC-DC", "8 桁共用・二次側専用。型番、取付、定格は未確認"].append(
        [name, "外付け 1 台"])
    boards["予備"] = {"status": "draft", "pins": 0, "nc": 0, "todo": []}
    rows = [[*key, uses] for key, uses in sorted(items.items())]
    for group in ("reviewed", "draft"):
        counts = Counter(k for k, _, _, refs in rows for c, r in refs if boards[c]["status"] == group)
        assert counts["IC"] == counts["ソケット"]
        print(group, counts)
    print("pads", sum(x["pins"] for x in boards.values()), "NC", sum(x["nc"] for x in boards.values()))
    # 公開済みの単品実績だけをリンクする。台帳や注文メールは読み込まない。
    routes = ROOT.parent / "7400SeriesCollection/sourcing/ccp8_bom_routes.json"
    links = {}
    if routes.is_file():
        for card in json.loads(routes.read_text("utf8"))["Cards"]:
            for item in card["Parts"]:
                if item["Status"] == "single" and item.get("DeviceRoutes"):
                    links[item["Device"]] = item["Part"]
    return dict(boards=boards, rows=rows, links=links)


if __name__ == "__main__":
    out = Path(sys.argv[1])
    data = collect()
    if out.suffix == ".html":
        template = Path(__file__).with_name("parts.html").read_text("utf8")
        assert template.count("__DATA__") == 1 and out.resolve() != Path(__file__).with_name("parts.html")
        encoded = json.dumps(data, ensure_ascii=False).replace("<", r"\u003c")
        out.write_text(template.replace("__DATA__", encoded), encoding="utf8")
    elif out.suffix == ".json":
        out.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf8")
    else:
        raise ValueError("出力には .json か .html を指定してください")
