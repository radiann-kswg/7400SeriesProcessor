"""EEPROM の案の番地の番（guard.py の 73・82 個の形）が壊れていないことを、押しボタン 1 個で確かめる手順（机上。審査待ち・未採用。README 9 章の終わり）。

    python3 -B guard_test.py 73|82      （4 並列。73 で約 3 分、82 で約 6 分）

ボタン: 番地の切替 U28 の 2 番（LC0 を受ける足）の手前に抵抗を 1 本入れ、押している間だけ足を L にする。奇数の番地では、記憶へ出る番地の下 1 bit だけが違う。
手順: 34h に語 A を書いておく → 番地 35h・語 B で、ボタンを押したまま WRITE INST → 異常の印が出て番地が進まない → 34h を読んで、語 A のまま。
番とその受け渡しの足 1 本を始めから外し（L か H）、次の 3 つを比べる。
    ふつうの 1 語      … 気づけるか
    一瞬の切れ         … 番が要る場面（書く間だけ U28 の 2 番が L。前の中身は書く語と同じ）。印が出ないまま 34h が変われば、番は効いていない
    ボタンの手順       … 番が効いていないことが分かるか
解錠の番地を分ける直し（page.py）を入れた配線で走らせる。
"""
import sys
from multiprocessing import Pool
import page as Pg
import guard as G

NEAR = {"M4": None, "X1": None, "X2": None, "X3": (5,), "S3": (9, 10, 12, 13), "N5": (9, 10, 12, 13), "N3": (1,), "N11": (1, 19), "N13": (4, 5), "U25": (1, 2, 3)}


def run(r, k, x, what, a=None, b=None):
    s = G.S(7, lambda i: G.WORD if what == "一瞬" and i == G.LA else G.OLD)
    if r: G.P.cut(s, r, k, x)
    s.load(G.LA, G.WORD); s.switch(write=True); net = s.ics["U28"][1][2]
    if what == "ボタン": G.P.cut(s, "U28", 2, 0)
    s.set_keys({G.WI})
    if what == "一瞬": s.go(a * G.MS); G.P.cut(s, "U28", 2, 0); s.go((b - a) * G.MS); G.heal(s, "U28", 2, net); s.go((G.WAIT + 25 - b) * G.MS)
    else: s.go((G.WAIT + 25) * G.MS)
    s.set_keys(set()); s.go(35 * G.MS); kind, bad = G.look(s); return kind + ("" if not bad else " " + "・".join(bad))


def one(j): return j, [run(*j, "ふつう"), run(*j, "一瞬", *((71, 111) if G.REC else (40, 80))), run(*j, "ボタン")]


if __name__ == "__main__":
    name = sys.argv[1]; Pg.use(); G.init(name); print(f"形 {name}")
    pins = [(r, k) for r, k in G.pins() if r in NEAR and (NEAR[r] is None or k in NEAR[r])]
    with Pool(4) as pool: got = pool.map(one, [(None, 0, 0)] + [(r, k, x) for r, k in pins for x in (0, 1)], chunksize=1)
    (_, base), *got = got; print("故障なし:", base); good = base[2]; quiet = "正しく書けた・印なし"
    dead = [(j, v) for j, v in got if "印なし" in v[1] and "ほか" in v[1]]; hid = [(j, v) for j, v in dead if v[0] == quiet]
    print(f"足 {len(pins)} 本 × L・H = {len(got)} 通り。番が効かない {len(dead)}、うちふつうの 1 語では気づけない {len(hid)}、うちボタンの手順で分かる {sum(v[2] != good for _, v in hid)}")
    for (r, k, x), v in got:
        if (r, k, x) in [j for j, _ in dead] or v[2] != good: print(f"  {r}.{k}={'LH'[x]}: ふつう〔{v[0]}〕 一瞬〔{v[1]}〕 ボタン〔{v[2]}〕")
