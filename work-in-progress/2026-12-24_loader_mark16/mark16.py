"""ローダ（EEPROM の案）の配線に「印を語から作り、2 つとも 16 bit 全部で比べる」を重ねて動かす（机上の模型。審査前）。

    python3 -B mark16.py             片側の EEPROM が書けない 256 通りと、正常な操作（形は 元・mark16）
    python3 -B mark16.py half        片側の EEPROM の分だけ
    python3 -B mark16.py stuck       足した線（mark16）が 1 本固着したとき、次の 1 語で分かるか、照合が黙って弱くなるか（約 5 分）
    python3 -B mark16.py fault       前からある線の固着（../2026-12-23_loader/ の 588 通りと同じ並び）で、印が出ないまま誤るものの増減（約 8 分）
    python3 -B mark16.py cmp [形 …]  比べる IC と比較の結果の線が「合」のままになる故障を、片側の EEPROM が書けない故障と重ねる（形 1 つに約 13 分）
    python3 -B mark16.py stop+mark16 …   形を選ぶ（stop は ../2026-12-24_loader_idle/ の、待機中の許可を止める形）

../2026-12-23_loader/ の card.json・sim_loader.py は書き換えない。読み込んだ配線の写しに部品を足す。
足す IC（番号は仮。足の番号は模型の中の割り当てで、照合済みの端子表から取ったものではない）:
    N1 74x540  2 組目の印の下位を PD へ出す（入力語の下位の反転）
    N2 74x540  比べる相手の反転（いつも出す。出す側とは別の IC）
    N3 74x688  1 組目の印の下位と番地（LC）
    N4 74x688  2 組目の印の下位と、語の反転（N2）
    N5 74x32   印の出力と比較の許可を、組で分ける
    N6 74x02   2 組目の bit 9（語の bit 9 の逆）。出す側と比べる側で別のゲート
    N7 74x08   N3 と N4 の結果をまとめて、上位の比較（U37）の許可へ
rec を付けた形（mark16+rec）は、組ごと・EEPROM ごとの完了記録を足す:
    N8・N9 74x259  U8 の側（下位）・U9 の側（上位）の「この組は一致した」。番地 = 組の番号、書く合図 = VZ_n、消去 = WI_n（書込みを始める合図の L）。
               LOCK で消すと、完了の合図 DONE_n が約 0.1 us で切れ、番地の繰上がりが抜けることがある（正常な操作 269 回で 1 回）
    N10 74x30  6 つの記録が全部そろったときだけ L。完了の判定（U26 の 13 番）へ、語の比較の結果の代わりに入れる
    N11 74x688 1 組目の間、番地の出力 LA が 00 か。N3 の許可へ
x まで付けた形（mark16+rec+x）は、「合うはずの側が合い、合わないはずの側が合わない」ときだけ一致とし、比べていない間は一致が出ていないことも見る（IC ＋2）:
    N12 74x86  OK_L =（EL_n XOR MARK）AND（EQL_n XOR MARK_n）、OK_H =（EQM_n XOR MARK）AND（EQW_n XOR MARK_n）。AND は N7 の空き。MARK は「いま印の組か」。2 組目では語の側が、3 組目では印の側が、どの語でも必ず「否」になる（下位は 8 bit とも逆、上位は bit 9 が逆）
    N13 74x02  MARK_n = MARK の反転、OKZ = NOR(OK_L, OK_H)。書込みの合図（PWE_n の L）の間は比較がどれも止まっているので、OK_L・OK_H は L のはず。
               そこで H なら異常の印を出す: PZ_n = PWE_n OR OKZ（N5 の空き）を U22 の 10 番へ（watch の ALM_n があれば N7 の空きで AND）
    比較の許可は、語の側（U35・U36）と 2 組目の印（N4）を 2・3 組目の両方で、印の上位（U37）を全部の組で出す。N10 の空きの足に LA00_n を入れ、3 組目で H に戻っていることも見る
b3 まで付けた形（mark16+rec+x+b3）は、2 組目の印の bit 8・9・10 を 3 つとも語の逆にする（IC ＋1）。印と語の上位の違いが 1 bit だけだと、PD の線 1 本の一時的な故障で見分けがつかなくなるため:
    N14 74x02  bit 8・10 を、出す側（U34 の 2・4 番）と比べる側（U37 の 3・7 番）で別のゲートで作る。1 組目は 0 のまま
U37 は上位 8 bit を全部比べる（元は PD9・PD10 の所に LBUF_n と MARK を入れていた。その条件は N5 と組の合図へ移す）。
"""
import sys, types
from collections import Counter
from multiprocessing import Pool
from pathlib import Path

