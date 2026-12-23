"""制御側のカード（pc・clk・ctrl・pmem）を、母板の割り当て（外形・J1・支柱の穴）に合わせて置く。審査前の試し。製造に使わない。

KiCad の python.exe place_card.py <build_board.py のフォルダ> <作業フォルダ> <カード名> <割り当て名> [乱数の種] [試す回数]
  <作業フォルダ>/<カード名>/<カード名>.xml（kicadxml）を読み、同じ所へ .kicad_pcb と .dsn を書く。
  割り当ては ../2026-12-22_main_route/mech_j1_holes.csv の plan2kai（母板 T5d が使う行）。J1 と支柱を動かさないので、母板は変えずに済む。
置き方: IC は横向きのまま行に並べ、左にパスコンを付ける。どの行のどこに置くかは、配線の長さの見積もり（各信号の囲みの縦＋横）が
縮む入れ替えを焼きなましで探す。
"""
import csv, math, os, random, sys
import numpy as np
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, sys.argv[1])
import build_board as bb
import silk_text

MM, ORG = pcbnew.FromMM, bb.ORG
HOLE, J1_DRILL, J1_LAND = 3.4, 1.30, 1.80   # 条件つきで採用（2026-12-23、order_check/README「採用の条件の照合」）。変わったらここを直して置き直す
MARGIN, LANE, REF = 2.6, 3.2, 1.5           # 左右の余白、IC の下の型番の帯、小物の上の部品番号の帯
GAP, GAP_SMALL = 0.8, 1.0                   # 隣との最小のすき間（外形の線どうし）
NEAR = {"CX1": 8, "CX2": 8, "TURN_RC": 8, "FREQ": 4, "RANGE": 4, "~bulk": 15,   # 短くしたい信号の重み
        "OPEN_CX": 8, "OPEN_RC": 8, "SHUT_CX": 8, "SHUT_RC": 8}
EXTRA = {"clk": {"C10": "U1"}, "pmem": {"C16": "U10"}}   # 2 個目のパスコン（各 DESIGN.md: 発振部の電源、VCC_SRAM の出口）
FIX = {"pc": {"C4": (14.0, 37.5)}}           # 行に入れず、決めた所に置く部品（基板の左上から 1 番の足まで）。pc は IC と J1 の間が狭く、間に置くと配線が通らない


def allot(name):
    with open(os.path.join(HERE, "..", "2026-12-22_main_route", "mech_j1_holes.csv"), encoding="utf-8-sig") as f:
        r = next(r for r in csv.DictReader(f) if r["plan"] == "plan2kai" and r["card"] == name)
    v = {k: float(x) for k, x in r.items() if k not in ("plan", "board", "card", "holes_from")}
    x0, y0 = v["card_x1"], v["card_y1"]
    return (v["card_x2"] - x0, v["card_y2"] - y0, int(v["j1_pins"]), (v["j1_1_x"] - x0, v["j1_1_y"] - y0),
            [(v[f"H{i}_x"] - x0, v[f"H{i}_y"] - y0) for i in range(1, 5)])


class Unit:
    """いっしょに動く部品の組。parts は [(部品番号, 角度, dx, dy)]、dx・dy は組の左上から部品の原点まで。"""
    def __init__(self, fps, items, lane, ref):
        self.parts, x, h = [], 0.0, 0.0
        for r, rot in items:
            bb.place(fps[r], 0, 0, rot)
            l, t, ri, b = bb.bbox(fps[r])
            self.parts.append((r, rot, x - l, ref - t))
            x += ri - l + 0.6
            h = max(h, b - t)
        self.w, self.h = x - 0.6, h + lane + ref


