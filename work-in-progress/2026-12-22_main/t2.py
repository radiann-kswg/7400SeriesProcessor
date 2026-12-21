"""D93 試作。KiCad 10 の Python で 3 枚のコピーを照合する。"""
import csv
from math import dist
from pathlib import Path

import pcbnew as k

from link import BUS, LEFT, SERVICE, g

FILES = dict(L="main_L_T2", R="main_R_T2", B="bridge")
# KiCad 編集用の図枠原点 (50,50) を共通台の座標へ移す。B は左へ 9 mm 延長。
ORIGIN = dict(L=(0, 0), R=(199, 0), B=(104, 0.25))
GUIDES = {"H1": (99.50, 13.50), "H2": (191.50, 9.50), "H3": (288.50, 14.35)}


def expected():
    pins = {}
    for jack in g.connectors(g.load_card("main")):
        ref = jack["ref"]
        pins["L" if ref in LEFT else "R", ref] = jack["signals"]
    for s in "LR":
        pins[s, "J21"] = ["VCC", "GND"] * 2
    pins["L", "J22"] = ["VCC", "GND", "NC"]
    rows = list(csv.DictReader(Path(__file__).with_name("bridge.csv").read_text().splitlines()))
    if sorted(r["signal"] for r in rows) != sorted(BUS + SERVICE + ["GND"]*29 + ["NC"]*2):
        raise ValueError("境界 26、保守 3、GND 29、未接続 2 を確認")
    for s, ref, col in [("L", "J20", "L_J20"), ("B", "JL", "JL"),
                        ("B", "JR", "JR"), ("R", "J20", "R_J20")]:
        if sorted(int(r[col]) for r in rows) != list(range(1, 61)):
            raise ValueError(col)
        pins[s, ref] = [r["signal"] for r in sorted(rows, key=lambda r: int(r[col]))]
    return pins


def project(folder, name, ext):
    filename = name + ext
    return folder / name / filename if (folder / name).is_dir() else folder / filename


def copper(board):
    """基板ごとに同じネットの全パッドへ銅が続くことを検査。"""
    board.BuildConnectivity()
    c = board.GetConnectivity()
    by_net = {}
    for fp in board.GetFootprints():
        for pad in fp.Pads():
            if pad.GetNetname():
                by_net.setdefault(pad.GetNetname(), []).append(pad)
    for net, pads in by_net.items():
        if len(pads) == 1 and net in SERVICE:
            continue
        wanted = {p.m_Uuid.AsString() for p in pads}
        connected = {a.m_Uuid.AsString() for a in c.GetConnectedItems(pads[0]) if isinstance(a, k.PAD)}
        if connected != wanted or len(wanted) < 2:
            raise ValueError((net, len(connected), len(wanted)))


def inspect(folder):
    pads, holes = {}, {}
    for side, name in FILES.items():
        b = k.LoadBoard(str(project(folder, name, ".kicad_pcb")))
        copper(b)
        ox, oy = ORIGIN[side]
        def xy(point):
            return round(point.x / 1e6 - 50 + ox, 5), round(point.y / 1e6 - 50 + oy, 5)
        edge, = [d for d in b.GetDrawings() if d.GetLayer() == k.Edge_Cuts]
        if (xy(edge.GetStart()), xy(edge.GetEnd())) != {
                "L": ((0, 0), (189, 210)), "R": ((199, 0), (496, 210)),
                "B": ((95, .25), (293, 18.75))}[side]:
            raise ValueError((side, "外形"))
        for fp in b.GetFootprints():
            ref = fp.GetReference()
            if side == "B" and ref not in GUIDES:
                ref = {"JL1": "JL", "JR1": "JR"}[ref]  # bridge.csv の列名
            for p in fp.Pads():
                point = xy(p.GetPosition())
                if not p.GetNumber():
                    if p.GetNetname() or p.GetAttribute() != k.PAD_ATTRIB_NPTH:
                        raise ValueError((side, ref))
                    if ref in GUIDES:
                        if p.GetDrillSize() != k.VECTOR2I(2500000, 2500000) or (side, ref) in holes:
                            raise ValueError((side, ref, "案内穴"))
                        holes[side, ref] = point
                    continue
                if ref in ("J20", "JL", "JR"):
                    if fp.IsFlipped() != (side == "B") or p.GetDrillSize() != k.VECTOR2I(850000, 850000):
                        raise ValueError((side, ref, "実装面・穴径"))
                key = side, ref, int(p.GetNumber())
                if key in pads:
                    raise ValueError(key)
                pads[key] = (p.GetNetname() or "NC", *point)
    return pads, holes


def joined(pads):
    for s in "LR":
        for i in range(1, 61):
            other = i + 1 if i % 2 else i - 1
            yield pads[s, "J20", i], pads["B", "J" + s, other]