HERE = Path(__file__).resolve().parent
for d in ("2026-12-24_loader_idle", "2026-12-23_loader", "2026-12-23_pmem_sdp"): sys.path.insert(0, str(HERE.parent / d))
import check_marker as M                                    # noqa: E402
import idle_or as I                                         # noqa: E402
sim_loader = I.sim_loader; sim_loader.Eeprom = M.Logged
from check_loader import WI, Sim                            # noqa: E402


def logic(part, g, q, up):
    if part == "74x540": return {20 - a: 1 - g(a) if not g(1) and not g(19) else None for a in range(2, 10)}
    if part == "74x259":                                    # 番地付きの記憶。14 番が L の間は素通し、15 番が L で消去
        k = g(1) + 2 * g(2) + 4 * g(3)
        for i in range(8):
            if not g(14) and i == k: q[i] = g(13)
            elif not g(15): q[i] = 0
        return {y: q[i] for i, y in enumerate((4, 5, 6, 7, 9, 10, 11, 12))}
    if part == "74x86": return {3: g(1) ^ g(2), 6: g(4) ^ g(5), 8: g(9) ^ g(10), 11: g(12) ^ g(13)}
    if part == "74x4075": return {9: g(1) | g(2) | g(8), 6: g(3) | g(4) | g(5), 10: g(11) | g(12) | g(13)}
    if part == "74x20": return {6: 1 - (g(1) & g(2) & g(4) & g(5)), 8: 1 - (g(9) & g(10) & g(12) & g(13))}
    if part == "74x151": y = 0 if g(7) else g((4, 3, 2, 1, 15, 14, 13, 12)[g(11) + 2 * g(10) + 4 * g(9)]); return {5: y, 6: 1 - y}
    if "@" in part: return fault_ic(part)(g)
    return I.logic(part, g, q, up)


def fault_ic(part):
    """壊れた 74x688。eq = 許可されると必ず「合」、b0〜b7 = その 1 bit を比べない。"""
    kind = part.split("@")[1]; skip = (2, 4, 6, 8, 11, 13, 15, 17)[int(kind[1])] if kind != "eq" else None
    return lambda g: {19: int(bool(g(1)) or kind != "eq" and any(g(p) != g(p + 1) for p in (2, 4, 6, 8, 11, 13, 15, 17) if p != skip))}


