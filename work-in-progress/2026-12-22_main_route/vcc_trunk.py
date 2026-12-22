"""T2: VCC の幹線を、信号の自動配線より先に引く（F.Cu、幅 W、固定）。
入口（左 J22.1、右 J21.1・J21.3）から各 VCC 端子へ、近い順に既存の幹線へつなぐ（格子の最短路→見通しで間引き）。
使い方: CCP_REV=T2 python vcc_trunk.py L|R [幅 mm]
入力 main_<side>_<REV>.kicad_pcb、出力 main_<side>_<REV>_vcc.kicad_pcb（元は触らない）"""
import os, sys, math, heapq, pcbnew
REV = os.environ.get("CCP_REV", "T2")
side = sys.argv[1]
W = float(sys.argv[2]) if len(sys.argv) > 2 else 2.0
ALPHA = float(sys.argv[3]) if len(sys.argv) > 3 else 0.3
HW = W / 2
CLR = 0.25          # 規則は 0.2。少し余らせる
G = 0.4             # 格子の間隔
MARG = G * 0.75     # 格子の中心から線までのずれの分
EDGE = 0.4
here = os.path.dirname(os.path.abspath(__file__))
b = pcbnew.LoadBoard(os.path.join(here, f"main_{side}_{REV}.kicad_pcb"))
mm = pcbnew.ToMM
bb = b.GetBoardEdgesBoundingBox()
X0, Y0, X1, Y1 = mm(bb.GetLeft()), mm(bb.GetTop()), mm(bb.GetRight()), mm(bb.GetBottom())
NX, NY = int((X1 - X0) / G) + 1, int((Y1 - Y0) / G) + 1
vcc = b.FindNet("VCC")

# 障害物: 他のネットの端子（外接の長方形）、支柱の座の禁止範囲（円）
rects, circles = [], []
targets = []
for fp in b.GetFootprints():
    for p in fp.Pads():
        if p.GetNetname() == "VCC":
            targets.append((fp.GetReference(), p.GetNumber(), mm(p.GetPosition().x), mm(p.GetPosition().y)))
            continue
        pb = p.GetBoundingBox()
        rects.append((mm(pb.GetLeft()), mm(pb.GetTop()), mm(pb.GetRight()), mm(pb.GetBottom())))
for z in b.Zones():
    if z.GetIsRuleArea() and z.GetDoNotAllowTracks():
        zb = z.GetBoundingBox()
        cx, cy = mm(zb.GetCenter().x), mm(zb.GetCenter().y)
        circles.append((cx, cy, mm(zb.GetWidth()) / 2))

blocked = bytearray(NX * NY)
def mark_rect(x1, y1, x2, y2, infl):
    i0, i1 = max(0, int((x1 - infl - X0) / G)), min(NX - 1, int((x2 + infl - X0) / G) + 1)
    j0, j1 = max(0, int((y1 - infl - Y0) / G)), min(NY - 1, int((y2 + infl - Y0) / G) + 1)
    for j in range(j0, j1 + 1):
        y = Y0 + j * G
        dy = max(y1 - y, 0, y - y2)
        for i in range(i0, i1 + 1):
            x = X0 + i * G
            dx = max(x1 - x, 0, x - x2)
            if dx * dx + dy * dy < infl * infl:
                blocked[j * NX + i] = 1
def mark_circle(cx, cy, r):
    mark_rect(cx, cy, cx, cy, r)
INF = HW + CLR + MARG
for (x1, y1, x2, y2) in rects:
    mark_rect(x1, y1, x2, y2, INF)
for (cx, cy, r) in circles:
    mark_circle(cx, cy, r + HW + 0.05 + MARG)
ed = HW + EDGE + MARG
for j in range(NY):
    y = Y0 + j * G
    for i in range(NX):
        x = X0 + i * G
        if x - X0 < ed or X1 - x < ed or y - Y0 < ed or Y1 - y < ed:
            blocked[j * NX + i] = 1

def cell(x, y):
    return (int(round((x - X0) / G)), int(round((y - Y0) / G)))
def pt(c):
    return (X0 + c[0] * G, Y0 + c[1] * G)
def free(c):
    return 0 <= c[0] < NX and 0 <= c[1] < NY and not blocked[c[1] * NX + c[0]]

def los(a, b_):
    (xa, ya), (xb, yb) = pt(a), pt(b_)
    L = math.hypot(xb - xa, yb - ya)
    n = max(1, int(L / (G * 0.25)))
    for k in range(n + 1):
        t = k / n
        if not free(cell(xa + (xb - xa) * t, ya + (yb - ya) * t)):
            return False
    return True

