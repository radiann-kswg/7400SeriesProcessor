"""部品面を上に見た穴位置を検査。KiCad 同梱 Python で実行。引数は新しい CSV。"""
import csv
import json
from pathlib import Path
import re
import shutil
import sys
import tempfile

import pcbnew

ROOT = Path(__file__).resolve().parents[2]
CARDS = "acc alu8 bsel mul ram rsel io reg8_574".split()


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


def inspect(name, temp):
    src = ROOT / "hw/cards" / name
    card = read(src / "card.json")
    assert card["status"] == "reviewed"
    copies = temp / name
    copies.mkdir()
    for ext in ("kicad_pcb", "kicad_pro", "kicad_dru"):
        shutil.copyfile(src / "pcb" / f"{name}.{ext}", copies / f"{name}.{ext}")
    board = pcbnew.LoadBoard(str(copies / f"{name}.kicad_pcb"))
    origin = board.GetBoardEdgesBoundingBox().GetOrigin()
    rev = re.search(r"P\d+", (src / "pcb/ORDER.md").read_text(encoding="utf8").splitlines()[0])[0]
    items = {c["ref"]: c for c in card["components"]}
    for j in [card["connector"], *card.get("extra_connectors", [])]:
        pins = j["signals"] if "signals" in j else read(ROOT/"hw/system.json")["ports"][j["port"]]["signals"]
        items[j["ref"]] = dict(kind="J", pins={str(i): net for i, net in enumerate(pins, 1)})
    parts = {f.GetReference(): f for f in board.GetFootprints()
             if not f.GetReference().startswith("H") and not f.GetAttributes() & pcbnew.FP_BOARD_ONLY}
    assert parts.keys() == items.keys(), (name, parts.keys() ^ items.keys())
    if name == "io":
        marks = [t.GetPosition().y for t in board.GetDrawings() if hasattr(t, "GetText") and t.GetText() == "ON"]
        assert len(marks) == 2 and min(marks) > parts["SW1"].FindPadByNumber("1").GetPosition().y
    for ref, c in items.items():
        fp = parts[ref]
        kind = c.get("kind", "DIP")
        pads = {p.GetNumber(): p for p in fp.Pads()}
        nets = {i: "NC" if p.GetNetname().startswith("unconnected-(") else p.GetNetname().lstrip("/") for i, p in pads.items()}
        assert nets == c["pins"], (name, ref, nets, c["pins"])
        xy = {i: (round((p.GetPosition().x-origin.x)/1e6, 4),
                  round((p.GetPosition().y-origin.y)/1e6, 4)) for i, p in pads.items()}
        x, y = xy["1"]
        x2, y2 = xy["2"]
        note = "無極性"
        if kind == "DIP":
            assert fp.GetValue() == c["device"] and "Socket" in str(fp.GetFPID().GetLibItemName()), (name,ref,fp.GetValue(),c["device"])
            assert xy[str(len(pads))][0] == x and xy[str(len(pads))][1] < y == y2 and x < x2
            note = "切欠き左、1番左手前"
        elif kind in ("LED", "CP", "RN"):
            right = (name, ref) == ("io", "RN1")
            assert y == y2 and (x > x2 if right else x < x2)
            if kind == "LED" and ref != "D1":
                assert pads["1"].GetPosition().x < parts["D"+str(int(ref[1:])-1)].FindPadByNumber("1").GetPosition().x
            if kind == "CP":
                assert (nets["1"], nets["2"]) == ("VCC", "GND")
            note = {"LED":"左が陰極", "CP":"左が＋", "RN":"右が共通" if right else "左が共通"}[kind]
        elif kind == "J":
            for i in range(len(pads)):
                px, py = xy[str(i+1)]
                assert abs(px-x-i//2*2.54) < 0.001 and abs(py-y+i%2*2.54) < 0.001
            side = ("表ソケット" if ref=="J3" else "表ヘッダ") if name=="io" else "裏ヘッダ"
            note = "1番左手前、" + side
            if name == "io" and ref in ("J1", "J2"):
                # F.Fab の開口の左右の短辺。両方とも奇数列より手前。
                walls = []
                for line in fp.GraphicalItems():
                    if line.GetLayerName() != "F.Fab" or not hasattr(line, "GetStart"):
                        continue
                    a, b = line.GetStart(), line.GetEnd()
                    if a.x == b.x and min(a.y,b.y) > pads["1"].GetPosition().y:
                        walls.append(a.x)
                assert len(walls) == 2 and sum(walls) == pads["1"].GetPosition().x + pads["60"].GetPosition().x
                note += "、切欠き手前"
        elif kind == "SW":
            assert x == x2 and y < y2 and nets["2"] == "GND"
            note = "手前がGND"
        else:
            assert kind in ("C", "R"), (ref, kind)
        yield [name, rev, ref, kind, note, x, y, nets["1"], len(pads), json.dumps(xy)]


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("検査に -O は使えません")
    with tempfile.TemporaryDirectory() as work:
        rows = [r for name in CARDS for r in inspect(name, Path(work))]
    with Path(sys.argv[1]).open("x", encoding="utf-8-sig", newline="") as out:
        csv.writer(out).writerows([["card","rev","ref","kind","top_view","x1_mm","y1_mm","net1","pads","xy_mm"], *rows])
    print(len(rows), "parts", sum(r[-2] for r in rows), "pins")
