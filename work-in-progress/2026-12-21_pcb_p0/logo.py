"""メーカーロゴ（LustrousTechnica Instrument）を表のシルクの空きに置く（KiCad の python.exe で読み込む）。
輪郭は hw/cards/main/silk/LustrousTechnica-Instrument.svg（所有者が採用した整形済みの 12 輪郭）をそのまま縮めて使う。
  python.exe logo.py probe <routed.kicad_pcb>   入る最大の高さ（mm）を出すだけ
  final_board.py から place(board, height) を呼ぶ
空きの探し方: 0.25 mm の升目に、基板端 1.5 mm、部品の外形と部品番号、支柱の禁止範囲、表のシルクの図形と文字、ビアを塗り、
ロゴの枠（縦横比 18.25 : 20.25）に余白を付けた長方形が入る場所を探す。配線の上は可（レジストの上に刷る）。"""
import os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
SVG = os.path.normpath(os.path.join(HERE, "..", "..", "cards", "main", "silk", "LustrousTechnica-Instrument.svg"))
VB_W, VB_H = 657.0, 729.0   # viewBox。原寸は 18.25 x 20.25 mm（1 単位 = 1/36 mm）
CELL = 0.25
CLEAR = 0.75                # ロゴの枠のまわりに最低限あける幅（mm）

