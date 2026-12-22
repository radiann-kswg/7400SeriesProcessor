"""筒をカードへ、輪を母板へ、別々にねじで留める形。python3 screwed.py <リポジトリ> [check]（check は全カードの差し違えも調べる）
筒: カードの上から M3×5 を、筒の座の下のボスの止まり穴へ直接ねじ込む。位置はねじの穴で決まり、内側の窓は J1 のヘッダの樹脂を逃げる。
輪: 母板の下から M3×5 を、輪の下の止まり穴へ直接ねじ込む。輪の上面には、筒のボスの入るくぼみだけがある。
ボス・窓・筒の端の寸法は、Codex の比較（2026-12-22）の値。"""
import sys
from pathlib import Path
import solid
from solid import *
from trial_plate import card, plate, T
BOSS, BOSS_H, BOSS_TAP = 5.4, 4.8, 4.0                  # 筒のボスの径、カードの下面からの高さ、止まり穴の深さ（M3×5 の先は 3.4）
PIT_R, PIT = 3.8, 4.8                                   # 輪の上のくぼみの半径と底。tilt.c の POCKET と同じ値にする
TAP, TAP_TOP = 2.6, 4.0                                 # 止まり穴の径と、輪の穴の深さ（M3×5 の先は 3.4。M3×6 では底に当たる）
WIN, WIN_H = (0.35, 0.30), 1.35                         # ヘッダの樹脂（幅 5.08）との隙間（端、横）、窓の深さ（切り欠きの上端も同じ高さ）。板の間隔が 10.45 まで縮んでも当たらない値
def ring2(c):
    LL = L(c); m = solid_ring(c)
    for x in (H1X, LL+H2X):
        m = m + (cyl(x, HY, 0, RING_H, SPC + .1) ^ box(-EX_L, LL+EX_R, RO[1], RO[0], 0, RING_H)) - box(-RI[0], LL+RI[0], RI[2], RI[1], -1, 20)
        m = m - cyl(x, HY, -1, TAP_TOP, TAP) - cyl(x, HY, PIT, 20, 2*PIT_R)
    for x, s in ribs(c, code): m = m + (box(x-RIB_W/2, x+RIB_W/2, SI[1]+.2, RI[1]+.4, 0, RING_H) if s == "F" else box(x-RIB_W/2, x+RIB_W/2, RI[2]-.4, SI[2]-.2, 0, RING_H))
    return m
def skirt2(c):
    LL = L(c); m = solid_skirt(c) - box(-END, LL+END, SI[2], SI[1], -20, -WIN_H)
    m = m + (box(-SI[0]-.1, LL+SI[0]+.1, SI[2]-.1, SI[1]+.1, -WIN_H, 0) - box(-SOCK[0]-WIN[0], LL+SOCK[0]+WIN[0], SOCK[2]-WIN[1], SOCK[1]+WIN[1], -5, 1))
    for x, s in ribs(c, code): m = m - (box(x-SLOT_W/2, x+SLOT_W/2, SI[1]-.1, SO[1]+.1, -3, -WIN_H) if s == "F" else box(x-SLOT_W/2, x+SLOT_W/2, SO[2]-.1, SI[2]+.1, -3, -WIN_H))
    for x in (H1X, LL+H2X): m = m + cyl(x, HY, -BOSS_H, 0, BOSS) - cyl(x, HY, -BOSS_TAP, 1, TAP)
    return m
solid_ring, solid_skirt = solid.ring, solid.skirt
def fixed2(c): return ring2(c) + box(-SOCK[0], L(c)+SOCK[0], SOCK[2], SOCK[1], 0, SOCK_H)
solid.ring, solid.skirt, solid.fixed = ring2, skirt2, fixed2

def pads(path):
    """全端子の穴の位置（J1.1 が原点）。カードの裏に足が出る所。"""
    import re, math
    t = path.read_text(encoding="utf8"); num = r"([-\d.]+)"; r = []; o = None
    for b in re.findall(r"\n\t\(footprint .*?\n\t\)", t, re.S):
        x, y, a = [float(v or 0) for v in re.search(rf"\n\t\t\(at {num} {num}(?: {num})?\)", b).groups()]
        ref = re.search(r'"Reference" "([^"]+)"', b)[1]; w = math.radians(a)
        for n, px, py in re.findall(rf'\(pad "([^"]*)" thru_hole[^(]*\(at {num} {num}', b):
            px, py = float(px), float(py); q = (x + px*math.cos(w) + py*math.sin(w), y - px*math.sin(w) + py*math.cos(w))
            if (ref, n) == ("J1", "1"): o = q
            r.append((ref, n, q))
    return [(ref, n, x - o[0], y - o[1]) for ref, n, (x, y) in r]

