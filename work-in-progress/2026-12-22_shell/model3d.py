"""部品と基板の 3D データ（STEP）で、逆挿し・差し違えが端子の触れる前に止まるかを確かめる。
python3 model3d.py <カードの基板.step> <ヘッダ.step> <ソケット.step> [カード名]   （要: cadquery-ocp、trimesh、manifold3d。code.json のある所で動かす）
STEP は右手系（奥が +Y）なので、囲いは y を鏡に映してから組む。囲いの公差は size() で変える。"""
import sys
import solid, screwed
from screwed import *
from step2solid import solids
K = dict(SI=SI, SO=SO, RI=RI, RO=RO, RIB_W=RIB_W, SLOT_W=SLOT_W, WIN=WIN, END=END, PIT_R=PIT_R, RING_H=RING_H, SKIRT=SKIRT)
def size(e=0, dring=0, dskirt=0):
    """印刷の太り e（面ごと、負は痩せ）と、輪・筒の高さの誤差を入れる。"""
    v = dict(SI=tuple(a - s*e for a, s in zip(K["SI"], (1, 1, -1))), SO=tuple(a + s*e for a, s in zip(K["SO"], (1, 1, -1))),
             RI=tuple(a - s*e for a, s in zip(K["RI"], (1, 1, -1))), RO=tuple(a + s*e for a, s in zip(K["RO"], (1, -1))),
             RIB_W=K["RIB_W"] + 2*e, SLOT_W=K["SLOT_W"] - 2*e, WIN=tuple(w - e for w in K["WIN"]), END=K["END"] - e, PIT_R=K["PIT_R"] - e, RING_H=K["RING_H"] + dring, SKIRT=K["SKIRT"] + dskirt)
    for m in (solid, screwed): vars(m).update({k: x for k, x in v.items()})
def flat(m): return m.mirror((0, 1, 0))
def union(ms):
    r = Manifold()
    for m in ms: r = r + m
    return r
def rot(m, a, p): return m.translate(tuple(-v for v in p)).rotate(a).translate(p)
def place(path, down, c, dz=0):
    """部品の STEP を J1 の穴へ合わせる。端子の並び（最も長い向き）を x に、樹脂の底を z=0 に置く。down=True はカードの下向き。"""
    m = union(q for q in solids(path) if isinstance(q, Manifold)); b = m.bounding_box()
    if b[4] - b[1] > b[3] - b[0]: m = m.rotate((0, 0, 90))
    if down: m = m.rotate((180, 0, 0))
    b = m.bounding_box(); return m.translate(((L(c) - b[0] - b[3])/2, (P - b[1] - b[4])/2, dz))
def tip(m): return -m.bounding_box()[2]
class Rig:
    def __init__(s, board, header, socket, c="acc", slot=None):
        s.c, s.slot = c, slot or c
        b = [q for q in solids(board) if isinstance(q, Manifold)]; big = max(b, key=lambda q: q.volume()).bounding_box()
        s.board = union(b).translate((-(big[0] - OUT[0]), -(big[4] + OUT[1]), -big[2]))            # J1.1 を原点、裏を z=0 へ
        s.header, s.socket = place(header, True, c), place(socket, False, s.slot)
        s.pin, s.sock = tip(s.header), s.socket.bounding_box()[5]
        zs = [z for z in np.arange(-6, 0, 0.02) if s.header.slice(float(z)).area() > 50]; s.res = -min(zs)      # 樹脂の高さ
    def card(s, skirt_of=None): return s.board + s.header + flat(skirt2(skirt_of or s.c))
    def drop(s, m, fix, hi=24.0, lo=9.0, step=0.05):
        for g in np.arange(hi, lo, -step):
            if (m.translate((0, 0, float(g))) ^ fix).volume() > 2e-2: return round(float(g), 2)
    def seat(s, dx=0, dy=0):
        """正しい向きで止まる間隔。穴に入るピンは除き、樹脂・板・筒が輪とソケットに当たる所を見る。0.02 mm 刻み。"""
        body = s.board + flat(skirt2(s.c)) + (s.header ^ box(-50, 50 + L(s.c), -50, 50, -s.res - 0.01, 5))
        return s.drop(body, s.fix(dx, dy), 20.0, 10.0, 0.02)
    def fix(s, dx=0, dy=0): return flat(ring2(s.slot)).translate((dx, dy, 0)) + s.socket
    def cases(s):
        c, r = s.card(), lambda m, dx=0: rot(m, (0, 0, 180), (L(s.c)/2, P/2, 0)).translate((dx, 0, 0))
        yield "逆向き（J1 を合わせる）", r(c)
        yield "逆向き（穴を合わせる）", r(c).translate((H1X + (L(s.c) + H2X) - L(s.c), 0, 0))
        for n, x, y in (("右へ 1 列", P, 0), ("左へ 1 列", -P, 0), ("手前へ 1 段", 0, -P), ("奥へ 1 段", 0, P)): yield n, c.translate((x, y, 0))
        yield "clk の筒", s.card("clk"); yield "clk の筒の逆向き", r(s.card("clk"))
