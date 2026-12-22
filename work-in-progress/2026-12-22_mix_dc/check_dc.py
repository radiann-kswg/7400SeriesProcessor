"""D36・D126 の型番を差し替えて、カードをまたぐ全ネットの直流条件を計算し直す。正本・BOM は書き換えない。

    python -B check_dc.py                     今の card.json と、logic_options.py の候補の両方
    python -B check_dc.py ctrl.U4=CD74HCT74E  候補にさらに差し替えを重ねる

見るもの: 出力ごとの L・H の電流、受け側の VIH・VIL、入力の漏れ、静止電流の合計。
見ないもの: 遅延、過渡、基板の電圧降下、ローダと操作部、LED の色ごとの VF。
"""
import collections, json, re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE.parent / "2026-12-22_order"))
from logic_options import CANDIDATES
SPEC_DIRS = [ROOT / "hw/pinspec", ROOT / "collection/pcb-demo/_carrier/pinspec", ROOT.parent / "7400SeriesCollection/pcb-demo/_carrier/pinspec"]
CARDS = ["alu8", "mul", "ram", "acc", "bsel", "rsel", "ctrl", "pc", "clk", "pmem", "io"]
load = lambda p: json.loads(p.read_text(encoding="utf-8"))
ELEC = {}
for f in (ROOT / "hw/elec").glob("*.json"):
    d = load(f)
    for n in re.split(r"\s*/\s*", d["device"]): ELEC[n.rstrip("N") if n.startswith("SN") else n] = d

# hw/elec に無い候補。TI・Motorola の資料の系列に共通の値。**頁の目視は未了**なので、結果に「未照合」と付ける。
# (IIL mA, IIH µA, VIH, VIL, [(IOL, VOL)], [(IOH, VOH)], ICC mA)
CMOS_T = lambda ol, vl, oh, vh, icc: (.001, 1, 2, .8, [(ol, vl)], [(oh, vh)], icc)
NEW = {
    "MC74F157AN": (.6, 20, 2, .8, [(20, .5)], [(1, 2.5)], 23), "SN74AHCT244N": CMOS_T(8, .44, 8, 3.8, .04),
    "CD74ACT138E": CMOS_T(24, .44, 24, 3.8, .08), "SN74ALS244AN": (.1, 20, 2, .8, [(24, .5)], [(.4, 2.5), (3, 2.4), (15, 2)], 27),
    "SN74ACT74N": CMOS_T(24, .44, 24, 3.8, .04), "SN74ALS05N": (.1, 20, 2, .8, [(8, .5)], None, 3.8),
    "CD74HCT74E": CMOS_T(4, .33, 4, 3.84, .04), "SN74LS74AN": (.8, 40, 2, .8, [(8, .5)], [(.4, 2.7)], 8),
    "CD74ACT244E": CMOS_T(24, .44, 24, 3.8, .08), "SN74HCT240N": CMOS_T(6, .33, 6, 3.84, .08), "SN74AHCT240N": CMOS_T(8, .44, 8, 3.8, .04),
    "SN74ABT574AN": (.001, 1, 2, .8, [(64, .55)], [(3, 2.5), (32, 2)], 30),
    # Q55 の比較回路（turnaround.py）の部品。シュミット入力は VT+ の最大 2.1 V（5.5 V）と VT− の最小 0.5 V（4.5 V）を受けの条件に置く
    "SN74AHCT139N": CMOS_T(8, .44, 8, 3.8, .04), "SN74HCT573N": CMOS_T(6, .33, 6, 3.84, .08),
    "SN74HCT14N": (.001, 1, 2.1, .5, [(4, .33)], [(4, 3.84)], .02), "CD74HCT14E": (.001, 1, 2.1, .5, [(4, .33)], [(4, 3.84)], .02),
}
OVERRIDE = {}   # {カード名: card.json の中身}。比較用の回路を正本の代わりに読ませる（check_q55.py）