def make_units(fps, comps, extra, fixed):
    num = lambda r: int("".join(c for c in r if c.isdigit()))
    ics = sorted((r for r in fps if r[0] == "U"), key=num)
    # パスコンは、同じ電源につながる IC の隣に置く（pmem の SRAM は VCC_SRAM。番号の順に組むと VCC の側が付いてしまう）
    dec = {}
    for r in sorted((r for r in fps if comps[r]["part"] == "C" and "GND" in comps[r]["pins"].values() and r not in extra), key=num):
        dec.setdefault(next(n for n in comps[r]["pins"].values() if n != "GND"), []).append(r)
    near = {}
    for u in ics:
        pins = comps[u]["pins"]
        supply = pins.get(str(len(fps[u].Pads())))          # 74 系と SRAM は最後の足が電源
        near[u] = dec.get(supply if supply in dec else "VCC", [])
        near[u] = [near[u].pop(0)] if near[u] else []
    for c, u in extra.items(): near[u].insert(0, c)
    big = [Unit(fps, [(c, 270) for c in near[u]] + [(u, 90)], LANE, 0) for u in ics]
    used = [c for v in near.values() for c in v]
    leds = sorted((r for r in fps if comps[r]["part"] == "LED"), key=lambda r: -num(r))
    rest = [r for r in fps if r not in ics and r not in used and r not in leds and r != "J1" and r not in fixed]
    small = [Unit(fps, [(r, 90 if comps[r]["part"] == "TAP" else 0)], 0, REF) for r in sorted(rest)]
    # LED は 8 個ずつ 1 組にして、並び（左が上位）を崩さない
    led = [Unit(fps, [(r, 0) for r in leds[i:i + 8]], 0, REF) for i in range(0, len(leds), 8)]
    return big, small + led


class Placer:
    def __init__(self, fps, comps, W, top, bottom, rng, extra, fixed):
        self.big, self.small = make_units(fps, comps, extra, fixed)
        self.units = self.big + self.small
        self.W, self.top, self.bottom, self.rng = W, top, bottom, rng
        idx = {r: (i, dx, dy) for i, u in enumerate(self.units) for r, _, dx, dy in u.parts}
        rows = []
        for u in self.units:
            for r, rot, *_ in u.parts:
                bb.place(fps[r], 0, 0, rot)
        for r, c in comps.items():
            for p in fps[r].Pads():
                n = c["pins"].get(p.GetNumber())
                if n == "VCC" and (c["part"] == "CP" or (r, p.GetNumber()) == ("J1", "1")):
                    n = "~bulk"                            # 入口の電解は J1 の 1 番の近くへ
                if n in (None, "VCC", "GND"):
                    continue
                x, y = pcbnew.ToMM(p.GetPosition().x), pcbnew.ToMM(p.GetPosition().y)
                i, dx, dy = idx.get(r, (len(self.units), 0, 0))
                rows.append((n, i, x + dx, y + dy))
        count = {}
        for n, *_ in rows: count[n] = count.get(n, 0) + 1
        rows = sorted(r for r in rows if count[r[0]] > 1)
        names = [r[0] for r in rows]
        self.start = np.array([k for k in range(len(rows)) if k == 0 or names[k] != names[k - 1]])
        self.weight = np.array([NEAR.get(names[k], 1) for k in self.start], float)
        self.ui, self.dx, self.dy = (np.array([r[k] for r in rows]) for k in (1, 2, 3))

    def fill(self, order, gap):
        rows, x = [[]], 0.0
        for i in order:
            w = self.units[i].w
            if rows[-1] and x + w > self.W - 2 * MARGIN:
                rows.append([]); x = 0.0
            rows[-1].append(i); x += w + gap
        return [r for r in rows if r]

    def coords(self, state):
        big, small, mix = state
        R = self.fill(big, GAP) + self.fill(small, GAP_SMALL)
        R = [R[k] for k in sorted(range(len(R)), key=lambda k: mix[k])]
        hs = [max(self.units[i].h for i in r) for r in R]
        spare = self.bottom - self.top - sum(hs)
        step = spare / len(R)
        X, Y = np.zeros(len(self.units) + 1), np.zeros(len(self.units) + 1)
        y = self.top + (step / 2 if len(R) == 1 else 0)   # 1 行だけなら、奥の支柱の座と J1 の真ん中へ
        for r, h in zip(R, hs):
            free = self.W - 2 * MARGIN - sum(self.units[i].w for i in r)
            s = min(free / len(r), 6.0)
            x = MARGIN + (free - s * (len(r) - 1)) / 2
            for i in r:
                X[i], Y[i] = x, y
                x += self.units[i].w + s
            y += h + max(step, 0.3)
        return X, Y, step, R

    def cost(self, state):
        X, Y, step, _ = self.coords(state)
        px, py = X[self.ui] + self.dx, Y[self.ui] + self.dy
        f = np.maximum.reduceat, np.minimum.reduceat
        span = f[0](px, self.start) - f[1](px, self.start) + f[0](py, self.start) - f[1](py, self.start)
        return float((span * self.weight).sum()) + 400 * max(0.0, 1.0 - step) ** 1

    def run(self, n):
        rng = self.rng
        big, small = list(range(len(self.big))), list(range(len(self.big), len(self.units)))
        rng.shuffle(big); rng.shuffle(small)
        s = (big, small, [rng.random() for _ in range(40)])
        c = self.cost(s); best = (c, s)
        t0, t1 = c * 0.03, c * 0.0005
        for k in range(n):
            t = t0 * (t1 / t0) ** (k / n)
            b, m, x = list(s[0]), list(s[1]), list(s[2])
            u = rng.random()
            L = b if (u < 0.45 or not m) else m
            if u > 0.93:
                x[rng.randrange(12)] = rng.random()
            elif len(L) > 1:
                i, j = rng.sample(range(len(L)), 2)
                if rng.random() < 0.6: L[i], L[j] = L[j], L[i]
                else: L.insert(j, L.pop(i))
            c2 = self.cost((b, m, x))
            if c2 < c or rng.random() < math.exp((c - c2) / t):
                s, c = (b, m, x), c2
                if c < best[0]: best = (c, s)
        return best


