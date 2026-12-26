"""62 個の形＋個別の停止に、受け付けた語と番地の写しと、初期化の線の見張りを、実際に配線して足す（机上の模型。審査前、採用していない）。

    python3 -B hold_copy.py          線 1 本の固着（始めから・途中から）で、印が出ないまま誤るものを 3 つの形で比べる（4 並列で約 15 分）
    python3 -B hold_copy.py ops      正常な操作、片側が書けない 256 通り、電源投入 200 通り（全部を足した形、約 8 分）

../2026-12-23_loader/README.md「条件を入れた場合の数」で見積もりだった 2 行（「語と番地の写し、番地の比較」4 個、「初期化と受付の見張り」2〜4 個）を描いたもの。土台は cut.py の「3 個・切離しなし・保持なし・リセットの直し or」（65 個）。
    copy  M1・M2 74x273 = 語 LD の写し WC、M3 74x273 = 番地 LC の写し AC。WI_n の立上り（U22 と同じ合図）で取る。
          読み返しと比べる側（U35・U36、2 組目の印の N2・N6・N14 の比べる側、1 組目の印の N3）を、全部 LD・LC から WC・AC へ移す。PD へ出す側は LD・LC のまま
          M4 74x688 = 実際の番地の出力 LA と AC。3 組目で合っていること（EQA。反転は A4 の空き）を、N10 の空き 12 番で完了の条件に入れる
    init  V1 74x74 = OPEN（受け付けて、まだ終わっていない）と KEEP（正常）。V2 74x132 = 別の RC（RC2）で初期化する。OPEN なのに LOCK が切れていたら、次の UPD で KEEP が L。
          受付（SAFE）を止め、2 つ目の灯 ERRX = ERR OR KEEP の反転 をつける（S2 の空き）。U22・POR_n・BCLR_n が壊れても残る
          OPEN を消すのは番地を進める合図 NEXT_n。書込み中を消す END2_n で消すと、END2_n の L の固着で両方が一緒に消え、書けていないのに何も出ない
受付の側（A1・A1_D・PH1_n）の見張りは、62 個の形の A1〜A4 が受け持つので、ここでは足していない。
"""
import sys
from collections import Counter
from multiprocessing import Pool
import cut as C
from joint import OLD, R

I = R.I; _logic = R.K.logic; FORMS = {"65": (0, 0), "69 写し": (1, 0), "71 写し＋初期化": (1, 1)}
SEVEN, ODD = (2, 4, 6, 8, 11, 13, 15, 17), (3, 5, 7, 9, 12, 14, 16, 18)
D8, Q8 = (3, 4, 7, 8, 13, 14, 17, 18), (2, 5, 6, 9, 12, 15, 16, 19)


def logic(part, g, q, up):
    if part == "74x132": return {y: 1 - (g(a) & g(b)) for a, b, y in ((1, 2, 3), (4, 5, 6), (9, 10, 8), (12, 13, 11))}
    return _logic(part, g, q, up)


R.K.logic = logic