def check(pads, holes):
    want = {(s, ref, i): v for (s, ref), nets in expected().items() for i, v in enumerate(nets, 1)}
    got = {key: v[0] for key, v in pads.items()}
    if want != got:
        raise ValueError(want.items() ^ got.items())
    for s, x in (("L", 108), ("R", 206.34)):
        for i in range(1, 61):
            if pads[s, "J20", i][1:] != (round(x + (i-1)//2 * 2.54, 5), 10.77 if i % 2 else 8.23):
                raise ValueError((s, i))
    for a, b in joined(pads):
        if a != b:
            raise ValueError((a, b))
    keys = {("B", h): pt for h, pt in GUIDES.items()}
    keys.update({("L", "H1"): GUIDES["H1"], ("R", "H3"): GUIDES["H3"]})
    if holes != keys:
        raise ValueError(holes.items() ^ keys.items())


def seats(holes):
    """水平な板と直径 2 mm の棒。棒が輪郭から外れた場合も判定する。"""
    valid = []
    for angle in (0, 180):
        for dx in (-2.54, 0, 2.54):
            for dy in (-2.54, 0, 2.54):
                for ref, (x, y) in GUIDES.items():
                    if ("B", ref) not in holes:
                        continue
                    u, v = x - dx, y - dy
                    if angle:
                        u, v = 388 - u, 19 - v
                    if not (95 <= u <= 293 and .25 <= v <= 18.75):
                        continue
                    if not any(dist(pt, (u, v)) <= .25 for (s, _), pt in holes.items() if s == "B"):
                        break
                else:
                    valid.append((angle, dx, dy))
    return valid


def approach(pads, holes, degrees=5, height=26):
    """端子同士が向き合う離散位置。斜めに降ろすときに板下面に先に当たる棒を探す。"""
    from math import cos, radians, tan
    t = radians(degrees)
    contacts = {(x, y) for (s, ref, _), (_, x, y) in pads.items() if s != "B" and ref == "J20"}
    stops = [pt for (s, _), pt in holes.items() if s == "B"]
    results = {}
    for angle in (0, 180):
        for offset in (-98.34, 0, 98.34):
            for i in (-1, 0, 1):
                for j in (-1, 0, 1):
                    dx, dy = offset + i*2.54, j*2.54
                    if (angle, dx, dy) == (0, 0, 0):
                        continue

                    def moved(x, y):
                        if angle:
                            x, y = 388-x, 19-y
                        return round(x+dx, 5), round(y+dy, 5)

                    overlap = contacts & {moved(*pt) for pt in contacts}
                    moved_holes = [moved(*pt) for pt in stops]
                    # 横の仮の合算誤差 0.2 mm、棒半径 1、穴半径 1.25。面内の回転は無視。
                    blocked = []
                    for x, y in overlap:
                        options = []
                        for a, b in stops:
                            d = dist((x, y), (a, b)) + .2
                            delta = .2 + 9*tan(t) + d*(1/cos(t)-1)
                            edge = min(a-95-dx, 293+dx-a, b-.25-dy, 18.75+dy-b)
                            gap = min(dist((a, b), pt) for pt in moved_holes)
                            # 棒の平らな先端を全幅で受けるか、半径 0.50 の中心部全体が板に当たる。
                            if ((edge > delta+1.01 and gap > delta+.25)
                                    or (edge > delta+.51 and gap > delta+1.76)):
                                options.append(height - (7.2 + 9/cos(t) + (d+1)*tan(t)))
                        blocked.append(max(options, default=-1))
                    results[angle, offset, i, j] = (len(overlap), min(blocked))
    return results


def compare_xml(folder, pads):
    """KiCad の実書出しで 3 枚を突き合わせる。NC は単独ネットのみ。"""
    from xml.etree import ElementTree
    actual = {}
    for s, name in FILES.items():
        for net in ElementTree.parse(project(folder, name, ".xml")).findall("nets/net"):
            label = net.get("name").removeprefix("/")
            if label.startswith("unconnected-"):
                if len(net.findall("node")) != 1:
                    raise ValueError(label)
                label = "NC"
            for node in net.findall("node"):
                ref = node.get("ref")
                if s == "B":
                    ref = {"JL1": "JL", "JR1": "JR"}[ref]
                key = s, ref, int(node.get("pin"))
                if key in actual:
                    raise ValueError(key)
                actual[key] = label
    diff = actual.items() ^ {k: v[0] for k, v in pads.items()}.items()
    if diff:
        raise ValueError(diff)


if __name__ == "__main__":
    import sys
    here = Path(sys.argv[1]).resolve()
    pins, guides = inspect(here)
    check(pins, guides)
    compare_xml(here, pins)
    trials = approach(pins, guides)
    print("cases", len(trials), "min mm", min(d for n, d in trials.values()))
    print(len(pins), "pins match", len(list(joined(pins))), "mates match", seats(guides))
