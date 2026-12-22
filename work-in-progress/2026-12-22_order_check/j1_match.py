"""カードの J1 と支柱の穴を、版 A の端子表・母板の写し・製造用 ZIP の穴と照合する。

使い方: python j1_match.py <リポジトリ> <左の母板 kicad_pcb> <右の母板 kicad_pcb> <ZIP のフォルダ>
標準ライブラリだけで動く。KiCad は使わない（kpcb.py で読む）。
"""
import glob, os, re, sys, zipfile

import kpcb

repo, left, right, zips = sys.argv[1:5]
bad = 0


def check(ok, msg):
    global bad
    bad += not ok
    return "一致" if ok else f"**不一致** {msg}"


# 版 A の端子表（docs/design/J1_PINS.md）: {(本体の番号, 端子): 信号}
table = {}
for ln in open(f"{repo}/docs/design/J1_PINS.md", encoding="utf-8"):
    if m := re.match(r"\| (J\d+) \| (\w+) \| (\d+) \| (.+) \|$", ln):
        for i, s in enumerate(m[4].split(" | ")):
            if s != "—": table[m[1], int(m[3]) + i] = s

main = {f["ref"]: f for p in (left, right) for f in kpcb.footprints(kpcb.load(p))}


def pads(f):
    p = {int(q["num"]): q for q in f["pads"] if q["num"]}
    o = p[1]
    return {n: (round(q["x"] - o["x"], 3), round(q["y"] - o["y"], 3), q["net"].split("/")[-1]) for n, q in p.items()}, (o["x"], o["y"])


def card(c):
    root = kpcb.load(f"{repo}/hw/cards/{c}/pcb/{c}.kicad_pcb")
    return {f["ref"]: f for f in kpcb.footprints(root)}, kpcb.edges(root)


def drill_holes(c, rev):
    z, = glob.glob(f"{zips}/7400sCCP8_{c}_{rev}_*_gerber.zip")
    zf = zipfile.ZipFile(z); out = set()
    for n in zf.namelist():
        if not n.endswith(".drl"): continue
        dia, cur = {}, None
        for ln in zf.read(n).decode().splitlines():
            if m := re.fullmatch(r"T(\d+)C([\d.]+)", ln): dia[m[1]] = float(m[2])
            elif m := re.fullmatch(r"T(\d+)", ln): cur = dia.get(m[1])
            elif m := re.fullmatch(r"X(-?[\d.]+)Y(-?[\d.]+)", ln): out.add((round(float(m[1]), 2), round(-float(m[2]), 2), cur))
    return out