OUT = (-24.57, -45.555, 47.43, 3.445)               # acc P4 の外形（J1.1 が原点、手前が正）。左端と奥端で合わせる
def tolerance(g, touch):
    """公差。囲いも樹脂も縦にまっすぐな形なので、降りる途中の数か所の重なりだけを見る。樹脂は図面の外形の箱に置き換える。"""
    ends = lambda half: (half - P*(N[g.c]/2 - 1)/2)                  # 端の端子から樹脂の端まで
    sock = lambda dl, dw: box(-ends(14.17 + dl), L(g.c) + ends(14.17 + dl), P/2 - 2.5 - dw, P/2 + 2.5 + dw, 0, 8.5)
    print("正しい組が降りるか: 行は面ごとの印刷の太り e、列はソケットと筒の芯のずれ d（四隅の向き）")
    for name, dl, dw in (("公称", 0, 0), ("図面の最大（長さ +0.40、幅 +0.30）", 0.2, 0.15)):
        for e in (0, 0.05, 0.1, 0.15, 0.2):
            size(e); w = flat(skirt2(g.c)); r = flat(ring2(g.c)); s = sock(dl, dw); ok = []
            for d in (0, .1, .2, .3, .4):
                if all((w.translate((x, y, z)) ^ (r.translate((0, 0, 0)) + s)).volume() < 1e-3 for x in {-d, d} for y in {-d, d} for z in (18.0, 14.0, 11.06)): ok.append(d)
            head = box(-ends(13.87 + .15), L(g.c) + ends(13.87 + .15), P/2 - 2.625, P/2 + 2.625, -2.5, 0) if dl else g.header
            print(f"  ソケット{name} e={e:.2f}: 降りる d", ok or "なし", " 筒の窓とヘッダは", "当たる" if (w ^ head).volume() > 2e-2 else "入る")
    print("違う差し方が止まるか: 面ごとの印刷の痩せ e。どれも輪の上面（入口の手前）で当たれば合格")
    for e in (0, -0.1, -0.2, -0.3, -0.4):
        size(e); f = flat(ring2(g.slot)) ; z = float(K["RING_H"] + K["SKIRT"] - 0.1)
        print(f"  e={e:+.2f}: 止まらない差し方", [n for n, m in g.cases() if (m.translate((0, 0, z)) ^ f).volume() < 2e-2] or "なし")
    size()
if __name__ == "__main__":
    g = Rig(*sys.argv[1:4]); touch = g.pin + g.sock
    if "tol" in sys.argv: tolerance(g, touch); sys.exit()
    print(f"部品の 3D: カードの下のピンの先 {g.pin:.2f}、樹脂の高さ {g.res:.2f}、ソケットの高さ {g.sock:.2f}、ピンが入口に届く板の間隔 {touch:.2f} mm")
    s, r = flat(skirt2(g.c)), flat(ring2(g.c))
    for n, a, b in (("基板とヘッダ", g.board, g.header), ("基板と筒", g.board, s), ("ヘッダと筒", g.header, s), ("ソケットと輪", g.socket, r)): print(f"{n}の重なり {(a ^ b).volume():.2f} mm3")
    print(f"正しい向き: {g.seat():.2f} mm まで降りて、樹脂とソケットで止まる")
    f = g.fix()
    for n, m in g.cases():
        z = g.drop(m, f, 19.6, touch - 1); print(f"{n}: " + ("止まらない" if z is None else f"{z:.2f} mm で止まる（入口まで {z - touch:+.2f}）"))