def spec(part):
    for d in SPEC_DIRS:
        if (d / f"{part}.json").is_file(): return load(d / f"{part}.json")["pins"]
    raise SystemExit(f"{part}: pinspec が無い。collection を取得するか、7400SeriesCollection を隣に置く")

FAM = {  # 系列の代表値（4.5 V）。(IIL mA, IIH µA, VIH, VIL, ふつうの出力, バッファ 240・244・541, 3 ステート 257・374・574)。出力は ([(IOL, VOL)], [(IOH, VOH)])
    "":    (1.6, 40, 2, .8, ([(16, .4)], [(.4, 2.4)]), None, None),
    "S":   (2, 50, 2, .8, ([(20, .5)], [(1, 2.7)]), ([(64, .55)], [(3, 2.4), (15, 2)]), ([(20, .5)], [(6.5, 2.4)])),
    "LS":  (.4, 20, 2, .8, ([(8, .5)], [(.4, 2.7)]), ([(24, .5)], [(3, 2.4), (15, 2)]), ([(24, .5)], [(2.6, 2.4)])),
    "ALS": (.1, 20, 2, .8, ([(8, .5)], [(.4, 2.5)]), ([(24, .5)], [(.4, 2.5), (3, 2.4), (15, 2)]), ([(24, .5)], [(2.6, 2.4)])),
    "AS":  (.5, 20, 2, .8, ([(20, .5)], [(2, 2.5)]), ([(64, .55)], [(3, 2.4), (15, 2)]), ([(20, .5)], [(2, 2.5)])),
    "F":   (.6, 20, 2, .8, ([(20, .5)], [(1, 2.5)]), ([(64, .55)], [(3, 2.4), (15, 2)]), ([(24, .5)], [(3, 2.4)])),
    "HC":  (.001, 1, 3.15, 1.35, ([(4, .33)], [(4, 3.84)]), ([(6, .33)], [(6, 3.84)]), ([(6, .33)], [(6, 3.84)])),
    "AHC": (.001, 1, 3.15, 1.35, ([(8, .44)], [(8, 3.8)]),) * 1 + (([(8, .44)], [(8, 3.8)]),) * 2,
    "AC":  (.001, 1, 3.15, 1.35, ([(24, .44)], [(24, 3.8)]),) + (([(24, .44)], [(24, 3.8)]),) * 2,
    "ABT": (.001, 1, 2, .8, None, ([(64, .55)], [(3, 2.5), (32, 2)]), ([(64, .55)], [(3, 2.5), (32, 2)])),
}
for f in ("HC", "AHC", "AC"): FAM[f + "T"] = (*FAM[f][:2], 2, .8, *FAM[f][4:])
MULT = {("LS", "74"): {"CLR": 2, "PRE": 2}, ("F", "74"): {"CLR": 3, "PRE": 3}, ("S", "74"): {"CLK": 2, "PRE": 2, "CLR": 3}, ("AS", "74"): {"CLR": 4, "PRE": 2, "CLK": 1},
        ("LS", "161"): {"CLK": 2, "ENT": 2, "LOAD": 2}, ("S", "157"): {"SEL": 2, "G": 2}, ("F", "157"): {}, ("LS", "393"): {"A": 4}}

def family(device):
    m = re.search(r"74(AHCT|AHC|ALS|ABT|ACT|HCT|AS|AC|HC|LS|F|S|)(\d+)", device)
    if not m or m[1] not in FAM: return None
    f, num = m[1], m[2]; il, ih, vih, vil, norm, buf, tri = FAM[f]
    out = buf if num in ("240", "241", "244", "541") else tri if num in ("257", "374", "574", "573") else norm
    if out is None: return None
    mult = MULT.get((f, num), {})
    k = lambda n: next((v for p, v in mult.items() if p in n), 1)
    return dict(iin=lambda n: (il * k(n), ih * k(n)), vih=vih, vil=vil, ol=out[0], oh=None if num in ("05",) else out[1], icc=None, seen=False, fam=f)