def rule_area(board, name, pts):
    z = pcbnew.ZONE(board); z.SetIsRuleArea(True); z.SetLayerSet(pcbnew.LSET.AllCuMask())
    z.SetDoNotAllowTracks(True); z.SetDoNotAllowVias(True); z.SetDoNotAllowZoneFills(True)
    z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False); z.SetZoneName(name)
    o = z.Outline(); o.NewOutline()
    for x, y in pts: o.Append(MM(ORG[0] + x), MM(ORG[1] + y))
    board.Add(z)


def main():
    proto, card, slot = sys.argv[2:5]
    seed, n = int((sys.argv + ["1"])[5]), int((sys.argv + ["", "40000"])[6] if len(sys.argv) > 6 else 40000)
    W, H, pins, (jx, jy), holes = allot(slot)
    board, fps, comps, nets = bb.build(card, proto)
    j1 = fps["J1"]
    assert len(j1.Pads()) == pins
    bb.place(j1, ORG[0] + jx, ORG[1] + jy, 90)
    for p in j1.Pads():
        p.SetDrillSize(pcbnew.VECTOR2I(MM(J1_DRILL), MM(J1_DRILL))); p.SetSize(pcbnew.VECTOR2I(MM(J1_LAND), MM(J1_LAND)))
        if p.GetNumber() == "1":
            p.SetShape(pcbnew.PAD_SHAPE_ROUNDRECT); p.SetRoundRectRadiusRatio(0.25)
    j1.SetFPIDAsString(f"{j1.GetFPIDAsString().split(':')[1]}_D{J1_DRILL}L{J1_LAND}")
    span = (pins // 2 - 1) * 2.54
    # J1 の座標は基板の原点つきなので、見積もりでは引いておく
    bb.place(j1, jx, jy, 90)
    fixed = FIX.get(slot, {})
    for r, (x, y) in fixed.items(): bb.place(fps[r], x, y, 0)
    pl = Placer(fps, comps, W, 7.0, jy - 2.54 - 2.6, random.Random(seed), EXTRA.get(slot, {}), fixed)
    cost, state = pl.run(n)
    X, Y, step, R = pl.coords(state)
    X, Y = X.tolist(), Y.tolist()
    bb.place(j1, ORG[0] + jx, ORG[1] + jy, 90)
    j1.Reference().SetPosition(pcbnew.VECTOR2I(MM(ORG[0] + jx + span + 2.7), MM(ORG[1] + jy - 1.27)))
    for i, u in enumerate(pl.units):
        for r, rot, dx, dy in u.parts:
            bb.place(fps[r], ORG[0] + X[i] + dx, ORG[1] + Y[i] + dy, rot)

    def label(ref, x, y):
        t = fps[ref].Reference(); t.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y))); t.SetTextAngleDegrees(0)
        t.SetTextSize(pcbnew.VECTOR2I(MM(1.0), MM(1.0))); t.SetTextThickness(MM(0.15))
    for i, u in enumerate(pl.units):
        for r, *_ in u.parts:
            l, t, ri, b = bb.bbox(fps[r])
            if r[0] == "U":
                name, k = comps[r]["value"], 0.20
                while silk_text.width_px(name) * k > ri - l - 3.4: k -= 0.05
                if k < 0.149: raise SystemExit(f"{r} {name}: 型番が入らない")
                silk_text.add(board, name, (l + 3.0 + ri) / 2, b + 0.4, k, align="center")
                label(r, l + 1.6, b + 0.4 + 1.0)
            elif u.parts[-1][0][0] == "U":
                label(r, (l + ri) / 2 + 0.3, b + 0.8)
            else:
                label(r, (l + ri) / 2, t - 0.6)
    for r, (x, y) in fixed.items():
        bb.place(fps[r], ORG[0] + x, ORG[1] + y, 0)
        l, t, ri, b = bb.bbox(fps[r]); label(r, (l + ri) / 2, t - 0.6)
    for i, (hx, hy) in enumerate(holes, 1):
        fp = pcbnew.FootprintLoad(os.path.join(bb.FPLIB, "MountingHole.pretty"), "MountingHole_3.2mm_M3")
        fp.SetReference(f"H{i}"); fp.SetValue("M3"); fp.Reference().SetVisible(False); fp.Value().SetVisible(False)
        for p in fp.Pads():
            p.SetDrillSize(pcbnew.VECTOR2I(MM(HOLE), MM(HOLE))); p.SetSize(pcbnew.VECTOR2I(MM(HOLE), MM(HOLE)))
        fp.SetFPIDAsString(f"MountingHole_{HOLE}mm_M3")
        board.Add(fp); bb.place(fp, ORG[0] + hx, ORG[1] + hy)
        rule_area(board, f"H{i} seat", [(hx + bb.KEEPOUT_R * math.cos(math.pi * k / 16), hy + bb.KEEPOUT_R * math.sin(math.pi * k / 16)) for k in range(32)])
    # 自動配線は基板端の間隔を見ないので、端の 0.55 mm を配線の禁止範囲にする
    e = 0.55
    for name, a in (("edge T", (0, 0, W, e)), ("edge B", (0, H - e, W, H)), ("edge L", (0, 0, e, H)), ("edge R", (W - e, 0, W, H))):
        rule_area(board, name, [(a[0], a[1]), (a[2], a[1]), (a[2], a[3]), (a[0], a[3])])
    s = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_RECT); s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(MM(0.1))
    s.SetStart(pcbnew.VECTOR2I(MM(ORG[0]), MM(ORG[1]))); s.SetEnd(pcbnew.VECTOR2I(MM(ORG[0] + W), MM(ORG[1] + H))); board.Add(s)
    silk_text.add(board, f"7400sCCP8 {slot.upper()}", ORG[0] + holes[2][0] + 4.6, ORG[1] + 0.9, 0.20)
    silk_text.add(board, "TRIAL 2026-12-23", ORG[0] + holes[2][0] + 4.6, ORG[1] + 3.7, 0.15, font="dotg")
    for layer in (pcbnew.F_SilkS, pcbnew.B_SilkS):
        t = pcbnew.PCB_TEXT(board); t.SetText("1"); t.SetLayer(layer)
        t.SetPosition(pcbnew.VECTOR2I(MM(ORG[0] + jx - 2.6), MM(ORG[1] + jy)))
        t.SetTextSize(pcbnew.VECTOR2I(MM(1.2), MM(1.2))); t.SetTextThickness(MM(0.18)); t.SetMirrored(layer == pcbnew.B_SilkS)
        board.Add(t)
    out = os.path.join(proto, card, card + ".kicad_pcb")
    pcbnew.SaveBoard(out, board)
    ok = pcbnew.ExportSpecctraDSN(board, out.replace(".kicad_pcb", ".dsn"))
    print(f"{card} {W:g}x{H:g} seed {seed} cost {cost:.0f} row gap {step:.2f} rows {[[pl.units[i].parts[-1][0] for i in r] for r in R]} dsn {ok}")


main()