def set_form(form, more=None):
    """形の配線の写しを作る。Pool を作る前に呼ぶ。返すのは IC の数。more(部品の表) は、さらに配線を変えて、足す IC の一覧を返す（last_step.py）。"""
    wide = form.endswith("+b3"); form = form.removesuffix("+b3"); cross = form.endswith("+x"); assert cross or not wide; form = form.removesuffix("+x"); rec = form.endswith("+rec"); form = form.removesuffix("+rec"); assert rec or not cross; base = form.replace("+mark16", "") if form != "mark16" else "元"
    n = I.set_form(base)
    if "mark16" not in form: return n
    comp = sim_loader.CARD["components"]; part = {c["ref"]: c for c in comp if "ref" in c}
    u33, u34, u37, u26 = (part[r]["pins"] for r in ("U33", "U34", "U37", "U26"))
    assert (u33["1"], u34["3"], u26["6"]) == ("MOE_n", "GND", "NC") and [u37[k] for k in "14567"] == ["GND", "LBUF_n", "VCC", "MARK", "VCC"]
    u33["1"] = "MOE1_n"; u34["3"] = "X9D"; u26["6"] = "GY2_n"; u37 |= {"1": "EL_n", "4": "PD9", "5": "X9C", "6": "PD10", "7": "GND"}
    ld = {f"p{k + 2}": f"LD{k}" for k in range(8)}; free = u33["19"]                 # pmem が母線を空けた合図（stop では BUF_SAFE_n）
    pd = dict(zip((2, 4, 6, 8, 11, 13, 15, 17), range(8)))
    new = [("N1", "74x540", 20, dict(p1="MOE2_n", p19=free) | ld | {f"p{18 - k}": f"PD{k}" for k in range(8)}),
           ("N2", "74x540", 20, dict(p1="GND", p19="GND") | ld | {f"p{18 - k}": f"ND{k}" for k in range(8)}),
           ("N3", "74x688", 20, dict(p1="EN1_n", p19="E1_n") | {f"p{p}": f"PD{k}" for p, k in pd.items()} | {f"p{p + 1}": f"LC{k}" for p, k in pd.items()}),
           ("N4", "74x688", 20, dict(p1="EN2_n", p19="E2_n") | {f"p{p}": f"PD{k}" for p, k in pd.items()} | {f"p{p + 1}": f"ND{k}" for p, k in pd.items()}),
           ("N5", "74x32", 14, dict(p1="MOE_n", p2="GY1_n", p3="MOE1_n", p4="MOE_n", p5="GY2_n", p6="MOE2_n", p9="LBUF", p10="GY1_n", p8="EN1_n", p12="LBUF", p13="GY2_n", p11="EN2_n")),
           ("N6", "74x02", 14, dict(p2="GY2_n", p3="LD9", p1="X9D", p5="GY2_n", p6="LD9", p4="X9C", p8="GND", p9="GND", p11="GND", p12="GND")),
           ("N7", "74x08", 14, dict(p1="E1_n", p2="E2_n", p3="EL_n", p4="GND", p5="GND", p9="GND", p10="GND", p12="GND", p13="GND"))]
    if rec:
        assert u26["13"] == "EQW_n"; u26["13"] = "ALL_n"; by = {n[0]: n[3] for n in new}
        by["N3"]["p1"] = "LA00_n"; by["N7"] |= dict(p4="EQL_n", p5="EL_n", p6="NEL"); by["N6"] |= dict(p8="NEL", p9="NEL", p10="OK_L", p11="NE", p12="NE", p13="OK_H")
        new += [(ref, "74x259", 16, dict(p1="G0", p2="G1", p3="GND", p5=f"R1{x}", p6=f"R2{x}", p7=f"R3{x}", p13=f"OK_{x}", p14="VZ_n", p15="WI_n")) for ref, x in (("N8", "L"), ("N9", "H"))]
        new += [("N10", "74x30", 14, dict(p1="R1L", p2="R2L", p3="R3L", p4="R1H", p5="R2H", p6="R3H", p11="VCC", p12="VCC", p8="ALL_n")),
                ("N11", "74x688", 20, dict(p1="EN1_n", p19="LA00_n") | {f"p{p}": f"LA{k}" for p, k in pd.items()} | {f"p{p + 1}": "GND" for p in pd})]
    if cross:                                               # NEL・EN2_n は無くなる
        u24, u30, u35, u36 = (part[r]["pins"] for r in ("U24", "U30", "U35", "U36")); by = {n[0]: n[3] for n in new}
        assert (u24["12"], u24["13"], u24["11"], u30["2"], u30["3"], u35["1"], u36["1"]) == ("EQW_n", "EQM_n", "NE", "MARK", "WG", "WG", "EQL_n")
        u30["2"] = "G1_n"; u36["1"] = "WG"; u37["1"] = "LBUF"; u24 |= {"12": "OK_L", "13": "OK_H", "11": "OKA"}
        u22 = part["U22"]["pins"]; assert u22["10"] in ("VCC", "ALM_n"); alm = u22["10"]; u22["10"] = "PRE_n"
        by["N4"]["p1"] = "WG"; by["N5"] |= dict(p12="PWE_n", p13="OKZ", p11="PZ_n"); by["N7"] |= dict(p4="XL", p5="YL", p6="OK_L", p9="XH", p10="YH", p8="OK_H", p12="PZ_n", p13=alm, p11="PRE_n")
        by["N6"] |= dict(p5="G1_n", p8="G1", p9="G1", p10="G1_n", p11="OKA", p12="OKA", p13="NE"); by["N10"]["p11"] = "LA00_n"
        new += [("N12", "74x86", 14, dict(p1="EL_n", p2="MARK", p3="XL", p4="EQL_n", p5="MARK_n", p6="YL", p9="EQM_n", p10="MARK", p8="XH", p12="EQW_n", p13="MARK_n", p11="YH")),
                ("N13", "74x02", 14, dict(p2="MARK", p3="MARK", p1="MARK_n", p5="OK_L", p6="OK_H", p4="OKZ", p8="GND", p9="GND", p11="GND", p12="GND"))]
    if wide:
        assert (u34["2"], u34["4"], u37["3"], u37["7"]) == ("G1", "GND", "G1", "GND"); u34 |= {"2": "X8D", "4": "X10D"}; u37 |= {"3": "X8C", "7": "X10C"}
        new.append(("N14", "74x02", 14, dict(p2="GY2_n", p3="LD8", p1="X8D", p5="G1_n", p6="LD8", p4="X8C", p8="GY2_n", p9="LD10", p10="X10D", p11="G1_n", p12="LD10", p13="X10C")))
    if more: comp += [{"ref": r, "part": p, "pins": I.pins(k, **u)} for r, p, k, u in new]; new = more({c["ref"]: c for c in comp if "ref" in c})
    comp += [{"ref": r, "part": p, "pins": I.pins(k, **u)} for r, p, k, u in new]
    refs = [c["ref"] for c in comp if "ref" in c]; assert len(refs) == len(set(refs)), "番号が重なっている"
    own = {c.get("ref") for c in I.BASE}; ic = [c for c in comp if "part" in c]; a = [c for c in ic if c["ref"] in own]; b = [c for c in ic if c["ref"] not in own]
    na, nb = (sum(len(c["pins"]) for c in x) for x in (a, b))
    plan = (("a", na), ("b", nb), ("a", 8 * len(a)), ("b", 8 * len(b)), ("a", na), ("b", nb))
    sim_loader.random = types.SimpleNamespace(Random=lambda seed: I.Rnd(seed, plan, None)); sim_loader.logic = logic
    return len(ic)