def look(device):
    """device 名 → 入力ごとの IIL/IIH、VIH、VIL、IOL と IOH の表、ICC、資料の頁を照合済みか。hw/elec に同じ型番があればそれを使い、無ければ系列の代表値。"""
    if device in NEW:
        il, ih, vih, vil, ol, oh, icc = NEW[device]
        return dict(iin=lambda n: (il, ih), vih=vih, vil=vil, ol=ol, oh=oh, icc=icc, seen=False, fam=(family(device) or {}).get("fam"))
    d = ELEC.get(device.rstrip("N") if device.startswith("SN") else device)
    d = d or next((v for k, v in ELEC.items() if device.startswith(k) and len(device) - len(k) <= 2), None)
    if not d or not d.get("output"): return family(device)
    i, o = d.get("input") or {}, d["output"]
    tab = {p: (abs(g["IIL_mA"]), g["IIH_uA"]) for g in d.get("inputs") or [] if g.get("IIL_mA") is not None for p in g["pins"]}
    leak = i.get("leakage_uA")
    pts = lambda k, c, lim: [(abs(e[c]), e["V"]) for e in o[k]] if isinstance(o.get(k), list) else [(abs(o[lim]), o[k])] if o.get(k) else None
    ol, oh = pts("VOL_max_V", "IOL_mA", "IOL_mA"), pts("VOH_min_V", "IOH_mA", "IOH_mA")
    if oh and o.get("IOH_mA"): oh = sorted({(min(a, abs(o["IOH_mA"])), v) for a, v in oh})   # 推奨の IOH が試験点より小さい品は推奨の値で止める
    icc = d.get("icc_mA") or {}
    icc = icc.get("max") or max((v["max"] for v in icc.values() if isinstance(v, dict) and "max" in v), default=0)
    vih = i.get("VIH_min_V") or max(i.get("VT_plus_V") or [0]) or None
    vil = i.get("VIL_max_V") or min(i.get("VT_minus_V") or [0]) or None
    return dict(iin=lambda n: tab.get(n) or ((leak / 1000, leak) if leak else None), vih=vih, vil=vil, ol=ol, oh=oh, icc=icc, seen=True, fam=(family(device) or {}).get("fam"))

def ohm(v):
    m = re.search(r"([\d.]+)\s*([kM]?)", re.sub(r"\d+x|x\s*\d+", "", v)); return float(m[1]) * {"": 1, "k": 1e3, "M": 1e6}[m[2]]

def build(swap):
    """ネット → 出力・入力・抵抗の負荷。カードの間は接続口に出ている同じ名前だけをつなぐ。"""
    nets = collections.defaultdict(lambda: dict(out=[], inp=[], r=[], led=[], other=[]))
    icc, wait = {}, []
    for name in CARDS:
        card = OVERRIDE.get(name) or load(ROOT / f"hw/cards/{name}/card.json")
        conn = [card["connector"], *(card.get("extra_connectors") or [])]
        sysd = load(ROOT / "hw/system.json")
        shared = {s for c in conn if c["ref"] == "J1" for s in c.get("signals") or sysd["ports"]["expansion"]["signals"]}
        key = lambda n: n if n in shared or n in ("VCC", "GND") else f"{name}:{n}"
        for c in card["components"]:
            pins, ref = c["pins"], f"{name}.{c['ref']}"
            if "part" in c:
                dev = swap.get(ref, c["device"]); e = look(dev)
                if e is None: wait.append(f"{ref} {dev}"); 
                elif e["icc"] is not None: icc[ref] = e["icc"]
                for num, p in spec(c["part"]).items():
                    n = pins[num]; p = dict(p, type=p["dir"], name=p["name"].removeprefix("~{").removesuffix("}"))
                    if n in ("NC", "VCC", "GND"): continue
                    side = {"input": "inp", "output": "out", "tri_state": "out", "open_collector": "out"}.get(p["type"], "other")
                    if p["type"] == "bidirectional": nets[key(n)]["out"].append((ref, p["name"], dev, e, "bi")); side = "inp"
                    nets[key(n)][side].append((ref, p["name"], dev, e, p["type"]))
            elif c.get("kind") == "R": nets[key(pins["1"])]["r"].append((pins["2"], key(pins["2"]), ohm(c["value"]))); nets[key(pins["2"])]["r"].append((pins["1"], key(pins["1"]), ohm(c["value"])))
            elif c.get("kind") == "RN":
                for p, n in pins.items():
                    if p != "1": nets[key(n)]["r"].append((pins["1"], key(pins["1"]), ohm(c["value"]))) 
            elif c.get("kind") == "LED":
                nets[key(pins["1"])]["led"].append(("K", key(pins["2"]))); nets[key(pins["2"])]["led"].append(("A", key(pins["1"])))
    return nets, icc, wait

