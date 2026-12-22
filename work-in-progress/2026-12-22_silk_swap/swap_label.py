"""基板の IC 型番と版の行を差し替え、印字の位置を直す（KiCad 10 の python.exe で動かす）。

python.exe swap_label.py <元.kicad_pcb> <先.kicad_pcb> --ic U2=MC74F157AN --ic U3=... --rev "P3 2026-12-21" "P4 2026-12-22" --shift U2=0.65,0

型番と版の行は塗りつぶし図形（../2026-12-21_pcb_p0/silk_text.py）なので、KiCad の文字検索では見つからない。
元の文字列を同じ書体・大きさで作り直し、図形が全部そろう場所を探して消し、新しい文字列を同じ基準点に置く。
銅・穴・外形・レジストには触らない。1 つでも見つからない、または新しい印字がほかの物に近いときは書かずに止まる。
--shift は新しい型番の位置を右・下へずらす量（mm）。文字がビアの穴に掛かるときに使う。先のファイルがすでにあるときも止まる。
--label R7,R6,R5=0.35,0.75 は LED の信号名を、--mark C2=0.35,0 は部品番号を、中身を変えずにずらす。
silk_text.py と silk_glyphs.json のある場所は環境変数 CCP_SILK_TOOLS で渡す（既定は hw/.temp/pcb-proto）。
"""
import argparse
import os
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.environ.get("CCP_SILK_TOOLS", os.path.join(HERE, "..", "..", "hw", ".temp", "pcb-proto"))
sys.path.insert(0, TOOLS)
import silk_text  # noqa: E402

MM, TO = pcbnew.FromMM, pcbnew.ToMM
TOL = MM(0.002)      # 図形の座標を比べるときの許容（丸めの分）
HOLE_GAP = 0.15      # 新しい型番と、ビアの穴の縁の間（mm）。これより近い数を出す
GAP = 0.15           # 新しい印字と、ほかのシルク・レジストの開口・穴・外形線の間（mm）
IC_PX = 0.20         # D83: 型番は 0.20 mm/px
REV_PX = 0.15        # D83: 版の行は 0.15 mm/px


def outline(shape):
    o = shape.GetPolyShape().Outline(0)
    return [(o.CPoint(i).x, o.CPoint(i).y) for i in range(o.PointCount())]


def corner(shape):
    b = shape.GetBoundingBox()
    return b.GetLeft(), b.GetTop(), b.GetWidth(), b.GetHeight(), len(outline(shape))


def render(board, text, x, y, mmpx, font, align="left"):
    """文字列を置き、足した図形の一覧を返す。"""
    before = {d.m_Uuid.AsString() for d in board.GetDrawings()}
    silk_text.add(board, text, x, y, mmpx, align=align, font=font)
    return [d for d in board.GetDrawings() if d.m_Uuid.AsString() not in before]


def silk_polys(board):
    return [d for d in board.GetDrawings()
            if d.GetClass() == "PCB_SHAPE" and d.GetShape() == pcbnew.SHAPE_T_POLY and d.GetLayer() == pcbnew.F_SilkS]


def find(board, text, mmpx, font, near=None):
    """text の図形が全部そろう場所を探す。戻り値は（枠の左上 mm, 図形の一覧）。1 か所でなければ止まる。"""
    have = silk_polys(board)
    probe = render(board, text, 0.0, 0.0, mmpx, font)
    shapes = [corner(p) for p in probe]
    for p in probe:
        board.Delete(p)
    index = {}
    for h in have:
        c = corner(h)
        index.setdefault(c[4], []).append((c, h))
    first = shapes[0]
    hits = []
    for c, _ in index.get(first[4], []):
        if abs(c[2] - first[2]) > TOL or abs(c[3] - first[3]) > TOL:
            continue
        dx, dy = c[0] - first[0], c[1] - first[1]
        found = []
        for s in shapes:
            m = [h for d, h in index.get(s[4], []) if abs(d[0] - s[0] - dx) <= TOL and abs(d[1] - s[1] - dy) <= TOL
                 and abs(d[2] - s[2]) <= TOL and abs(d[3] - s[3]) <= TOL]
            if len(m) != 1:
                break
            found += m
        else:
            x, y = round(TO(dx), 4), round(TO(dy), 4)     # 丸めて、変わらない文字の座標が 1 nm ずれるのを防ぐ
            if near is None or near(x, y):
                hits.append((x, y, found))
    if len(hits) != 1:
        raise SystemExit(f"「{text}」が {len(hits)} か所で見つかった。1 か所のときだけ差し替える")
    return hits[0]


