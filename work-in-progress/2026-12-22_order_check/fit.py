"""部品の胴をどこまで大きくしてよいかを、基板の部品どうしの間から出す。

python fit.py <リポジトリ>  （shapely を使う）

相手は、ほかの部品の F.Fab の外形、M3 の座とねじの頭（直径 8.0 mm）、基板の縁。
積層セラミックは足を結ぶ線の向きに長い長方形（長さ L × 厚さ W）、電解と LED は円、集合抵抗と抵抗は長方形で見る。
"""
import math, re, sys
from pathlib import Path
from shapely import affinity
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

CARDS = "acc alu8 ram rsel mul reg8_574 bsel io".split()
GAP = 0.25          # 胴どうしに残す隙間 mm
num = r"([-\d.]+)"

def blocks(t, head):
    i = 0
    while (i := t.find("\n\t(" + head, i)) >= 0:
        j = t.find("\n\t)", i); yield t[i:j + 3]; i = j

def load(path):
    t = path.read_text(encoding="utf8"); parts = []; edge = []
    for b in blocks(t, "footprint "):
        name = re.match(r'\s*\(footprint "([^"]+)"', b)[1].split(":")[-1]
        ref = re.search(r'\(property "Reference" "([^"]*)"', b)[1]
        x, y, _, a = re.search(rf"\n\t\t\(at {num} {num}( {num})?\)", b).groups()
        back = '(layer "B.Cu")' in b.split("(property", 1)[0]
        x, y, a = float(x), float(y), float(a or 0)
        pads = {m[1]: (float(m[2]), float(m[3])) for m in re.finditer(rf'\(pad "([^"]*)"[^(]*\(at {num} {num}', b)}
        drill = [float(v) for v in re.findall(r"\(drill ([\d.]+)", b)]
        g = []
        for m in re.finditer(rf'\(fp_(line|rect)\s*\(start {num} {num}\)\s*\(end {num} {num}\)(?:(?!\(fp_).)*?\(layer "[FB]\.Fab"\)', b, re.S):
            p = [float(v) for v in m.groups()[1:]]
            g.append(LineString([p[:2], p[2:]]) if m[1] == "line" else box(*sorted(p[0::2])[:1], *sorted(p[1::2])[:1], max(p[0::2]), max(p[1::2])))
        for m in re.finditer(rf'\(fp_circle\s*\(center {num} {num}\)\s*\(end {num} {num}\)(?:(?!\(fp_).)*?\(layer "[FB]\.Fab"\)', b, re.S):
            c = [float(v) for v in m.groups()]; g.append(Point(c[:2]).buffer(math.dist(c[:2], c[2:])))
        place = lambda s, x=x, y=y, a=a: affinity.translate(affinity.rotate(s, -a, origin=(0, 0)), x, y)
        if name.startswith("MountingHole"): body = Point(x, y).buffer(4.0)
        elif g: body = place(unary_union(g).envelope)
        else: continue
        parts.append(dict(ref=ref, name=name, body=body, back=back, ang=a, place=place, pads=pads, drill=drill))
    for b in [m[0] for m in re.finditer(r'\n\t\(gr_(?:line|rect)(?:(?!\n\t\)).)*?\(layer "Edge\.Cuts"\)', t, re.S)]:
        p = [float(v) for v in re.search(rf"\(start {num} {num}\)\s*\(end {num} {num}\)", b).groups()]; edge += [p[:2], p[2:]]
    xs, ys = zip(*edge)
    return parts, box(min(xs), min(ys), max(xs), max(ys))

def grow(shape, others, board):
    """shape(s) が相手に GAP まで近づく最大の s。"""
    lo, hi = 0.0, 40.0
    for _ in range(40):
        s = (lo + hi) / 2; q = shape(s)
        ok = board.buffer(1e-6).contains(q) and all(q.distance(o["body"]) >= GAP for o in others)
        lo, hi = (s, hi) if ok else (lo, s)
    return lo

KIND = {"C_Disc": "C", "CP_Radial": "CP", "LED_D3": "LED", "R_Array": "RN", "R_Axial": "R"}
if __name__ == "__main__":
    root = Path(sys.argv[1]); worst = {}
    for c in CARDS:
        parts, board = load(root / f"hw/cards/{c}/pcb/{c}.kicad_pcb")
        for p in parts:
            k = next((v for h, v in KIND.items() if p["name"].startswith(h)), None)
            if not k: continue
            others = [o for o in parts if o is not p and o["back"] == p["back"]]
            near = min(others, key=lambda o: o["body"].distance(p["body"]))
            P = list(p["pads"].values()); mx = sum(a for a, _ in P) / len(P); my = sum(b for _, b in P) / len(P)
            hx = (max(a for a, _ in P) - min(a for a, _ in P)) / 2; hy = (max(b for _, b in P) - min(b for _, b in P)) / 2
            rect = lambda L, W: p["place"](box(mx - L / 2, my - W / 2, mx + L / 2, my + W / 2) if hx >= hy else box(mx - W / 2, my - L / 2, mx + W / 2, my + L / 2))
            if k in ("CP", "LED"): r = {"直径": 2 * grow(lambda s: p["place"](Point(mx, my).buffer(s)), others, board)}
            elif k == "C": r = {"厚さ（長さ 5.0 のとき）": grow(lambda s: rect(5.0, s), others, board), "厚さ（長さ 7.5 のとき）": grow(lambda s: rect(7.5, s), others, board), "長さ（厚さ 3.2 のとき）": grow(lambda s: rect(s, 3.2), others, board)}
            elif k == "RN":
                L = 2 * max(hx, hy) + 2.54; r = {f"厚さ（長さ {L:.1f} のとき）": grow(lambda s: rect(L, s), others, board), "長さ（厚さ 2.5 のとき）": grow(lambda s: rect(s, 2.5), others, board)}
            else: r = {"直径": grow(lambda s: rect(6.8, s), others, board)}
            print(f"{c:9}{p['ref']:5}穴 {p['drill'][0]}  " + "  ".join(f"{a} {v:.2f}" for a, v in r.items()) + f"  隣 {near['ref']} {p['body'].distance(near['body']):.2f}")
            if c not in ("bsel", "io"):
                for a, v in r.items(): worst[k, a] = min(worst.get((k, a), (99, "")), (v, f"{c} {p['ref']}"))
    print("\n先行 6 枚でいちばん狭い所（隙間 %.2f mm を残す）" % GAP)
    for (k, a), (v, w) in worst.items(): print(f"  {k:4}{a} {v:.2f} mm（{w}）")