if __name__ == "__main__":
    repo = Path(sys.argv[1]); C = "acc"
    for c in ("acc", "alu8", "ram", "rsel", "mul", "reg8_574"):
        s = skirt2(c); near = sorted((round((s ^ cyl(x, y, -2.5, 0, 0.1 + 2*2.0)).volume(), 3), ref, n) for ref, n, x, y in pads(repo / f"hw/cards/{c}/pcb/{c}.kicad_pcb") if ref != "J1")
        print(f"{c}: 部品の足のはんだ（中心から 2.0 mm、裏へ 2.5 mm）と筒の重なり", [q for q in near if q[0] > 0] or "なし")
    out, pin, hole = card(repo / f"hw/cards/{C}/pcb/{C}.kicad_pcb")
    a, r, s = plate(out, pin, hole, CARD_GAP), ring2(C), skirt2(C).translate((0, 0, CARD_GAP))
    head = box(-SOCK[0], L(C)+SOCK[0], SOCK[2], SOCK[1], SOCK_H, CARD_GAP)
    sock = box(-SOCK[0], L(C)+SOCK[0], SOCK[2], SOCK[1], 0, SOCK_H)
    for x, y in pin.values(): sock = sock - cyl(x, y, -1, SOCK_H + 1, 1.1)
    for n, u, v in (("カードの板と筒", a, s), ("ヘッダの樹脂と筒", head, s), ("輪と筒", r, s), ("ソケットと輪", sock, r), ("ソケットと筒", sock, s)): print(f"{n}の重なり {(u ^ v).volume():.4f} mm3")
    F = r + sock
    for x, y in [h for h in hole if h[1] < -5]: F = F + cyl(x, y, 0, 11.0, 5.5)
    def down(which, rot, dx, dy, F=F):
        q = skirt2(which) + plate(out, pin, hole, 0)
        for x, y in pin.values(): q = q + cyl(x, y, -PIN_OUT, 0, 0.9)
        if rot: q = q.rotate((0, 0, 180)).translate((L(C), -P, 0))
        q = q.translate((dx, dy, 0))
        for g in np.arange(24.0, CARD_GAP - 1e-6, -0.05):
            if (q.translate((0, 0, float(g))) ^ F).volume() > 1e-3: return g
    tests = [("正しい向き", C, 0, 0, 0), ("逆向き（J1 を合わせる）", C, 1, 0, 0), ("逆向き（穴を合わせる）", C, 1, -P, 0), ("右へ 1 列", C, 0, P, 0), ("左へ 1 列", C, 0, -P, 0), ("手前へ 1 段", C, 0, 0, P), ("奥へ 1 段", C, 0, 0, -P), ("clk の筒", "clk", 0, 0, 0), ("clk の筒の逆向き", "clk", 1, 0, 0)]
    for n, w, rot, dx, dy in tests:
        g = down(w, rot, dx, dy); print(f"{n}: " + ("板の間隔 11.05 mm まで降りる" if g is None else f"板の間隔 {g:.2f} mm で止まる。ピンの先はソケットの入口の {g - PIN_OUT - SOCK_H:.2f} mm 手前"))
    for d in (0.3, 0.4, 0.5):
        q = [down(C, 0, 0, 0, F - r + r.translate((x, y, 0))) for x in (-d, d) for y in (-d, d)]
        print(f"輪だけが四隅の向きへ ±{d} mm ずれたとき:", "どれも 11.05 mm まで降りる" if q == [None]*4 else q)
    # 筒をカードへ逆に付けられるか: 窓を合わせると穴が、穴を合わせると窓が外れる
    b = skirt2(C).rotate((0, 0, 180)); h0 = head.translate((0, 0, -CARD_GAP))
    for n, dx in (("窓", L(C)), ("穴", L(C) - P)):
        q = b.translate((dx, -P, 0)); screws = cyl(H1X, HY, -3.4, 5, 3) + cyl(L(C)+H2X, HY, -3.4, 5, 3)
        print(f"筒を逆に付けて{n}を合わせたとき: ヘッダとの重なり {(q ^ h0).volume():.1f}、ねじとの重なり {(q ^ screws).volume():.1f} mm3")
    if "check" in sys.argv:
        solid.FX = FX = {c: fixed2(c) for c in N}; bad = []; low = 99
        print("正しい組で当たるもの:", {c: v for c in N if (v := solid.stop(c, c))} or "なし")
        for p in N:
            for q in N:
                for rot in (0, 180):
                    for off in {0.0, L(q)-L(p)}:
                        for k in (-1, 0, 1):
                            for j in (-1, 0, 1):
                                if p == q and not rot and (k, j) == (0, 0): continue
                                g = solid.stop(p, q, rot, (off if not rot else -off) + P*k, P*j); low = min(low, g or 0)
                                if g is None or g < PIN_OUT + SOCK_H + 1: bad.append((p, q, rot, off, k, j, g))
        print("違う差し方で、入口まで 1 mm を切る組:", len(bad), bad[:5], f" 最小の残り {low - PIN_OUT - SOCK_H:.2f} mm")
    save(r, "acc_ring2.stl"); save(skirt2(C), "acc_skirt2.stl", True); save(skirt2("clk"), "clk_skirt2.stl", True)
