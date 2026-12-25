"""最後の組の読み返しから、番地を進めるまでの間の故障（机上の模型。審査前）。Codex の 2026-12-25 09:56・10:02 の反例の再現と、別の形の比較。

    python3 -B last_step.py quick [形 …]    Codex が挙げた線だけ（形 1 つに約 1 分）
    python3 -B last_step.py [形 …]          全部の線（4 コアで形 1 つに約 40 分）。記録は LOG に足し、途中からやり直せる
    python3 -B last_step.py cut [形 …]      1 語の途中の 60 通りの時刻で、LOCK を 3 ms だけ L にする（形 1 つに約 10 分）
    python3 -B last_step.py normal [形 …]   正常な操作と、片側の EEPROM が書けない 256 通り（mark16.py の同じ試験。約 25 分）

形はどれも watchx+mark16+rec+x+b3（53 個）に重ねる。足の番号は一次資料と一致（README 7 章）。
    53    足さない
    c54   Codex の 54 個: 完了の合図を、印の組でない・語が合っている・異常が無い、でも確かめる（NEXT_n）。74x32
    c55   Codex の 55 個: c54 に、U21 を最終段で止める RCO の反転（74x00）
    c55w  Codex の 10:02 の形: 同じ 74x00 で、最終段を W0・W1・GY3_n から判定する
    s55   この文書の案。74x32 を 74x4075（3 入力 OR 3 回路）、74x00 を 74x20（4 入力 NAND 2 回路）に替えて、IC の数は同じ 55:
          番地を進める合図 NEXT_n と、書込み中を消す合図 END2_n を、別のゲートで作る（1 本が L になっても、片方しか起きない）
          最終段は U21 の 4 本の出力から直に判定する（RCO も U26 も通らない）
    s56   s55 に、書込み中の長さを UPD で数える 74x161 を足す。15 周（7.8 ms × 15 ＝ 約 0.12 秒）を超えたら、次の照合で異常にする
    s57   s56 に AND を 1 個（74x08）足し、長すぎるときは照合の合図を待たず、異常の記憶 U22 のプリセットへも直に入れる
    s58   s57 に 74x151 を 1 個足し、記録（N8）が済んだ組をもう一度書き始めたら、書く前に異常にする。N17 は LOCK でなく WI_n で消す（LOCK が途中で切れても、数えが続く）
"""
import json, os, sys
from collections import Counter
from copy import deepcopy
from multiprocessing import Pool
from pathlib import Path
import mark16 as K
from mark16 import I, WI, Sim

BASE = "watchx+mark16+rec+x+b3"; FORMS = ("53", "c54", "c55", "c55w", "s55", "s56", "s57", "s58")
LOG = Path(os.environ.get("LAST_LOG", "last_step.log"))


def wire(form):
    def more(part):
        def put(ref, was, **now):
            pin = part[ref]["pins"]
            for k, n in now.items(): assert pin[k[1:]] in was, (ref, k, pin[k[1:]]); pin[k[1:]] = n
        put("U30", ("GND", "NC"), p12="EQL_n", p13="EQW_n", p11="DIFF")                    # 語が合っていない
        put("N13", ("GND", "NC"), p8="EQL_n", p9="EQW_n", p10="MATCH", p11="MATCH", p12="MARK", p13="LATE")      # 語の組なのに合っていない
        put("U22", ("NE",), p12="REJECT"); put("U14", ("DONE_n",), p5="NEXT_n", p12="NEXT_n" if form[0] == "c" else "END2_n")
        if form[0] == "c":
            new = [("N15", "74x32", 14, dict(p1="NE", p2="LATE", p3="REJECT", p4="ALL_n", p5="DIFF", p6="INVALID", p9="ERR", p10="DONE_n", p8="STOP_n", p12="INVALID", p13="STOP_n", p11="NEXT_n"))]
            if form != "c54": put("U21", ("VCC",), p7="COUNT")
            if form == "c55": new.append(("N16", "74x00", 14, dict(p1="RCO", p2="RCO", p3="COUNT", p4="GND", p5="GND", p9="GND", p10="GND", p12="GND", p13="GND")))
            if form == "c55w": new.append(("N16", "74x00", 14, dict(p1="W0", p2="W1", p3="NW", p4="NW", p5="NW", p6="WW", p9="GY3_n", p10="GY3_n", p8="GG", p12="WW", p13="GG", p11="COUNT")))
            return new
        put("U21", ("VCC",), p7="COUNT"); late = "GND" if form == "s55" else "LONG"
        new = [("N15", "74x4075", 14, dict(p1="NE", p2="LATE", p8=late, p9="REJECT", p3="DIFF", p4="ERR", p5="DONE_n", p6="NEXT_n", p11="DIFF", p12="ERR", p13="DONE_n", p10="END2_n")),
               ("N16", "74x20", 14, dict(p1="W0", p2="W1", p4="G0", p5="G1", p6="COUNT", p9="GND", p10="GND", p12="GND", p13="GND"))]
        if form != "s55": new.append(("N17", "74x161", 16, dict(p1="LOCK", p2="UPD", p3="GND", p4="GND", p5="GND", p6="GND", p7="VCC", p9="VCC", p10="VCC", p15="LONG")))
        if form in ("s57", "s58"):
            put("N7", ("PRE_n",), p11="PRE0_n"); new[1][3].update(p9="LONG", p10="LONG", p12="LONG", p13="LONG", p8="LONG_n")
            new.append(("N18", "74x08", 14, dict(p1="PRE0_n", p2="LONG_n", p3="PRE_n", p4="GND", p5="GND", p9="GND", p10="GND", p12="GND", p13="GND")))
        if form == "s58":                                                                  # 記録が済んだ組をもう一度書き始めたら、書く前に止める
            new[2][3].update(p1="WI_n", p7="LOCK"); new[3][3].update(p3="PRE1_n", p4="PRE1_n", p5="REP_n", p6="PRE_n", p9="G0", p10="LOCK", p8="GA")
            new.append(("N19", "74x151", 16, dict(p1="R3L", p2="R2L", p3="R1L", p4="GND", p12="GND", p13="GND", p14="GND", p15="GND", p11="GA", p10="G1", p9="W0", p7="S0", p6="REP_n")))
        return new
    return None if form == "53" else more