WORDS = [0xA55A, 0x1235, 0xF934, 0xF935, 0x0035, 0xF900, 0xFB35, 0xF0CA]                 # check_marker.py と同じ語と前の中身
OLDS = {"別の語": lambda v: (v ^ 0x5AC3) & 0xFFFF, "下位が同じ": lambda v: v ^ 0x4200, "上位が同じ": lambda v: v ^ 0x0042, "同じ語": lambda v: v}
WINDOWS = {"なし": (), "最後の組だけ": (3,), "2 組目だけ": (2,), "2 組目から": (2, 3), "始めから": (1, 2, 3)}


def half(job):
    """35h 番地へ 1 語。片側の EEPROM の WE_n を、組の番号が window の間だけ H に固定する。"""
    v, oname, chip, wname, seed, *fix = job; a = 0x35; old = OLDS[oname](v)
    s = Sim(seed, lambda i: old if i == a else (i * 0x0101 ^ 0x5AC3) & 0xFFFF); s.load(a, v); s.switch(write=True)
    for n, x in fix: s.fault(n, x)
    step = s.mem[chip].step; window = WINDOWS[wname]; group = lambda: s.v["G0"] + 2 * s.v["G1"] if s.v["LOCK"] else 0
    s.mem[chip].step = lambda t, adr, dq, we, oe, x: step(t, adr, dq, 1 if group() in window else we, oe, x)
    marks = {}; n0 = None; s.set_keys({WI})
    for _ in range(330):                                                                 # 0.5 ms ごとに、組が変わったところを見る
        s.go(500_000); g = group()
        if g == 3 and n0 is None: n0 = [len(m.wrote) for m in s.mem]; marks = (s.word(0), s.word(a))
    s.set_keys(set()); s.go(20_000_000)
    ok = s.num("LA", 8) == a + 1 and not s.v["ERR"] and not s.v["LOCK"]
    made = n0 is not None and all(any(M.cell(a) in w for w in m.wrote[k:]) for m, k in zip(s.mem, n0))
    kind = "止まる（異常の印）" if s.v["ERR"] else "止まる（印なし）" if not ok else "完了・最後の組も書けた" if made else "完了と判定したが、最後の組で片側が書いていない"
    return job, kind, ok and s.word(a) == v and s.word(0) == 0xF800 | a, marks