def loads(nets, n):
    """抵抗と LED が L・H で流す電流（mA）。VCC 5.25 V、抵抗 −5%、VF 下限 1.6 V。"""
    lo = hi = 0; x = nets[n]
    for raw, other, r in x["r"]:
        if other == "VCC": lo += 5.25 / (r * .95) * 1e3
        elif other == "GND": hi += 5.25 / (r * .95) * 1e3
    for side, other in x["led"]:                      # LED の先に抵抗 1 本で電源へ
        for raw, rail, r in ([(other, other, 0)] if other in ("VCC", "GND") else nets[other]["r"]):
            i = (5.25 - 1.6) / (r * .95) * 1e3 if r else 0
            if side == "K" and rail == "VCC": lo += i
            if side == "A" and rail == "GND": hi += i
    return lo, hi

def check(title, swap, quiet=False):
    nets, icc, wait = build(swap)
    rows, bad, unseen = [], [], set()
    for n, x in sorted(nets.items()):
        if n in ("VCC", "GND") or not x["out"]: continue
        rl, rh = loads(nets, n)
        for ref, pin, dev, e, typ in x["out"]:
            if e is None or not e["ol"]: continue
            inp = [i for i in x["inp"] if i[0] != ref or typ != "bi"]
            cur = [(i[0], i[1], i[3] and i[3]["iin"](i[1])) for i in inp]
            miss = [f"{a}.{b}" for a, b, v in cur if not v]
            leak = .02 * (len(x["out"]) - 1)                       # ほかの 3 ステート出力の漏れは 20 µA/本
            il = rl + leak + sum(v[0] for *_, v in cur if v); ih = rh + leak + sum(v[1] for *_, v in cur if v) / 1000
            lim = max(a for a, _ in e["ol"]); vol = next((v for a, v in sorted(e["ol"]) if a >= il), None)
            why = [] if vol is not None else [f"L {il:.3f} mA > {lim:g} mA"]
            if e["oh"]:
                voh = next((v for a, v in sorted(e["oh"]) if a >= ih), None)
                if voh is None: why.append(f"H {ih:.3f} mA > {max(a for a, _ in e['oh']):g} mA")
            else: voh = 4.75 if rl else None                       # 開放出力は引き上げ抵抗で決まる
            for a, b, d2, e2, _ in inp:
                if not e2 or not e2["vih"]: continue
                if voh is not None and voh < e2["vih"]: why.append(f"{a}.{b}（{d2}）の VIH {e2['vih']} V に VOH {voh} V")
                if vol is not None and e2["vil"] and vol > e2["vil"]: why.append(f"{a}.{b}（{d2}）の VIL {e2['vil']} V に VOL {vol} V")
            for i in [(ref, 0, dev, e)] + [i for i in inp if i[3]]:
                if not i[3]["seen"]: unseen.add(f"{i[0]} {i[2]}")
            rows.append((lim - il, n, ref, dev, il, lim, ih, max((a for a, _ in e["oh"]), default=0) if e["oh"] else 0, miss, why, [i[0] for i in inp]))
            if why: bad.append(rows[-1])
    if quiet: return rows, bad, wait
    print(f"\n== {title}: {len(rows)} 出力 / {len({r[1] for r in rows})} ネット、静止電流の最大の和 {sum(icc.values()):.0f} mA（値のある {len(icc)} 個）")
    for r in bad: print(f"  要確認 {r[1]} ← {r[2]} {r[3]}: " + "、".join(r[9]))
    print("  L の余裕が小さい順: " + "、".join(f"{n} {ref} {il:.3f}/{lim:g} mA" for _, n, ref, dev, il, lim, *_ in sorted(rows, key=lambda r: r[4] / r[5], reverse=True)[:8]))
    miss = sorted({m for r in rows for m in r[8]})
    if miss: print("  入力電流の値が無い端子: " + "、".join(miss))
    if wait: print("  電気特性の値が無い IC: " + "、".join(wait))
    if unseen: print("  系列の値で計算した位置（資料の頁は未照合）: " + "、".join(sorted(unseen)))
    return {(r[1], r[2]): r for r in rows}, bad, sum(icc.values())