def set_form(form): return K.set_form(BASE, wire(form))


def base(seed, v, miss, a=0x35, old=0x2F00):
    """35h へ 1 語。最後の組だけ片側（miss）を書かせず、最後の PWE_n の立上りから 21.62 ms まで進める。"""
    s = Sim(seed, lambda i: v if i == a else old); s.load(a, v); s.switch(write=True); w0 = s.we_seen
    if miss is not None:
        chip = s.mem[miss]; step = chip.step; last = lambda: s.v["LOCK"] and s.v["G0"] and s.v["G1"]
        chip.step = lambda t, adr, dq, we, oe, y: step(t, adr, dq, 1 if last() else we, oe, y)
    s.set_keys({WI}); s.go(60_000_000)
    while not (s.we_seen - w0 == 12 and s.v["PWE_n"]): s.go(10_000); assert s.t < 400_000_000
    s.go(s.last["PWE_n"] + 21_620_000 - s.t)
    if miss is not None: del chip.step                                                    # 深い写しが元の部品を指さないように
    s.w0 = w0; return s


def after(s, net, x, ms, v, a=0x35):
    """線 net を x に、ms の間（0 なら最後まで）固定。300 ms 後の様子。番地は LA でなく計数器の LC で見る（LA は印の組で 00 になる）。"""
    if net: s.fault(net, x)
    if ms: s.go(ms * 1_000_000); (s.stuck.pop(net, None), s.put(net, None, "fault"))
    s.go(100_000_000 - ms * 1_000_000); s.set_keys(set()); s.go(200_000_000)
    la, w, err, lock, n = s.num("LC", 8), s.word(a), s.v["ERR"], s.v["LOCK"], s.we_seen - s.w0
    kind = (f"余分に書いた、語は{'正しい' if w == v else '違う'}" if n != 12 else "進んだ、語が違う" if la != a and w != v else "進んだ、語は正しい" if la == a + 1 else "番地が余分に動いた" if la != a else "進まない")
    return f"{kind}・{'異常の印' if err else '印なし、書込み中の灯が消えない' if lock else '印なし'}"


def job(j):
    form, net, miss, v, seed = j; out = {}
    b = CACHE.get((miss, v, seed)) or CACHE.setdefault((miss, v, seed), base(seed, v, miss))
    for x in (0, 1):
        for ms in (3, 0): out[f"{'LH'[x]}{ms}"] = after(deepcopy(b), net, x, ms, v)
    return j, out


CACHE = {}
def init(form): CACHE.clear(); set_form(form)


