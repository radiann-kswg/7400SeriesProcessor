"""部品の穴とビアを、製造元の設計の条件（2 層・銅厚 1 oz）と比べる。python fab_rule.py <基板.kicad_pcb>...

条件は JLCPCB の製造能力の頁（2026-12-22 の写し）: 部品の穴の環 0.20 以上（下限 0.18、推奨 0.25）、
部品の穴の縁から別の信号の銅 0.28 以上（推奨 0.35）、ランドから配線 0.10 以上。
環の幅と、配線や銅までの距離は別々に判定する。口（J1・J2…）ごとのランド〜配線は、設計の目標 0.20 とも比べる（外れても終了コードは変えない）。
環の条件が設計の値か仕上がりの値かは製造元に未確認なので、環は届くかどうかだけを出し、合格とは書かない（所有者決定 2026-12-24）。
仕上がりの値と読むときは、穴の径の公差（+0.13）の半分と、位置の公差（縦横 0.075）の対角を引き、0.20 に届かない部品を並べる。
寸法は基板のデータの値（公称）で、mm。
"""
from pathlib import Path
import sys

from shapely import STRtree, get_coordinates
from shapely.geometry import LineString

from j1_land import load

RING, HOLE_CU, PAD_CU, GOAL, E = 0.20, 0.28, 0.10, 0.20, 1e-3
LOSS = 0.13 / 2 + 0.075 * 2 ** .5


def check(path):
    items, _ = load(path)
    pth = [i for i in items if i[0] == "パッド" and i[5].area > 0]
    j1 = [i for i in pth if i[1].startswith("J1.")]
    r = lambda g: (g.bounds[2] - g.bounds[0]) / 2
    ring = lambda i: min(i[4].bounds[2] - i[4].bounds[0], i[4].bounds[3] - i[4].bounds[1]) / 2 - r(i[5])
    # 面は縁の線分に分け、1 mm 以内の相手だけを測る（面どうしの重なりは DRC が見る）
    cu = [(o[0], o[2], o[4]) for o in items if o[0] != "面"]
    for o in items:
        if o[0] == "面":
            for g in getattr(o[4], "geoms", [o[4]]):
                for c in (g.exterior, *g.interiors):
                    q = get_coordinates(c)
                    cu += [("面", o[2], LineString(s)) for s in zip(q, q[1:])]
    tree = STRtree([c[2] for c in cu])
    near = lambda i, k: min(((i[k].distance(cu[j][2]), i[1], cu[j][0]) for j in tree.query(i[k], "dwithin", 1.0)
                             if cu[j][1] != i[2]), default=(9, i[1], "なし"))
    low = min((ring(i), i[1]) for i in pth)
    h = min(near(i, 5) for i in pth)
    p = min(near(i, 4) for i in pth)
    sizes = sorted({(round(2 * r(i[4]), 2), round(2 * r(i[5]), 2)) for i in j1})
    track = lambda i: min((i[4].distance(cu[j][2]) for j in tree.query(i[4], "dwithin", 1.0)
                           if cu[j][1] != i[2] and cu[j][0] == "配線"), default=9)
    jack = {}
    for i in pth:
        if i[1].startswith("J"):
            jack.setdefault(i[1].split(".")[0], []).append(track(i))
    goal = {k: min(v) for k, v in sorted(jack.items())}
    a, b, c = low[0] >= RING - E, h[0] >= HOLE_CU - E and p[0] >= PAD_CU - E, min(goal.values()) >= GOAL - E
    worst = {}
    for i in pth:
        k, v = i[1].split(".")[0], ring(i) - LOSS
        if v < RING - E:
            worst[k] = min(v, worst.get(k, 9))
    say = lambda x: "合う" if x else "外れ"
    return (f"{Path(path).stem.replace('_final', ''):9} J1 {len(j1)} 個 ランド／穴 {sizes} 環 {min(map(ring, j1)):.3f}"
            f"｜全部の部品の穴 {len(pth)} 個: 環の最小 {low[0]:.3f}（{low[1]}）、穴〜銅 {h[0]:.3f}（{h[1]}–{h[2]}）、"
            f"ランド〜銅 {p[0]:.3f}（{p[1]}–{p[2]}）"
            f"｜口ごとのランド〜配線 {'、'.join(f'{k} {v:.3f}' for k, v in goal.items())}"
            f"｜環: 公称で {'届く' if a else '届かない'}（合否は製造元の確認待ち）、仕上がりの読みで届かない部品 "
            f"{'、'.join(f'{k} {v:.3f}' for k, v in sorted(worst.items())) or 'なし'}｜"
            f"銅までの距離: {say(b)}、目標 0.20: {say(c)}"), a and b


if __name__ == "__main__":
    res = [check(a) for a in sys.argv[1:]]
    print("\n".join(t for t, _ in res))
    sys.exit(not all(k for _, k in res))