# 最速側の時間差で成り立っている位置。型番を替えるなら、ここは Codex の時間の計算（mixed_edges.py、各 DESIGN.md 6 章）をやり直す。
RACE = {"ctrl.U4": "ARC の保持（CCK→Q の最短 5 ns が前提。HCT は −2.3 ns）", "ctrl.U9": "ACK・CCK・ZCK・PCK の出る時刻の差（1〜5.8 ns）", "ctrl.U6": "IN の終わりの INRD_n（最短 3 ns）",
        "ctrl.U13": "ACK の幅とリセット解除", "clk.U5": "位相の帰還と STOP・分岐", "clk.U7": "T0_n と T3_n の出る時刻の差", "pc.U1": "PCK 後の保持（pc ⑦）", "pc.U2": "PCK 後の保持（pc ⑦）",
        "io.U1": "IN の終わりと OUT のストローブ幅", "io.U2": "OUT のストローブ幅 10.1 ns", "io.U3": "IN の終わりの解放（差 1.9 ns）", "pmem.U1": "番地の切替と pc ⑦ の 11.4 ns", "pmem.U2": "番地の切替と pc ⑦ の 11.4 ns"}

def positions():
    out = collections.defaultdict(list)
    for name in CARDS:
        for c in load(ROOT / f"hw/cards/{name}/card.json")["components"]:
            if c.get("part", "").startswith("74x"): out[c["part"]].append((f"{name}.{c['ref']}", c["device"]))
    return out