tree = {}   # 格子の点 → 入口から幹線に沿った長さ（格子の単位）
def route(start):
    """幹線の木から start（格子の点）まで、「入口からの長さ」が最小になる道。
    木の全部の点を、入口からの長さを初期値にして同時に出発させる（入口の近くで枝分かれしやすくなる）"""
    if start in tree:
        return [start]
    # ALPHA: 入口からの長さの重み。1 = 各端子が入口から最短（星形、線が増える）、0 = 近い所へつなぐ（数珠つなぎ）
    dist = {c: d * ALPHA for c, d in tree.items()}; prev = {}
    q = [(d, c) for c, d in dist.items()]
    heapq.heapify(q)
    nb = [(1, 0, 1), (-1, 0, 1), (0, 1, 1), (0, -1, 1), (1, 1, 1.4142), (1, -1, 1.4142), (-1, 1, 1.4142), (-1, -1, 1.4142)]
    while q:
        d, u = heapq.heappop(q)
        if d > dist[u]:
            continue
        if u == start:
            path = [u]
            while path[-1] in prev:
                path.append(prev[path[-1]])
            return path[::-1]  # tree 側 → start 側
        for dx, dy, w in nb:
            v = (u[0] + dx, u[1] + dy)
            if v in tree or not free(v):
                continue
            nd = d + w
            if nd < dist.get(v, 1e18):
                dist[v] = nd; prev[v] = u; heapq.heappush(q, (nd, v))
    return None

def unblock_around(x, y, r):
    """同じネットの端子の周り（端子の銅の内側）は通れるようにする"""
    c = cell(x, y); k = int(r / G) + 1
    for j in range(c[1] - k, c[1] + k + 1):
        for i in range(c[0] - k, c[0] + k + 1):
            px, py = pt((i, j))
            if 0 <= i < NX and 0 <= j < NY and (px - x) ** 2 + (py - y) ** 2 <= r * r:
                blocked[j * NX + i] = 0

def seg_clear(x1, y1, x2, y2):
    """線（幅 W）が他のネットの端子・座・板の端から CLR 以上離れているか（格子を使わず形で調べる）"""
    L = math.hypot(x2 - x1, y2 - y1); n = max(1, int(L / 0.1))
    for k in range(n + 1):
        x = x1 + (x2 - x1) * k / n; y = y1 + (y2 - y1) * k / n
        if x - X0 < HW + EDGE or X1 - x < HW + EDGE or y - Y0 < HW + EDGE or Y1 - y < HW + EDGE:
            return False
        for (a1, b1, a2, b2) in rects:
            dx = max(a1 - x, 0, x - a2); dy = max(b1 - y, 0, y - b2)
            if dx * dx + dy * dy < (HW + CLR) ** 2:
                return False
        for (cx, cy, r) in circles:
            if math.hypot(x - cx, y - cy) < r + HW + 0.05:
                return False
    return True

STUB = 3.0
stubs = {}
def make_stub(x, y):
    """端子から真っすぐ出る短い線。列の間を抜けられない端子（J21.3、J10.72 など）のため"""
    for dx, dy in ((0, -1), (0, 1), (-1, 0), (1, 0)):
        for s in (STUB, STUB + 1.0, STUB + 2.0):
            ex, ey = x + dx * s, y + dy * s
            # 端子の銅の外から先だけ調べる（端子の上は同じネット）
            if seg_clear(x + dx * 0.9, y + dy * 0.9, ex, ey) and free(cell(ex, ey)):
                n = int(s / (G * 0.5)) + 1
                for k in range(n + 1):
                    c = cell(x + dx * s * k / n, y + dy * s * k / n)
                    if 0 <= c[0] < NX and 0 <= c[1] < NY:
                        blocked[c[1] * NX + c[0]] = 0
                return (ex, ey)
    return None

src_refs = {"L": [os.environ.get("CCP_L_SRC", "J22")], "R": ["J21"]}[side]
for (ref, num, x, y) in targets:
    unblock_around(x, y, 0.6)