def wire(copy, init, way="3"):
    def more(part):
        new = C.wire(way, 0, 0)(part); by = {n[0]: n[3] for n in new}; pin = lambda r: (by[r], "p") if r in by else (part[r]["pins"], "")
        def put(ref, k, was, now): d, p = pin(ref); assert d[f"{p}{k}"] == was, (ref, k, d[f"{p}{k}"]); d[f"{p}{k}"] = now
        if copy:
            for i, k in enumerate(ODD): put("U35", k, f"LD{i}", f"WC{i}"); put("U36", k, f"LD{8 + i}", f"WC{8 + i}"); put("N3", k, f"LC{i}", f"AC{i}"); put("N2", i + 2, f"LD{i}", f"WC{i}")
            for r, k, b in (("N6", 6, 9), ("N14", 6, 8), ("N14", 12, 10)): put(r, k, f"LD{b}", f"WC{b}")
            put("A4", 11, "GND", "EQA_n"); put("A4", 12, "GND", "EQA_n"); by["A4"]["p13"] = "EQA"; put("N10", 12, "VCC", "EQA")
            for ref, src, dst, base in (("M1", "LD", "WC", 0), ("M2", "LD", "WC", 8), ("M3", "LC", "AC", 0)):
                new.append((ref, "74x273", 20, dict(p1="POR_n", p11="WI_n") | {f"p{d}": f"{src}{base + i}" for i, d in enumerate(D8)} | {f"p{q}": f"{dst}{base + i}" for i, q in enumerate(Q8)}))
            new.append(("M4", "74x688", 20, dict(p1="GND", p19="EQA_n") | {f"p{k}": f"LA{i}" for i, k in enumerate(SEVEN)} | {f"p{k}": f"AC{i}" for i, k in enumerate(ODD)}))
        if init:
            put("A4", 9, "ERR", "ERRX"); put("S2", 4, "GND", "ERR"); put("S2", 5, "GND", "KEEP_n"); by["S2"]["p6"] = "ERRX"
            new += [("V1", "74x74", 14, dict(p1="OCLR_n", p2="TAKE", p3="WI_n", p4="VCC", p5="OPEN", p10="OCLR_n", p11="UPD", p12="HALF_n", p13="VCC", p9="KEEP", p8="KEEP_n")),
                    ("V2", "74x132", 14, dict(p1="NEXT_n", p2="RC2", p3="OCLR", p4="OCLR", p5="OCLR", p6="OCLR_n", p9="OPEN", p10="LOCK_n", p8="HALF_n", p12="VCC", p13="VCC"))]
        return new
    return more


class Sim(C.J.Key):
    """RC2 は POR_RC と同じ時刻に立つ別の回路。故障は移さない。last は最後に作った 1 台（固着の試験で 2 つ目の灯を読む）。"""
    last = None
    def __init__(s, *a, **k): Sim.last = s; super().__init__(*a, **k)
    def put(s, net, x, who):
        super().put(net, x, who)
        if net == "POR_RC" and who == "ext" and "RC2" in s.v: super().put("RC2", x, "ext")


def lamp(s): return int(s.v["ERR"] or s.v.get("ERRX", 0))


def set_form(name): n = R.SET(R.L.BASE, wire(*FORMS[name])); R.L.Sim = R.K.Sim = I.CL.Sim = Sim; return n


def stuck(job):
    k, j = I.CL.stuck(job); s = Sim.last
    if lamp(s) and "異常の印" not in k: k = k.replace("誤ったまま次へ進む", "次へ進む") + "、異常の印あり（2 つ目の灯だけ）"
    return k, j


MARKED = ("異常の印", "書込み中", "正しく", "何も書かない")


def faults():
    set_form("65"); base = I.netlist(); res = {}
    for name in FORMS:
        n = set_form(name); nets = base + [a for a in I.netlist() if a not in base]
        with Pool(4, set_form, (name,)) as pool: got = {(a, x, t is None): k for k, (a, x, t, _) in pool.imap_unordered(stuck, I.table(nets), chunksize=4)}
        res[name] = {f"{'始' if b else '途'} {a}={'LH'[x]}": k for (a, x, b), k in got.items() if not any(w in k for w in MARKED)}; c = Counter(k for k in got.values())
        print(f"\n## 形 {name}（IC {n} 個）: 線 {len(nets)} 本、固着 {len(got)} 通り、印が出ないまま誤る {len(res[name])} 通り\n", flush=True)
        for k, x in c.most_common(): print(f"- {k}: {x}", flush=True)
        print("印が出ないもの:", "、".join(f"{a}〔{k}〕" for a, k in sorted(res[name].items())) or "無い", flush=True)
        for q in ("正しく書けた", "何も書かない"): add = sorted(f"{'始' if b else '途'} {a}={'LH'[x]}" for (a, x, b), k in got.items() if k == q and a not in base); print(f"足した線で「{q}」:", "、".join(add) or "無い", flush=True)


def boot(seed): s = Sim(seed, lambda a: OLD); return lamp(s)


if __name__ == "__main__":
    if "ops" in sys.argv:
        full = [*FORMS][-1]; n = set_form(full)
        with Pool(4, set_form, (full,)) as pool: print(f"形 {full}（IC {n} 個）: 電源投入の直後に異常の印 {sum(pool.map(boot, range(1, 201), chunksize=5))}/200", flush=True)
        R.K.set_form = lambda f: set_form(full); sys.argv = ["mark16.py", R.L.BASE]; R.K.main(); sys.exit()
    faults()