def matrix(cands, out):
    """番号ごとに、位置 × 型番を 1 個ずつ差し替えて直流の条件を見る。cands = {番号: [(型番, 添え書き)]}。"""
    base, bad0, _ = check("", {}, quiet=True)
    old = {(r[1], r[2], w) for r in bad0 for w in r[9]}
    margin0 = {(r[1], r[2]): r[5] - r[4] for r in base}
    lines, table = [], {}
    for part, pos in sorted(positions().items(), key=lambda x: int(re.sub(r"\D", "", x[0]))):
        names = list(dict.fromkeys([d for _, d in pos] + [m for m, _ in cands.get(part, [])]))
        if len(pos) < 2 and part not in cands: continue
        note = dict(cands.get(part, []))
        lines += [f"\n### {part}（{len(pos)} か所）", "", "|型番|" + "|".join(p for p, _ in pos) + "|", "|---|" + "---|" * len(pos)]
        notes = []
        for m in names:
            cells = []
            for p, cur in pos:
                e = look(m)
                if e is None: cells.append("値なし"); continue
                rows, bad, _ = check("", {p: m}, quiet=True)
                new = sorted({(r[1], r[2], w) for r in bad for w in r[9]} - old)
                near = [f"{r[1]} 残り {r[5]-r[4]:.2f} mA" for r in rows if (p in r[10] or r[2] == p) and r[5] - r[4] < min(.5, margin0.get((r[1], r[2]), 9)) - 1e-9]
                v = "今の型番" if m == cur else "×" if new else "△" if near else "○"
                grp = {}
                for n, r, w in new: grp.setdefault((r, re.sub(r"(\.U\d+)\.\w+（", r"\1（", w)), []).append(n.split(":")[-1])
                why = "；".join(f"{ns[0]}{f' ほか {len(ns)-1} 本' if len(ns) > 1 else ''}（{r} の出力）: {w}" for (r, w), ns in grp.items()) or "；".join(near)
                if p in RACE and m != cur: v += "・速さ要審査"
                if why:
                    if why not in notes: notes.append(why)
                    v += f"（注 {notes.index(why)+1}）"
                cells.append(v); table[part, p, m] = (v, e["seen"], e.get("fam"))
            src = "" if look(m) is None or look(m)["seen"] else "＊"
            lines.append(f"|{m}{src}{(' ' + note[m]) if note.get(m) else ''}|" + "|".join(cells) + "|")
        lines += [""] * bool(notes) + [f"- 注 {i}: {t}" for i, t in enumerate(notes, 1)]
    Path(out).write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    return table

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if "=" in a]; files = [a for a in sys.argv[1:] if "=" not in a]
    extra = dict(a.split("=") for a in args)
    now, bad0, i0 = check("今の card.json", {})
    for net, ref, il, ih in (("RST_n", "clk.U3", 3.803, .223), ("CN_n", "ctrl.U2", 12, .3), ("T0_n", "clk.U7", .101, .021)):   # 設計資料の手計算と同じになるか
        r = now[net, ref]; print(f"  照合 {net}: 計算 {r[4]:.3f} / {r[6]:.3f} mA、設計資料 {il} / {ih} mA"); assert abs(r[4] - il) < 5e-4 and abs(r[6] - ih) < 5e-4
    # 検査が悪い例を見つけるか: LS74 だけにすると RST_n が 4 mA を超える（mix74.md の 4.203 mA）、HC を TTL の出力で受けると VIH に届かない
    for swap, want in (({"ctrl.U13": "SN74LS74AN"}, "L 4.203 mA > 4 mA"), ({"ctrl.U13": "TC74HC74AP"}, "VIH 3.15 V")):
        _, bad, _ = check("", swap, quiet=True); assert any(want in w for r in bad for w in r[9]), swap
    print("  悪い例 2 件（LS74 だけで RST_n 4.203 mA、HC74 を TTL の ACK で受ける）を検出")
    after = {k: v for k, v in CANDIDATES.items() if k.split(".")[0] in CARDS} | extra
    new, bad1, i1 = check("候補に差し替え " + "、".join(f"{k}={v}" for k, v in after.items()), after)
    fresh = {(r[1], r[2], w) for r in bad1 for w in r[9]} - {(r[1], r[2], w) for r in bad0 for w in r[9]}
    print(f"\n差し替えで新しく出た要確認 {len(fresh)} 件、静止電流（値のある型番だけ）{i1 - i0:+.0f} mA")
    for f in sorted(fresh): print("  ", *f)
    cands = collections.defaultdict(list)
    for pos, m in CANDIDATES.items():
        for part, ps in positions().items():
            if pos in dict(ps): cands[part].append((m, ""))
    if files[1:]:                                  # 非公開の候補表（番号・型番・添え書きの JSON）。出力も公開しない場所へ
        for part, m, note in load(Path(files[1])): cands[part].append((m, note))
    if files: matrix(cands, files[0]); print("表 →", files[0])
