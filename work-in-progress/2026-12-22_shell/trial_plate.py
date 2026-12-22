"""基板を発注する前に囲いを試すための、代わりの板 2 枚の STL。python3 trial_plate.py <リポジトリ>
カード側は acc P4 の外形・J1・支柱の穴をそのまま写す。母板側は acc の口の周りだけ。どちらも厚さ 1.6 mm。
座標は shell_geom.py と同じで、J1.1 が原点、x は奇数列、y は手前が正。z=0 が母板の上面。"""
import re, sys
from pathlib import Path
from solid import *
T, PIN_HOLE, C = 1.6, 1.2, "acc"                      # 板の厚さ、端子の穴（基板は 1.0。印刷で細る分を足す）、写すカード

def card(path):
    """基板から外形・J1 の 22 穴・支柱の 4 穴を、J1.1 を原点にして読む。"""
    t = path.read_text(encoding="utf8"); num = r"([-\d.]+)"; hole = []; pin = {}
    for b in re.findall(r"\n\t\(footprint .*?\n\t\)", t, re.S):
        x, y, a = [float(v or 0) for v in re.search(rf"\n\t\t\(at {num} {num}(?: {num})?\)", b).groups()]
        if "MountingHole" in b.split("\n")[1]: hole.append((x, y))
        elif re.search(r'"Reference" "J1"', b):
            assert a == 90
            for m in re.finditer(rf'\(pad "(\d+)"[^(]*\(at {num} {num}', b): pin[int(m[1])] = (x + float(m[3]), y - float(m[2]))
    e = [tuple(map(float, m)) for b in re.findall(r'\n\t\(gr_(?:line|rect)(?:(?!\n\t\)).)*?"Edge\.Cuts"', t, re.S) for m in [re.search(rf"\(start {num} {num}\)\s*\(end {num} {num}\)", b).groups()]]
    ox, oy = pin[1]; xs = [v for q in e for v in q[0::2]]; ys = [v for q in e for v in q[1::2]]
    rel = lambda q: (round(q[0] - ox, 3), round(q[1] - oy, 3))
    return rel((min(xs), min(ys))) + rel((max(xs), max(ys))), {k: rel(v) for k, v in pin.items()}, sorted(map(rel, hole))

def plate(outline, pin, hole, z):
    x0, y0, x1, y1 = outline
    m = box(x0, x1, y0, y1, z, z + T)
    m = m - box(-3, 3, -3, 3, z - 1, z + T + 1).rotate((0, 0, 45)).translate((x0, y1, 0))      # 1 番のある左手前の角を落とす
    for x, y in pin.values(): m = m - cyl(x, y, z - 1, z + T + 1, PIN_HOLE)
    for x, y in hole: m = m - cyl(x, y, z - 1, z + T + 1, M3)
    return m

if __name__ == "__main__":
    out, pin, hole = card(Path(sys.argv[1]) / "hw/cards/acc/pcb/acc.kicad_pcb")
    want = {i + 1: (round(P * (i // 2), 3), -P * (i % 2)) for i in range(N[C])}
    print("J1 の穴が囲いの計算と違うもの:", {k: (pin[k], want[k]) for k in want if max(abs(pin[k][j] - want[k][j]) for j in (0, 1)) > 1e-6})
    front = [(H1X, HY), (round(L(C) + H2X, 3), HY)]
    print("手前の支柱が囲いの計算と違うもの:", [h for h in front if h not in hole], " 4 穴", hole, " 外形", out)
    x0, y0, x1, y1 = out; main = (x0 - 4, y0 - 4, x1 + 4, y1 + 6)
    a, b = plate(out, pin, hole, CARD_GAP), plate(main, pin, hole, -T)
    # 組んだ姿勢での当たり（板と囲い、板とソケット）
    r, s = ring(C), skirt(C).translate((0, 0, CARD_GAP))
    sock = box(-SOCK[0], L(C) + SOCK[0], SOCK[2], SOCK[1], 0, SOCK_H)
    for x, y in pin.values(): sock = sock - cyl(x, y, -1, SOCK_H + 1, 1.1)      # 端子の入る穴
    for n, u, v in (("カードの板と輪", a, r), ("カードの板と筒", a, s), ("母板の板と輪", b, r), ("母板の板とソケット", b, sock), ("輪と筒", r, s)): print(f"{n}の重なり {(u ^ v).volume():.4f} mm3")
    # 間違った差し方: 板と筒を一緒に降ろす。支柱は手前の 2 本が輪の中、奥の 2 本が 11 mm で立っている
    back = [h for h in hole if h not in front]; F = r + sock
    for x, y in front: F = F + cyl(x, y, BASE, BASE + SPC_L, 5.5)
    for x, y in back: F = F + cyl(x, y, 0, 11.0, 5.5)
    def down(which, rot, dx, dy):
        q = skirt(which) + plate(out, pin, hole, 0)
        for x, y in pin.values(): q = q + cyl(x, y, -PIN_OUT, 0, 0.9)
        if rot: q = q.rotate((0, 0, 180)).translate((L(C), -P, 0))
        q = q.translate((dx, dy, 0))
        for g in np.arange(24.0, CARD_GAP - 1e-6, -0.05):
            if (q.translate((0, 0, float(g))) ^ F).volume() > 1e-3: return g
        return None
    tests = [("正しい向き", C, 0, 0, 0), ("逆向き（J1 を合わせる）", C, 1, 0, 0), ("逆向き（支柱を合わせる）", C, 1, -P, 0), ("右へ 1 列", C, 0, P, 0), ("左へ 1 列", C, 0, -P, 0), ("手前へ 1 段", C, 0, 0, P), ("奥へ 1 段", C, 0, 0, -P), ("clk の筒", "clk", 0, 0, 0), ("clk の筒の逆向き", "clk", 1, 0, 0)]
    for n, w, rot, dx, dy in tests:
        g = down(w, rot, dx, dy); print(f"{n}: " + ("板の間隔 11.05 mm まで降りる" if g is None else f"板の間隔 {g:.2f} mm で止まる。ピンの先はソケットの入口の {g - PIN_OUT - SOCK_H:.2f} mm 手前"))
    save(a, "trial_card.stl"); save(b, "trial_main.stl")