def compare(job):
    """比べる側の故障 1 つと、片側の EEPROM が書けない故障を重ねて 1 語。続けて、EEPROM は正常に戻して次の番地へ 1 語（比べる側の故障は残す）。"""
    fault, when, v, oname, chip, wname = job; a = 0x35; old = OLDS[oname](v)
    s = Sim(7, lambda i: old if i == a else (i * 0x0101 ^ 0x5AC3) & 0xFFFF); s.load(a, v); s.switch(write=True); w0 = s.we_seen
    def hit():
        if fault is None: return
        n, x = fault
        if x in (0, 1): s.fault(n, x)
        else: s.ics[n] = (f"74x688@{x}", s.ics[n][1]); s.eval(n, ())
    if when == "始めから": hit()
    step = s.mem[chip].step; window = set(WINDOWS[wname]); group = lambda: s.v["G0"] + 2 * s.v["G1"] if s.v["LOCK"] else 0
    s.mem[chip].step = lambda t, adr, dq, we, oe, x: step(t, adr, dq, 1 if group() in window else we, oe, x)
    n0 = None; done = when == "始めから"; s.set_keys({WI})
    for _ in range(660):
        s.go(250_000); g = group()
        if g == 3 and n0 is None: n0 = len(s.mem[chip].wrote)
        if not done and s.we_seen - w0 == 12 and s.v["PWE_n"]: hit(); done = True             # 最後の PWE_n の立上りの後
    s.set_keys(set()); s.go(20_000_000)
    assert done or s.v["ERR"], job
    ok = s.num("LA", 8) == a + 1 and not s.v["ERR"] and not s.v["LOCK"]; miss = ok and s.word(a) != v; lost = ok and not any(M.cell(a) in w for w in s.mem[chip].wrote[n0 or 0:])
    nxt = None
    if ok:
        window.clear(); s.set_keys({WI}); s.go(165_000_000); s.set_keys(set()); s.go(20_000_000)
        nxt = bool(s.v["ERR"])
    return job, ok, miss, lost, nxt


def compares(form):
    n = set_form(form); lines = [x for x in ("E1_n", "E2_n", "EL_n", "LA00_n", "EQL_n", "EQW_n", "EQM_n") if x in I.netlist()]; ics = ("N3", "N4", "U35", "U36", "U37") + (("N11",) if "rec" in form else ())
    print(f"\n## 形 {form}（IC {n} 個）\n\n|故障（1 つ）|起きる時|正常な EEPROM で書けた（2 語のうち）|片側が書けない 24 通り: 完了と判定|そのうち語が違う|その後の 1 語で異常の印|\n|---|---|---:|---:|---:|---:|", flush=True)
    faults = [(x, 0) for x in lines] + [(x, 1) for x in ("OK_L", "OK_H", "XL", "YL", "XH", "YH") if x in I.netlist()] + [(u, "eq") for u in ics] + [(u, f"b{k}") for u in ("U35", "U36") for k in (0, 1, 7)]
    good = [(v, "別の語", 0, "なし") for v in (0x1235, 0xA55A)]; bad = [(v, o, c, w) for v in (0x1235, 0xA55A) for o in ("別の語", "同じ語") for c in (0, 1) for w in ("最後の組だけ", "2 組目から", "始めから")]
    keys = [(f, t) for f in faults for t in ("始めから", "最後の書込みの後")] + [(None, "始めから")]
    with Pool(4, set_form, (form,)) as pool: got = pool.map(compare, [(f, t, *j) for f, t in keys for j in good + bad], chunksize=2)
    for i, (f, t) in enumerate(keys):
        g = got[i * 26:i * 26 + 26]; b = [r for r in g[2:] if r[1]]; nx = [r[4] for r in g if r[1]]
        name = "無し" if f is None else f"{f[0]}={'LH'[f[1]]}" if f[1] in (0, 1) else f"{f[0]} が許可されると必ず合" if f[1] == "eq" else f"{f[0]} の {f[1][1]} 番めの bit を比べない"
        print(f"|{name}|{t}|{sum(r[1] and not r[2] for r in g[:2])}|{len(b)}|{sum(r[2] for r in b)}|{sum(nx)}／{len(nx)}|")


def stuck(form):
    """足した線の固着。正常な 1 語（語 2 通り）と、片側の EEPROM が書けない 12 通り。"""
    set_form("元"); old = set(I.netlist()); print(f"\n## 足した線の固着（形 {form}、IC {set_form(form)} 個）\n\n|固着|正常な 1 語（1235h・A55Ah）|片側が書けない 12 通りで、完了と誤って判定|\n|---|---|---:|", flush=True)
    fix = [(n, x) for n in sorted(set(I.netlist()) - old) for x in (0, 1)]
    good = [(v, "別の語", 0, "なし", 7) for v in (0x1235, 0xA55A)]; bad = [(0x1235, o, c, w, 7) for o in ("下位が同じ", "同じ語") for c in (0, 1) for w in ("最後の組だけ", "2 組目から", "始めから")]
    with Pool(4, set_form, (form,)) as pool: got = pool.map(half, [j + (f,) for f in fix for j in good + bad], chunksize=2)
    weak = []
    for i, (n, x) in enumerate(fix):
        g = got[i * 14:i * 14 + 14]; ok = [r[1] for r in g[:2]]; miss = sum("書いていない" in r[1] for r in g[2:]); quiet = all(r[2] for r in g[:2])
        if quiet: weak.append((n, x, miss))
        print(f"|{n}={'LH'[x]}|{'正しく書けて印なし' if quiet else '、'.join(dict.fromkeys(ok))}|{miss}|")
    print(f"\n次の 1 語では分からない固着: {len(weak)}／{len(fix)}。そのうち、照合が弱くなるもの: {'、'.join(f'{n}={chr(76 - 4 * x)}（{m}）' for n, x, m in weak if m) or '無い'}")


