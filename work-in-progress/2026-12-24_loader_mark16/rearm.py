"""WI キーを離したことを、走査とは別の接点で確かめてから、次の書込みを受ける形（机上の模型。審査前、採用していない）。

    python3 -B rearm.py [58 | r62 …]       書き終えて WI を押したままの間に、線 1 本が化ける場合を全部の線で（4 コアで形 1 つに約 35 分）
    python3 -B rearm.py keys               離している時間を変えた 2 回押しと、足した線の始めからの固着（r62、約 3 分）
    python3 -B rearm.py ops                正常な操作と、片側が書けない 256 通り（r62、約 8 分）
    python3 -B rearm.py cut                1 語の途中で LOCK が 3 ms だけ L（last_step.py cut と同じ試し方。r62）

Codex の 2026-12-25 15:57 の試案 5（設計枝 78ecd0e の release.md）は、離したことも走査から読むので、COL1・ROW4_n が 24 ms H になると「離した」と見誤る。
r62 = last_step.py の s58（58 個）に 4 個。WI のキーを 2 回路の品（走査の a 接点と、GND へ落とす別の b 接点。b の側が REL_n）に替える:
    A1 74x00  REQ = 走査の要求 REQ_n の反転、WI_n = NAND(REQ, OKW)、ARM = NAND(REL_n, DIS)、DIS = NAND(ARM, LOCK_n)
              ARM は「離した」の記憶。REL_n の L で立ち、書込みが始まる（LOCK_n の L）と消える
    A2 74x00  NOK = OKW の反転、DENY_n = NAND(REQ, NOK)（許していない要求は異常）、CLEAR_n = NAND(REQ, OKW)（記録の消去。WI_n とは別の出力）、VALID_n = SAMP の反転
    A3 74x08  異常の合図を U22.10 へまとめる。TAKE = OKW・WRM を U22.2 へ
    A4 74x02  BAD = LOCK と LOCK_n が両方 L（Codex の試案 3 と同じ。UPD で U8 の空きに取る）
    OKW = ARM・REL_n（N18 の空き）。要求の瞬間に REL_n が H（キーは押されている）でないと受けない。REL_n が L に固着すると、次に押したときに異常の印が出る
模型では、押した瞬間に両方の接点が切り替わる（2 つの接点のずれは入れていない。接点の揺れは、正常な操作の試験だけに入る）。足の番号は模型の中の割り当て。
"""
import sys
from collections import Counter
from copy import deepcopy
from multiprocessing import Pool
import last_step as L
from last_step import I, K, WI

MS = 1_000_000


class Sim(L.Sim):
    def __init__(s, *a, **k): super().__init__(*a, **k); s.put("REL_n", 0, "ext"); s.go(MS)

    def set_keys(s, keys): super().set_keys(keys); s.put("REL_n", int(WI in s.keys), "ext")


def wire(part):
    new = L.wire("s58")(part); by = {n[0]: n[3] for n in new}
    def put(d, k, was, now): assert d.get(k) == was, (k, d.get(k), was); d[k] = now
    u8, u10, u22 = (part[r]["pins"] for r in ("U8", "U10", "U22"))
    put(u10, "14", "WI_n", "REQ_n"); put(u8, "17", "GND", "BAD"); put(u8, "16", "NC", "SAMP"); put(u22, "2", "WRM", "TAKE"); put(u22, "10", "PRE_n", "TRIP_n")
    for r in ("N8", "N9"): put(part[r]["pins"], "15", "WI_n", "CLEAR_n")
    put(by["N17"], "p1", "WI_n", "CLEAR_n"); put(by["N18"], "p12", "GND", "ARM"); put(by["N18"], "p13", "GND", "REL_n"); by["N18"]["p11"] = "OKW"
    return new + [
        ("A1", "74x00", 14, dict(p1="REQ_n", p2="REQ_n", p3="REQ", p4="REQ", p5="OKW", p6="WI_n", p9="REL_n", p10="DIS", p8="ARM", p12="ARM", p13="LOCK_n", p11="DIS")),
        ("A2", "74x00", 14, dict(p1="OKW", p2="OKW", p3="NOK", p4="REQ", p5="NOK", p6="DENY_n", p9="REQ", p10="OKW", p8="CLEAR_n", p12="SAMP", p13="SAMP", p11="VALID_n")),
        ("A3", "74x08", 14, dict(p1="PRE_n", p2="DENY_n", p3="PRE2_n", p4="PRE2_n", p5="VALID_n", p6="TRIP_n", p9="OKW", p10="WRM", p8="TAKE", p12="GND", p13="GND")),
        ("A4", "74x02", 14, dict(p2="LOCK", p3="LOCK_n", p1="BAD", p5="GND", p6="GND", p8="GND", p9="GND", p11="GND", p12="GND"))]


def set_form(form):
    L.Sim = K.Sim = I.CL.Sim = L_SIM if form == "58" else Sim                  # 正常な操作の試験（check_loader）も、b 接点つきの Sim で動かす
    return SET(L.BASE, L.wire("s58") if form == "58" else wire)


