"""KiCad 10 の一時コピーから本体用の相対座標と逆挿し時の重なりを出力する。"""
import csv
import hashlib
from pathlib import Path
import sys

import pcbnew as pcb


def xy(p):
    return complex(p.x, p.y) / 1_000_000


def read_board(folder, card):
    path = folder / card / "pcb" / (card + ".kicad_pcb")
    board = pcb.LoadBoard(str(path))
    jack = board.FindFootprintByReference("J1")
    origin = xy(jack.FindPadByNumber("1").GetPosition())
    edge, = (e for e in board.GetDrawings() if e.GetLayer() == pcb.Edge_Cuts)
    if edge.GetShapeStr() != "Rect":
        raise ValueError(f"{card} の外形は矩形でない")
    data = {"corner1": xy(edge.GetStart()) - origin, "corner2": xy(edge.GetEnd()) - origin}
    for i in range(1, 5):
        hole = board.FindFootprintByReference(f"H{i}")
        data[f"H{i}"] = xy(hole.GetPosition()) - origin
    pins = {}
    for p in jack.Pads():
        idx = int(p.GetNumber())
        col, row = divmod(idx - 1, 2)
        pt = xy(p.GetPosition()) - origin
        if abs(pt - complex(col, -row) * 2.54) > 1e-6:
            raise ValueError(f"{card} J1.{idx} 端子順を要確認")
        data[f"J1.{idx}"] = pt
        pins[round(pt.real * 1e6), round(pt.imag * 1e6)] = (idx, p.GetNetname().lstrip("/"))
    if len(pins) != len(jack.Pads()):
        raise ValueError(f"{card} 端子の座標が重複")
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    return data, pins, digest


def reversed_card(data, pins):
    # 手前の 2 穴だけを合わせて 180 度回す。奥の支柱が効くかは実装で確認する。
    axis = data["H1"] + data["H2"]
    ends = []
    for (x, y), (n, a) in pins.items():
        key = round(axis.real * 1e6) - x, round(axis.imag * 1e6) - y
        if key in pins:
            m, b = pins[key]
            ends.append((n, a, m, b))
    return sorted(ends)


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["main", "card", "feature", "dx_mm", "dy_mm", "pcb_sha256"])
    for i, card in enumerate("alu8 mul ram acc bsel rsel".split(), 1):
        data, pins, digest = read_board(folder, card)
        for name, pt in data.items():
            writer.writerow([f"J{i}", card, name, f"{pt.real:.4f}", f"{pt.imag:.4f}", digest])
        ends = reversed_card(data, pins)
        power = [(n, a, m, b) for n, a, m, b in ends if b == "VCC" and a != b]
        print(card, len(ends), "of", len(pins), "facing main VCC:", power, file=sys.stderr)