same_net = lambda a, b: a == b or (b == "NC" and (not a or a.startswith("unconnected")))
print("| カード | 版 | 極 | 端子表 | 上から見た並び | 母板の信号 | 母板の並び | 支柱 4 穴のずれ mm | ZIP の穴 |\n|---|---|---:|---|---|---|---|---:|---|")
total = 0
rect = {}
for ref, c in (("J1", "alu8"), ("J2", "mul"), ("J3", "ram"), ("J4", "acc"), ("J5", "bsel"), ("J6", "rsel")):
    rev = re.search(r"チェックリスト（(P\d+)）", open(f"{repo}/hw/cards/{c}/pcb/ORDER.md", encoding="utf-8").read())[1]
    fp, ed = card(c)
    cp, co = pads(fp["J1"]); mp, mo = pads(main[ref]); n = len(cp); total += n
    want = {k: (round((k - 1) // 2 * 2.54, 3), 0.0 if k % 2 else -2.54) for k in range(1, n + 1)}
    a = [k for k in cp if not same_net(cp[k][2], table[ref, k])] + [k for (r, k) in table if r == ref and k not in cp]
    b = [k for k in cp if max(abs(cp[k][0] - want[k][0]), abs(cp[k][1] - want[k][1])) > 0.002]
    d = [k for k in cp if not same_net(mp[k][2], table[ref, k])] + sorted(set(mp) ^ set(cp))
    e = [k for k in cp if max(abs(cp[k][0] - mp[k][0]), abs(cp[k][1] - mp[k][1])) > 0.002]
    off = []
    for h in ("H1", "H2", "H3", "H4"):
        p, q = fp[h], main[ref + h]
        off.append(max(abs((p["x"] - co[0]) - (q["x"] - mo[0])), abs((p["y"] - co[1]) - (q["y"] - mo[1]))))
    dz = drill_holes(c, rev)
    miss = [q["num"] for f in ("J1", "H1", "H2", "H3", "H4") for q in fp[f]["pads"]
            if not any(abs(q["x"] - x) < .011 and abs(q["y"] - y) < .011 and abs(q["drill"] - r) < .001 for x, y, r in dz)]
    rect[c] = tuple(round(v, 2) for v in (mo[0] + ed[0] - co[0], mo[1] + ed[1] - co[1], mo[0] + ed[2] - co[0], mo[1] + ed[3] - co[1]))
    print(f"| {c}（本体 {ref}） | {rev} | {n} | {check(not a, a)} | {check(not b, b)} | {check(not d, d)} | {check(not e, e)} | "
          f"{check(max(off) < .01, off)}（最大 {max(off):.3f}） | {check(not miss, miss)} |")
print(f"\nJ1 の計 {total} 極")

print("\n| 基板 | 版 | 基板ファイルの穴（パッド＋ビア） | ZIP の穴 | 位置と径 |\n|---|---|---:|---:|---|")
for c in ("acc", "alu8", "bsel", "ram", "rsel", "mul", "io", "reg8_574"):
    rev = re.search(r"チェックリスト（(P\d+)）", open(f"{repo}/hw/cards/{c}/pcb/ORDER.md", encoding="utf-8").read())[1]
    root = kpcb.load(f"{repo}/hw/cards/{c}/pcb/{c}.kicad_pcb")
    h = sorted([(round(q["x"], 2), round(q["y"], 2), q["drill"]) for f in kpcb.footprints(root) for q in f["pads"] if q["drill"]] +
               [(round(float(kpcb.kid(v, "at")[1]), 2), round(float(kpcb.kid(v, "at")[2]), 2), float(kpcb.kid(v, "drill")[1])) for v in kpcb.kids(root, "via")])
    z = sorted(drill_holes(c, rev))
    ok = len(h) == len(z) and all(any(abs(a[0] - b[0]) < .011 and abs(a[1] - b[1]) < .011 and a[2] == b[2] for b in z) for a in h)
    print(f"| {c} | {rev} | {len(h)} | {len(z)} | {check(ok, '')} |")
print()

fp, _ = card("io"); ip, _ = pads(fp["J1"]); i2, _ = pads(fp["J2"]); i3, io3 = pads(fp["J3"])
rf, _ = card("reg8_574"); rp, ro = pads(rf["J1"])
print("io J1 と端子表 J11（60 極）:", check(all(same_net(ip[k][2], table["J11", k]) for k in ip) and len(ip) == 60, [k for k in ip if not same_net(ip[k][2], table["J11", k])]))
print("io J1 と J2 の同じ番号（60 極）:", check(all(ip[k][2] == i2[k][2] for k in ip) and len(i2) == 60, ""))
print("母板 J11 と端子表（60 極）:", check(all(same_net(pads(main["J11"])[0][k][2], table["J11", k]) for k in range(1, 61)), ""))
diff = [(k, i3[k][2], rp[k][2]) for k in rp if i3[k][:2] != rp[k][:2]]
print("io J3 と reg8_574 J1 の並び（20 極）:", check(not diff and len(rp) == len(i3) == 20, diff))
print("io J3 と reg8_574 J1 の信号:", ", ".join(f"{k}:{i3[k][2] or 'NC'}={rp[k][2] or 'NC'}" for k in sorted(rp)))
names = list(rect); near = []
for i, a in enumerate(names):
    for b in names[i + 1:]:
        A, B = rect[a], rect[b]
        near.append((round(max(max(B[0] - A[2], A[0] - B[2]), max(B[1] - A[3], A[1] - B[3])), 2), a, b))
near.sort(); print("左の母板に載せたカードどうしのいちばん狭い間:", ", ".join(f"{a}–{b} {g} mm" for g, a, b in near[:4]), check(near[0][0] > 0, ""))
sys.exit(1 if bad else 0)