def run(form, nets, words):
    n = set_form(form); nets = nets or [x for x in I.netlist() if x != "OSC"]; nets = [x for x in nets if x in I.netlist()]
    done = {tuple(r[0]): r[1] for r in map(json.loads, LOG.read_text(encoding="utf-8").splitlines())} if LOG.exists() else {}
    jobs = [(form, x, m, v, s) for m in (None, 0, 1) for v, s in words for x in nets]; todo = [j for j in jobs if j not in done]
    with Pool(4, init, (form,)) as pool, LOG.open("a", encoding="utf-8") as f:
        for j, out in pool.imap_unordered(job, todo, chunksize=8): done[j] = out; f.write(json.dumps([j, out], ensure_ascii=False) + "\n"); f.flush()
    print(f"\n## 形 {form}（IC {n} 個）: 線 {len(nets)} 本、{4 * len(jobs)} 通り\n", flush=True)
    for miss in (None, 0, 1):
        c = {}
        for j in jobs:
            if j[2] != miss: continue
            for k, r in done[j].items(): c.setdefault(r, Counter())[f"{j[1]}={k[0]}{'（3 ms）' if k[1] == '3' else ''}"] += 1
        print("両側とも正しく書けた:" if miss is None else f"{('下位', '上位')[miss]}の側が最後の組を書いていない:")
        for r, x in sorted(c.items(), key=lambda a: -sum(a[1].values())):
            plain = sum(x.values()) > 60; print(f"- {r}: {sum(x.values())}" + ("" if plain else f"（{'、'.join(sorted(x))}）"))
        print(flush=True)


def cut(job):
    """1 語の始めから k×4 ms 後に、LOCK を 3 ms だけ L にする。もう一度書いた回数と、その後の様子。"""
    k, miss, seed = job; a, v = 0x35, 0xF935; s = Sim(seed, lambda i: v if i == a else 0x2F00); s.load(a, v); s.switch(write=True); w0 = s.we_seen
    if miss is not None:
        chip = s.mem[miss]; step = chip.step; chip.step = lambda t, adr, dq, we, oe, y: step(t, adr, dq, 1 if s.v["LOCK"] and s.v["G0"] and s.v["G1"] else we, oe, y)
    s.set_keys({WI}); s.go(4_000_000 * k + 1_000_000); s.fault("LOCK", 0); s.go(3_000_000); s.stuck.pop("LOCK"); s.put("LOCK", None, "fault")
    s.go(200_000_000); s.set_keys(set()); s.go(300_000_000); n = s.we_seen - w0
    return job, f"PWE_n の L {'12 回' if n == 12 else '12 回より少ない' if n < 12 else '12 回より多い'}・番地は{'進んだ' if s.num('LC', 8) == a + 1 else '進まない' if s.num('LC', 8) == a else '余分に進んだ'}・語は{'正しい' if s.word(a) == v else '違う'}・{'異常の印' if s.v['ERR'] else '印なし'}{'、書込み中の灯が消えない' if s.v['LOCK'] and not s.v['ERR'] else ''}"


QUICK = ["OK_L", "OK_H", "DONE_n", "PD9", "LD9", "NEXT_n", "END2_n", "STOP_n", "INVALID", "DIFF", "MATCH", "LATE", "REJECT", "RCO", "COUNT", "GY3_n", "LONG", "LONG_n", "PRE_n", "UP_n", "BCLR_n", "LOCK", "VZ_n"]

if __name__ == "__main__":
    args = sys.argv[1:]; forms = [a for a in args if a in FORMS] or list(FORMS)
    for form in forms:
        if "normal" in args:
            import types
            K.set_form = lambda f, _s=K.set_form, w=wire(form): _s(BASE, w); sys.argv = ["mark16.py", BASE]; print(f"\n# {form}"); K.main()
        elif "cut" in args:
            n = set_form(form); print(f"\n## 形 {form}（IC {n} 個）: 1 語の途中で LOCK が 3 ms だけ L\n", flush=True)
            with Pool(4, init, (form,)) as pool: got = pool.map(cut, [(k, m, s) for m in (None, 0, 1) for s in (7, 12) for k in range(60)], chunksize=2)
            for miss in (None, 0, 1):
                c = {}
                for (k, m, _), r in got:
                    if m == miss: c.setdefault(r, []).append(k * 4 + 1)
                print("両側とも書ける:" if miss is None else f"{('下位', '上位')[miss]}の側が最後の組を書けない:"); [print(f"- {r}: {len(x)}（{min(x)}〜{max(x)} ms）") for r, x in sorted(c.items(), key=lambda y: -len(y[1]))]
        else: run(form, QUICK if "quick" in args else None, [(0xF935, 7), (0xFB35, 12)] if "quick" in args else [(0xF935, 7)])