def fault(now):
    """check_loader の固着の試験を、元と mark16 で比べる（種 7。idle_or.py fault と同じ数え方）。"""
    set_form("元"); base = I.netlist(); late = [a for a in ("RUNQ", "RUNX", "UOE_n") if a in base]; base = [a for a in base if a not in late] + late; res = {}
    for form in ("元", now):
        set_form(form); nets = base + [a for a in I.netlist() if a not in base]
        with Pool(4, set_form, (form,)) as pool: got = {(a, x, t is None): k for k, (a, x, t, _) in pool.imap_unordered(I.CL.stuck, I.table(nets), chunksize=4)}
        res[form] = {f"{'始' if b else '途'} {a}={'LH'[x]}" for (a, x, b), k in got.items() if not any(w in k for w in ("異常の印", "書込み中", "正しく", "何も書かない"))}
        print(f"形 {form}: 固着 {len(got)} 通り、印が出ないまま誤る {len(res[form])} 通り", flush=True)
    print("減ったもの:", "、".join(sorted(res["元"] - res[now])) or "無い"); print("増えたもの:", "、".join(sorted(res[now] - res["元"])) or "無い"); print("残るもの:", "、".join(sorted(res["元"] & res[now])) or "無い")


def main():
    named = next((a for a in sys.argv[1:] if "mark16" in a), "mark16")
    if "fault" in sys.argv: return fault(named)
    if "cmp" in sys.argv: return [compares(f) for f in sys.argv[1:] if "mark16" in f] or compares("mark16+rec")
    if "stuck" in sys.argv: return stuck(named)
    args = sys.argv[1:]; forms = [x for x in args if x != "half"] or ["元", "mark16"]
    for form in forms:
        n = set_form(form); print(f"\n## 形 {form}（IC {n} 個）\n", flush=True)
        jobs = [(v, o, c, w, 7) for v in WORDS for o in OLDS for c in (0, 1) for w in WINDOWS if w != "なし" or c == 0]
        with Pool(4, set_form, (form,)) as pool:
            t = {}; bad = []; wrong = []
            for job, kind, right, marks in pool.imap_unordered(half, jobs, chunksize=4):
                v, o, c, w, _ = job; t.setdefault(w, Counter())[kind] += 1
                if "書いていない" in kind: bad.append(f"{v:04X}h {o} {('U8', 'U9')[c]} {w}")
                if w == "なし":
                    want = (0xF835, 0xF900 | 0x35) if "mark16" not in form else (0xF835, 0xF800 | (~v & 0x07FF) if "+b3" in form else 0xF900 | (~v & 0x0200) | (~v & 0xFF))
                    if not right or tuple(marks) != want: wrong.append((f"{v:04X}h", o, kind, tuple(f"{x:04X}h" for x in marks or ())))
            print("|片側の WE_n を H にする区間|結果|\n|---|---|")
            for w in WINDOWS: print(f"|{w}|{'、'.join(f'{k} {x}' for k, x in sorted(t[w].items()))}|")
            print(f"\n故障なしで、中身か印が違う: {wrong or '無い'}")
            print(f"完了と判定したのに最後の組で片側が書いていない: {len(bad)}" + ("（" + "、".join(sorted(bad)[:12]) + (" ほか" if len(bad) > 12 else "") + "）" if bad else ""), flush=True)
            if "half" in args: continue
            res = {}
            for r in pool.imap_unordered(I.suite, [(name, seed) for name in ("keys", "chord", "race") for seed in range(1, 13)]): res.setdefault(r[0], []).append(r)
            print("\n|正常な操作|回数|外れ|線のぶつかりの最長 ns|\n|---|---:|---:|---:|")
            for name, title in (("keys", "1 個ずつ押す"), ("chord", "同時押し"), ("race", "RUN・READ と WI の競合")):
                x = res[name]; print(f"|{title}|{sum(r[1] for r in x)}|{sum(bool(r[2]) for r in x)}|{max(r[6] for r in x)}|", flush=True)
                for r in x:
                    if r[2]: print("  外れ:", r[2])


if __name__ == "__main__":
    main()