srcs = [t for t in targets if t[0] in src_refs]
s0 = srcs[0]
tree[cell(s0[2], s0[3])] = 0.0
order = sorted((t for t in targets if t is not s0), key=lambda t: math.hypot(t[2] - s0[2], t[3] - s0[3]))
segs = []   # (x1, y1, x2, y2)
fail = []
for (ref, num, x, y) in order:
    c = cell(x, y)
    path = route(c)
    if path is None:
        st = make_stub(x, y)
        if st is not None:
            segs.append((x, y, *st))
            c = cell(*st)
            path = route(c)
            if path is not None:
                stubs[f"{ref}.{num}"] = st
            else:
                segs.pop()
    if path is None:
        fail.append(f"{ref}.{num}")
        continue
    # 見通しで間引く
    keep = [path[0]]; i = 0
    while i < len(path) - 1:
        j = len(path) - 1
        while j > i + 1 and not los(path[i], path[j]):
            j -= 1
        keep.append(path[j]); i = j
    acc = tree.get(path[0], 0.0)
    # 枝の付け根: 既存の線の途中なら、その線を付け根で分け、枝をその点から始める
    # （Freerouting は線の途中の T 字をつながりと見ないので、端どうしでつなぐ）
    sx, sy = pt(keep[0])
    root = None
    if segs:
        best = None
        for i_s, (x1, y1, x2, y2) in enumerate(segs):
            dx, dy = x2 - x1, y2 - y1; L2 = dx * dx + dy * dy
            u = 0.0 if L2 < 1e-9 else max(0.0, min(1.0, ((sx - x1) * dx + (sy - y1) * dy) / L2))
            qx, qy = x1 + u * dx, y1 + u * dy
            d = math.hypot(sx - qx, sy - qy)
            if best is None or d < best[0]:
                best = (d, i_s, u, qx, qy, math.sqrt(L2))
        d, i_s, u, qx, qy, Ls = best
        if d < HW:
            x1, y1, x2, y2 = segs[i_s]
            if u * Ls <= 0.05:
                root = (x1, y1)
            elif (1 - u) * Ls <= 0.05:
                root = (x2, y2)
            else:
                qx, qy = round(qx, 4), round(qy, 4)
                segs[i_s:i_s + 1] = [(x1, y1, qx, qy), (qx, qy, x2, y2)]
                root = (qx, qy)
    first = True
    for a, c2 in zip(keep, keep[1:]):
        if first and root is not None:
            segs.append((*root, *pt(c2)))
        else:
            segs.append((*pt(a), *pt(c2)))
        first = False
        # 幹線の木は「引いた線の上の格子点」にする（間引いた後の線から外れた点に枝が付かないように）
        (xa, ya), (xb, yb) = pt(a), pt(c2)
        Lseg = math.hypot(xb - xa, yb - ya) / G
        n = max(1, int(Lseg * 2))
        for k in range(n + 1):
            cc = cell(xa + (xb - xa) * k / n, ya + (yb - ya) * k / n)
            if cc not in tree:
                tree[cc] = acc + Lseg * k / n
        acc += Lseg
    # 端子の中心（または真っすぐ出した線の先）へ、格子の点とのずれを埋める
    end = stubs.get(f"{ref}.{num}", (x, y))
    if len(keep) == 1 and root is not None:
        segs.append((*root, *end))   # 端子が幹線のすぐ脇: 付け根から直接
    else:
        segs.append((*pt(c), *end))

def split_tees(segs):
    """枝の付け根（他の線の途中）で線を分け、端どうしでつながるようにする（Freerouting は線の途中の T 字をつながりと見ない）"""
    segs = [s for s in segs if math.hypot(s[2] - s[0], s[3] - s[1]) > 1e-6]
    changed = True
    while changed:
        changed = False
        ends = [(s[0], s[1]) for s in segs] + [(s[2], s[3]) for s in segs]
        for i, (x1, y1, x2, y2) in enumerate(segs):
            dx, dy = x2 - x1, y2 - y1; L2 = dx * dx + dy * dy
            if L2 < 1e-6:
                continue
            for (px, py) in ends:
                u = ((px - x1) * dx + (py - y1) * dy) / L2
                if u * math.sqrt(L2) <= 0.01 or (1 - u) * math.sqrt(L2) <= 0.01:
                    continue
                qx, qy = x1 + u * dx, y1 + u * dy
                d = math.hypot(px - qx, py - qy)
                if d < HW * 0.99:
                    qx, qy = round(qx, 4), round(qy, 4)
                    segs[i:i + 1] = [(x1, y1, qx, qy), (qx, qy, x2, y2)]
                    if d > 1e-4:
                        segs.append((qx, qy, px, py))
                    changed = True
                    break
            if changed:
                break
    return segs

nseg0 = len(segs)
for (x1, y1, x2, y2) in segs:
    if abs(x1 - x2) < 1e-6 and abs(y1 - y2) < 1e-6:
        continue
    t = pcbnew.PCB_TRACK(b)
    t.SetStart(pcbnew.VECTOR2I(pcbnew.FromMM(x1), pcbnew.FromMM(y1)))
    t.SetEnd(pcbnew.VECTOR2I(pcbnew.FromMM(x2), pcbnew.FromMM(y2)))
    t.SetWidth(pcbnew.FromMM(W)); t.SetLayer(pcbnew.F_Cu); t.SetNet(vcc); t.SetLocked(True)
    b.Add(t)
L = sum(math.hypot(x2 - x1, y2 - y1) for (x1, y1, x2, y2) in segs)
out = os.path.join(here, f"main_{side}_{REV}_vcc.kicad_pcb")
pcbnew.SaveBoard(out, b)
bad = [s for s in segs if not seg_clear(*s) and math.hypot(s[2] - s[0], s[3] - s[1]) > 2.0]
print(f"{side}: VCC 端子 {len(targets)}、線 {len(segs)} 本、長さ {L:.1f} mm、幅 {W} mm、真っすぐ出した端子 {sorted(stubs)}、"
      f"つなげなかった端子 {fail}、形の確かめで近すぎる長い線 {len(bad)} -> {os.path.basename(out)}")