def obstacles(board, skip):
    """新しい印字が近づいてはいけない物。"""
    out = []
    for d in board.GetDrawings():
        if d.m_Uuid.AsString() in skip:
            continue
        if d.GetLayer() in (pcbnew.F_SilkS, pcbnew.Edge_Cuts):
            layer = d.GetLayer()
            if layer == pcbnew.Edge_Cuts and d.GetShape() == pcbnew.SHAPE_T_RECT:
                continue        # 外形は長方形。内側にあるかは別に見る
            out.append((d.GetClass(), d.GetEffectiveShape(layer)))
    for fp in board.GetFootprints():
        for g in list(fp.GraphicalItems()) + [fp.Reference(), fp.Value()]:
            if g.m_Uuid.AsString() in skip:
                continue
            if g.GetLayer() == pcbnew.F_SilkS and (not hasattr(g, "IsVisible") or g.IsVisible()):
                out.append((f"{fp.GetReference()} {g.GetClass()}", g.GetEffectiveShape(pcbnew.F_SilkS)))
        for p in fp.Pads():
            out.append((f"{fp.GetReference()}.{p.GetNumber()}", p.GetEffectiveShape(pcbnew.F_Cu)))
    return out


def on_vias(board, shapes):
    """印字がビアの穴に掛かる、または HOLE_GAP より近い数と、穴の縁までの最小の間隔（mm、2 mm まで）。
    ビアはレジストで覆ってあるので止めず、数だけ出す（目視で読めるかを見る）。"""
    n, best = 0, MM(2)
    for t in board.GetTracks():
        if t.Type() != pcbnew.PCB_VIA_T:
            continue
        hole = pcbnew.SHAPE_CIRCLE(t.GetPosition(), t.GetDrillValue() // 2)
        near = [d for d in (gap(s.GetEffectiveShape(pcbnew.F_SilkS), hole) for s in shapes) if d < MM(2)]
        if near:
            best = min(best, min(near))
            n += min(near) < MM(HOLE_GAP)
    return n, TO(best)


def gap(a, b):
    """2 つの図形の間隔（nm）。2 mm より遠ければ 2 mm とする。"""
    lo, hi = 0, MM(2)
    if not a.Collide(b, hi):
        return hi
    if a.Collide(b, 0):
        return 0
    while hi - lo > 1000:
        mid = (lo + hi) // 2
        lo, hi = (lo, mid) if a.Collide(b, mid) else (mid, hi)
    return hi


def check(board, new, skip):
    box = board.GetBoardEdgesBoundingBox()
    obs = obstacles(board, skip)
    bad = set()
    for s in new:
        b = s.GetBoundingBox()
        if (b.GetLeft() - box.GetLeft() < MM(0.5) or box.GetRight() - b.GetRight() < MM(0.5)
                or b.GetTop() - box.GetTop() < MM(0.5) or box.GetBottom() - b.GetBottom() < MM(0.5)):
            bad.add("外形まで 0.5 mm 未満")
        eff = s.GetEffectiveShape(pcbnew.F_SilkS)
        for name, o in obs:
            if eff.Collide(o, MM(GAP)):
                bad.add(name)
    return sorted(bad)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("src")
    ap.add_argument("dst")
    ap.add_argument("--ic", action="append", default=[], metavar="U2=型番")
    ap.add_argument("--shift", action="append", default=[], metavar="U2=右,下", help="型番の位置をずらす量（mm）")
    ap.add_argument("--label", action="append", default=[], metavar="R7,R6=右,下", help="LED の信号名をまとめてずらす量（mm）")
    ap.add_argument("--mark", action="append", default=[], metavar="C2=右,下", help="部品番号をずらす量（mm）")
    ap.add_argument("--rev", nargs=2, metavar=("前", "後"), help='版の行の「J1 rev A/PCB 」より後ろ')
    a = ap.parse_args()
    if os.path.abspath(a.src) == os.path.abspath(a.dst):
        raise SystemExit("元と先を分ける")
    if os.path.exists(a.dst):
        raise SystemExit(f"先のファイルがすでにある。上書きしない: {a.dst}")
    shift = {k: tuple(float(v) for v in s.split(",")) for k, s in (i.split("=", 1) for i in a.shift)}
    if set(shift) - {i.split("=", 1)[0] for i in a.ic}:
        raise SystemExit("--shift の部品は --ic にも書く（型番を変えないときは今の型番）")
    board = pcbnew.LoadBoard(a.src)
    errors = []
    for item in a.ic:
        ref, name = item.split("=", 1)
        fp = board.FindFootprintByReference(ref)
        old = fp.GetValue()
        fb = fp.GetBoundingBox(False)
        inside = lambda x, y: TO(fb.GetLeft()) - 3 < x < TO(fb.GetRight()) + 3 and TO(fb.GetBottom()) - 3 < y < TO(fb.GetBottom()) + 3
        x, y, shapes = find(board, old, IC_PX, "denki", inside)
        w0 = silk_text.width_px(old) * IC_PX
        w1 = silk_text.width_px(name) * IC_PX
        dx, dy = shift.get(ref, (0.0, 0.0))
        v0 = on_vias(board, shapes)
        for s in shapes:
            board.Delete(s)
        new = render(board, name, round(x + w0 / 2 + dx, 4), round(y + dy, 4), IC_PX, "denki", "center")
        # io は U 番号を型番の左に右寄せで置いてある。型番の幅が変わったら同じ間隔だけ寄せる
        moved = []
        r = fp.Reference()
        ry = TO(r.GetPosition().y)
        if y < ry < y + 2.4 and r.GetHorizJustify() == pcbnew.GR_TEXT_H_ALIGN_RIGHT and TO(r.GetPosition().x) < x:
            p = r.GetPosition()
            r.SetPosition(pcbnew.VECTOR2I(p.x + MM((w0 - w1) / 2 + dx), p.y + MM(dy)))
            moved = [r]
        fp.SetValue(name)
        near = check(board, new, {s.m_Uuid.AsString() for s in new})
        near += check(board, moved, {s.m_Uuid.AsString() for s in moved})       # 寄せた U 番号も同じ間隔で見る
        v1 = on_vias(board, new)
        print(f"{ref} {old} -> {name} 幅 {w0:.1f} -> {w1:.1f} mm 左上 ({x + (w0 - w1) / 2 + dx:.2f}, {y + dy:.2f}) "
              f"ビアの穴に近い数 {v0[0]} -> {v1[0]}（最小の間隔 {v0[1]:.3f} -> {v1[1]:.3f} mm）"
              f"{' U 番号も寄せた' if moved else ''} {'OK' if not near else 'NG ' + ' / '.join(near)}")
        errors += near
    for item in a.label + a.mark:
        names, by = item.split("=", 1)
        dx, dy = (float(v) for v in by.split(","))
        if item in a.mark:
            groups = {n: [board.FindFootprintByReference(n).Reference()] for n in names.split(",")}
        else:
            groups = {n: find(board, n, IC_PX, "dotg")[2] for n in names.split(",")}
        v0 = {n: on_vias(board, g) for n, g in groups.items()}
        for g in groups.values():
            for s in g:
                s.Move(pcbnew.VECTOR2I(MM(dx), MM(dy)))
        near = {b for g in groups.values() for b in check(board, g, {s.m_Uuid.AsString() for s in g})}
        v1 = {n: on_vias(board, g) for n, g in groups.items()}
        for n in groups:
            if v0[n][0] or v1[n][0]:
                print(f"{n} ビアの穴に近い数 {v0[n][0]} -> {v1[n][0]}（最小の間隔 {v0[n][1]:.3f} -> {v1[n][1]:.3f} mm）")
        print(f"{names} を右へ {dx}・下へ {dy} mm ずらした {'OK' if not near else 'NG ' + ' / '.join(sorted(near))}")
        errors += sorted(near)
    if a.rev:
        old, name = ("J1 rev A/PCB " + r for r in a.rev)
        x, y, shapes = find(board, old, REV_PX, "dotg")
        # カードの版の行は左寄せ、io は右寄せ。基板の右半分から始まる行は右端をそろえる
        box = board.GetBoardEdgesBoundingBox()
        right = x > TO(box.Centre().x)
        w0 = silk_text.width_px(old, "dotg") * REV_PX
        for s in shapes:
            board.Delete(s)
        new = render(board, name, round(x + w0, 4) if right else x, y, REV_PX, "dotg", "right" if right else "left")
        near = check(board, new, {s.m_Uuid.AsString() for s in new})
        print(f"版の行 {old} -> {name} 位置 ({x:.2f}, {y:.2f}) {'OK' if not near else 'NG ' + ' / '.join(near)}")
        errors += near
    if errors:
        raise SystemExit("印字がほかの物に近い。書き出さない")
    pcbnew.SaveBoard(a.dst, board)
    print("書き出し", a.dst)


if __name__ == "__main__":
    main()