def paths(svg=SVG):
    """SVG の path を折れ線にする。戻り値は [[(x, y), ...], ...]（viewBox の単位）。"""
    s = open(svg, encoding="utf-8").read()
    out = []
    for d in re.findall(r'<path[^>]*\sd="([^"]+)"', s):
        tok = re.findall(r"[MCQLHVZ]|-?\d+(?:\.\d+)?", d)
        i, cur, pts, cmd = 0, (0.0, 0.0), [], None
        def num():
            nonlocal i
            v = float(tok[i]); i += 1; return v
        while i < len(tok):
            if tok[i].isalpha():
                cmd = tok[i]; i += 1
                if cmd == "Z":
                    out.append(pts); pts = []
                    continue
            if cmd == "M":
                cur = (num(), num()); pts = [cur]; cmd = "L"
            elif cmd == "L":
                cur = (num(), num()); pts.append(cur)
            elif cmd == "H":
                cur = (num(), cur[1]); pts.append(cur)
            elif cmd == "V":
                cur = (cur[0], num()); pts.append(cur)
            elif cmd == "C":
                p1 = (num(), num()); p2 = (num(), num()); p3 = (num(), num())
                for k in range(1, 17):
                    t = k / 16.0; u = 1 - t
                    pts.append((u**3 * cur[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t**3 * p3[0],
                                u**3 * cur[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t**3 * p3[1]))
                cur = p3
            elif cmd == "Q":
                p1 = (num(), num()); p2 = (num(), num())
                for k in range(1, 13):
                    t = k / 12.0; u = 1 - t
                    pts.append((u * u * cur[0] + 2 * u * t * p1[0] + t * t * p2[0], u * u * cur[1] + 2 * u * t * p1[1] + t * t * p2[1]))
                cur = p2
            else:
                raise SystemExit(f"logo: 知らない命令 {cmd}")
        if pts: out.append(pts)
    return out

def _occupancy(board):
    import pcbnew
    bb = board.GetBoardEdgesBoundingBox()
    L, T = pcbnew.ToMM(bb.GetLeft()), pcbnew.ToMM(bb.GetTop())
    W, H = pcbnew.ToMM(bb.GetWidth()), pcbnew.ToMM(bb.GetHeight())
    nx, ny = int(round(W / CELL)), int(round(H / CELL))
    occ = [bytearray(nx) for _ in range(ny)]
    def fill(l, t, r, b):
        x0 = max(0, int((l - L) / CELL)); x1 = min(nx, int((r - L) / CELL) + 1)
        y0 = max(0, int((t - T) / CELL)); y1 = min(ny, int((b - T) / CELL) + 1)
        for y in range(y0, y1):
            occ[y][x0:x1] = b"\x01" * max(0, x1 - x0)
    def box(b, grow=0.0):
        fill(pcbnew.ToMM(b.GetLeft()) - grow, pcbnew.ToMM(b.GetTop()) - grow, pcbnew.ToMM(b.GetRight()) + grow, pcbnew.ToMM(b.GetBottom()) + grow)
    m = 1.5
    fill(L, T, L + m, T + H); fill(L + W - m, T, L + W, T + H); fill(L, T, L + W, T + m); fill(L, T + H - m, L + W, T + H)
    for fp in board.GetFootprints():
        cy = fp.GetCourtyard(pcbnew.F_CrtYd)
        box(cy.BBox() if cy.OutlineCount() else fp.GetBoundingBox(False), 0.2)
        for pad in fp.Pads(): box(pad.GetBoundingBox(), 0.3)
        if fp.Reference().IsVisible(): box(fp.Reference().GetBoundingBox(), 0.2)
    for z in board.Zones():
        if z.GetIsRuleArea(): box(z.GetBoundingBox(), 0.0)
    for d in board.GetDrawings():
        # Cmts.User の図形は「上に別の基板が重なる範囲」の印（io の reg8_574）。そこにも置かない
        if d.GetLayer() in (pcbnew.F_SilkS, pcbnew.Cmts_User): box(d.GetBoundingBox(), 0.1)
    for t in board.GetTracks():
        if t.GetClass() == "PCB_VIA":
            p = t.GetPosition(); r = pcbnew.ToMM(t.GetWidth(pcbnew.F_Cu)) / 2 + 0.25
            fill(pcbnew.ToMM(p.x) - r, pcbnew.ToMM(p.y) - r, pcbnew.ToMM(p.x) + r, pcbnew.ToMM(p.y) + r)
    return occ, L, T, nx, ny

def _slots(occ, nx, ny):
    # 積分画像で長方形の空きを O(1) で調べる
    S = [[0] * (nx + 1) for _ in range(ny + 1)]
    for y in range(ny):
        row, Sy, Sy1, acc = occ[y], S[y], S[y + 1], 0
        for x in range(nx):
            acc += row[x]; Sy1[x + 1] = Sy[x + 1] + acc
    def free(x0, y0, w, h):
        return S[y0 + h][x0 + w] - S[y0][x0 + w] - S[y0 + h][x0] + S[y0][x0] == 0
    return free

def find(board, height=None, hmax=14.0, hmin=5.0):
    """戻り値 (高さ, 枠の左上 x, y, 余白)。height を与えるとその高さで、余白が最も広い場所を返す。"""
    occ, L, T, nx, ny = _occupancy(board)
    free = _slots(occ, nx, ny)
    def search(h, clear):
        w = h * VB_W / VB_H
        cw = int(round((w + 2 * clear) / CELL + 0.499)); ch = int(round((h + 2 * clear) / CELL + 0.499))
        best = None
        for y0 in range(0, ny - ch + 1):
            for x0 in range(0, nx - cw + 1):
                if free(x0, y0, cw, ch):
                    return (L + x0 * CELL + (cw * CELL - w) / 2, T + y0 * CELL + (ch * CELL - h) / 2)
        return best
    if height is None:
        h = hmax
        while h >= hmin - 1e-9:
            if search(h, CLEAR): break
            h -= 0.25
        else:
            return None
        height = h
    clear, pos = 4.0, None
    while clear >= CLEAR - 1e-9:
        pos = search(height, clear)
        if pos: break
        clear -= 0.25
    if not pos: return None
    return height, pos[0], pos[1], clear

def place(board, height=None):
    import pcbnew
    r = find(board, height)
    if r is None:
        raise SystemExit("logo: 入る場所が無い")
    h, x, y, clear = r
    k = h / VB_H
    for pts in paths():
        ps = pcbnew.SHAPE_POLY_SET(); ps.NewOutline()
        for px, py in pts:
            ps.Append(pcbnew.FromMM(x + px * k), pcbnew.FromMM(y + py * k))
        sh = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_POLY)
        sh.SetLayer(pcbnew.F_SilkS); sh.SetPolyShape(ps); sh.SetFilled(True); sh.SetWidth(0)
        board.Add(sh)
    bb = board.GetBoardEdgesBoundingBox()
    print(f"logo {h:.2f} mm high at ({x - pcbnew.ToMM(bb.GetLeft()):.2f}, {y - pcbnew.ToMM(bb.GetTop()):.2f}) clear {clear:.2f}")
    return h

if __name__ == "__main__":
    import pcbnew
    if sys.argv[1] == "probe":
        b = pcbnew.LoadBoard(sys.argv[2])
        r = find(b)
        print(os.path.basename(sys.argv[2]), "max", None if r is None else f"{r[0]:.2f} mm at ({r[1]:.2f}, {r[2]:.2f}) clear {r[3]:.2f}")