def held(job):
    """35h の最後の書込みの合図から 21.62＋late ms に、WI を押したまま、線 net を x へ ms の間。late 17 は番地が 36h へ進んだ後。離してから中身を見る。"""
    form, net, x, ms, late, seed, v = job; b = CACHE.get(job[5:]) or CACHE.setdefault(job[5:], L.base(seed, v, None)); s = deepcopy(b); s.go(late * MS)
    assert not late or (s.we_seen, s.num("LC", 8), s.v["ERR"], s.v["LOCK"]) == (12, 0x36, 0, 0)
    s.fault(net, x); s.go(ms * MS); s.stuck.pop(net); s.put(net, None, "fault"); s.go((156 - ms) * MS); s.set_keys(set()); s.go(25 * MS); err = s.v["ERR"]
    kind = "35h が壊れた" if s.word(0x35) != v else "36h にも書いた" if s.word(0x36) != 0x2F00 else "書かない" if s.num("LC", 8) == 0x36 else "書かず、番地も進まない" if s.num("LC", 8) == 0x35 else "書かないが、番地がほかへ動いた"
    return job, f"{kind}・{'異常の印' if err else '印なし'}{'、書込み中の灯が消えない' if s.v['LOCK'] and not err else ''}"


CACHE = {}
def init(form): CACHE.clear(); set_form(form)


def pair(job):
    """35h と 36h へ、gap ms 離して 2 回押す。line があれば、始めからその線が x に固着。"""
    seed, gap, line, x = job; s = Sim(seed, lambda i: 0x2F00, {line: x} if line else None); s.load(0x35, 0xF935); s.switch(write=True)
    for p in (gap, 25): s.set_keys({WI}); s.go(127 * MS); s.set_keys(set()); s.go(p * MS)
    good = [s.word(a) == 0xF935 for a in (0x35, 0x36)]; return job, f"{s.we_seen // 12} 語（35h {'○' if good[0] else '×'}、36h {'○' if good[1] else '×'}）{'・異常の印' if s.v['ERR'] else '・印なし'}"


ADDED = ["REQ_n", "REQ", "WI_n", "REL_n", "ARM", "DIS", "OKW", "NOK", "DENY_n", "CLEAR_n", "SAMP", "VALID_n", "BAD", "PRE2_n", "TRIP_n", "TAKE"]


L_SIM, SET = L.Sim, K.set_form
if __name__ == "__main__":
    if "ops" in sys.argv: set_form("r62"); K.set_form = lambda f, _w=wire: SET(L.BASE, _w); sys.argv = ["mark16.py", L.BASE]; K.main(); sys.exit()
    if "keys" in sys.argv:
        with Pool(4, init, ("r62",)) as pool: got = pool.map(pair, [(s, g, None, 0) for g in (2, 4, 6, 8, 12, 16, 24, 32) for s in range(1, 13)] + [(s, 40, n, x) for n in ADDED for x in (0, 1) for s in (7, 12)])
        for g in sorted({j[1] for j, _ in got if not j[2]}): print(f"離している時間 {g} ms: {dict(Counter(r for j, r in got if j[1] == g and not j[2]))}", flush=True)
        for n in ADDED:
            for x in (0, 1): print(f"始めから {n}={'LH'[x]}: {dict(Counter(r for j, r in got if j[2:] == (n, x)))}", flush=True)
        sys.exit()
    if "cut" in sys.argv:
        with Pool(4, init, ("r62",)) as pool: got = pool.map(L.cut, [(k, None, s) for s in (7, 12) for k in range(60)], chunksize=2)
        for r, n in Counter(r for _, r in got).most_common(): at = [j[0] * 4 + 1 for j, q in got if q == r]; print(f"- {r}: {n}（{min(at)}〜{max(at)} ms）")
        sys.exit()
    for form in [a for a in sys.argv[1:] if a in ("58", "r62")] or ["58", "r62"]:
        n = set_form(form); nets = [x for x in I.netlist() if x != "OSC"]; jobs = [(form, x, v, ms, late, *w) for w in ((7, 0xF935), (12, 0xFB35)) for x in nets for v in (0, 1) for ms in (3, 24) for late in (0, 17)]
        with Pool(4, init, (form,)) as pool: got = pool.map(held, jobs, chunksize=16)
        print(f"\n## {form}（IC {n} 個）: 線 {len(nets)} 本、{len(jobs)} 通り（種 7・F935h と 種 12・FB35h）", flush=True)
        for late in (0, 17):
          c = {}; print(f"\n番地が進む{'後' if late else '前'}（21.62＋{late} ms）:\n")
          for j, r in got:
            if j[4] == late: c.setdefault(r, Counter())[f"{j[1]}={'LH'[j[2]]}（{j[3]} ms）"] += 1
          for r, x in sorted(c.items(), key=lambda a: -sum(a[1].values())): print(f"- {r}: {sum(x.values())}" + ("" if len(x) > 60 else f"（{'、'.join(f'{k}×{m}' if m > 1 else k for k, m in sorted(x.items()))}）"), flush=True)
