"""案 2 改 T0・T1 の割当を版 A から独立照合し、ケーブル単体の導通試験表を出す。"""
import csv
from pathlib import Path
import sys

import pcbnew

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts import gen_card as g

LEFT = {"J1", "J2", "J3", "J4", "J5", "J6", "J11"}
BUS = "ACK INRD_n IN OSTB_n WR_n CN_n COUT_n ZERO_n M SEL_MUL".split()
BUS += [f"IR{i}" for i in range(13)] + ["EXTC5", "EXTC6", "EXTC7"]
SERVICE = ["READY(service)", "INIT_ERR", "RETRY"]


def read(folder, revision="T0"):
    pads = {}
    for side in "LR":
        board = pcbnew.LoadBoard(str(folder / f"main_{side}_{revision}.kicad_pcb"))
        for fp in board.GetFootprints():
            ref = fp.GetReference()
            for pad in fp.Pads():
                if not pad.GetNumber():  # 支柱用の非めっき穴
                    if pad.GetNetname() or pad.GetAttribute() != pcbnew.PAD_ATTRIB_NPTH:
                        raise ValueError((side, ref, "無番パッド"))
                    continue
                pin = int(pad.GetNumber())
                pins = pads.setdefault((side, ref), {})
                if pin in pins:
                    raise ValueError((side, ref, pin, "重複"))
                pins[pin] = pad.GetNetname()
    return pads


def wrong_pairs(a, b, reverse=False):
    other = reversed(range(1, 61)) if reverse else range(1, 61)
    return [(i, a[i], b[j]) for i, j in enumerate(other, 1) if a[i] != b[j]]


def verify(pads):
    expected = {}
    signals = {"L": set(), "R": set()}
    for jack in g.connectors(g.load_card("main")):
        ref = jack["ref"]
        side = "L" if ref in LEFT else "R"
        signals[side].update(jack["signals"])
        expected[side, ref] = {i: "" if net == g.NC else net
                               for i, net in enumerate(jack["signals"], 1)}
    shared = (signals["L"] & signals["R"]) - {"VCC", "GND", g.NC}
    if shared != set(BUS) or len(shared) != 26:
        raise ValueError(("版 A の境界に差分", shared ^ set(BUS)))

    # 端子番号の逆順は圧接仕様への要求。折り方からは決められない。
    row = [v for name in BUS + SERVICE for v in (name, "GND")] + ["", ""]
    expected["L", "J20"] = dict(enumerate(row, 1))
    expected["R", "J20"] = dict(enumerate(reversed(row), 1))
    for side in "LR":
        expected[side, "J21"] = {1: "VCC", 2: "GND", 3: "VCC", 4: "GND"}
    expected["L", "J22"] = {1: "", 2: "", 3: ""}  # T0・T1 は外形の代役のみ
    if pads.keys() != expected.keys():
        raise ValueError(("接続口", pads.keys() ^ expected.keys()))
    for key, pins in expected.items():
        if pads[key] != pins:
            raise ValueError((key, pins.items() ^ pads[key].items()))


def checklist(pads, file, revision):
    writer = csv.writer(file)
    writer.writerow([revision + " 左 J20", "右 J20", "割当", "左板の接続先", "右板の接続先", "単体導通", "他線と絶縁"])
    for k, name in sorted(pads["L", "J20"].items()):
        def ends(side):
            if name == "GND":
                return "GND"
            if not name:
                return "基板側未接続"
            if name in SERVICE:
                return "保守用・回路未実装"
            return " / ".join(sorted(f"{ref}.{p}" for (s, ref), pins in pads.items()
                                     if s == side and ref != "J20" for p, n in pins.items() if n == name))
        writer.writerow([k, 61-k, name or "NC", ends("L"), ends("R"), "", ""])


if __name__ == "__main__":
    if len(sys.argv) not in (3, 4) or (len(sys.argv) == 4 and sys.argv[3] not in ("T0", "T1", "T0_routed", "T1_routed", "T1_check")):
        raise SystemExit("link.py <基板のコピーがあるフォルダ> <出力.csv> [T0|T1|T0_routed|T1_routed|T1_check]")
    revision = sys.argv[3] if len(sys.argv) == 4 else "T0"
    pads = read(Path(sys.argv[1]), revision)
    verify(pads)
    print(revision, "pad assignments:", sum(map(len, pads.values())))
    with Path(sys.argv[2]).open("x", encoding="utf-8-sig", newline="") as f:
        checklist(pads, f, revision)
