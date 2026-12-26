"""SRAM の案の手順に、入れる場合の部品を全部（終わりの受け直し、7 線の止め、遅らせた消去、2 系統めの異常の印、受付の見張り）重ねて動かす（机上の模型。審査前、採用していない）。

    python3 -B accept.py          正常な操作、押し間違い、時計の停止と受付の線の固着（4 並列で約 10 分）
    （どちらも、後ろに形の名前を書くと、その形だけを試す）
    python3 -B accept.py stuck    線 1 本の固着を、受付の見張りの有無で比べる（4 並列で約 20 分）

土台は clear_late.py の「P・wait」（受け直し T8〜T10、7 線の止め M1・M2、遅らせた消去 T13）。その上に、設計側（Codex）の S3〜S7 を自分の配線表で足す。
    S3 74x21  IDLE2 = 許可の線 4 本が全部 H（S2 とは別に作る）、ARM2 = WRM AND ALLH AND IDLE2 AND 消し終わり（C2_n）AND 2 系統めが正常。U22 の 2 番（受付）へ
    S4 74x74  2 系統めの異常の記憶。ALT = 待機中に IDLE2 が L、RAIL = ERR_n が L になったことを別に覚える
    S5 74x32  BUSY2 = LOCK OR C2、CHECK2_n = BUSY2 OR IDLE2、LIGHT2 = ALT OR RAIL（2 つ目の灯）
    S6 74x74  WI_n の立上りで ARM2 と BCLR_n を覚える（受けられない時に押したか）
    S7 74x08  TAKEN = その 2 つの AND → S2 の 13 番（異常の記憶へ）。READY_ALT = TAKEN AND ALT_n → S3 の 13 番
形 take は設計側の配線のまま。形 take+rd は、S7 の空きで POR_n AND WRM を作って S6 の 4・10 番（プリセット）へ入れ、READ の位置では見張らないようにしたもの（IC は増えない）。
形 take+rd+q は、さらに S3 の 12 番を C2_n（消去の合図が出たか）から Q22_n（段が実際に 0 へ戻ったか）へ替えたもの。CLR_n か C2 が H に固着すると段が 1 のまま残り、次の 1 語を、書かずに「終わった」と見て番地を進めるため。IC は増えない。
形 take+rd+qc は、その 2 つの条件を S7 の残りの AND（12・13 番 → 11 番）で両方とも見るもの。+q だけだと、書込み中にもう一度来た WI を「受けられる状態だった」と数え、印なしで落とす。IC は増えない。
書込み中や、灯が消えて 7.8 ms 以内の WI の合図は、共通部の走査からは出ない見立て（README）。ここでは直に入れて試す。
"""
import sys
from collections import Counter
from multiprocessing import Pool
import clear_late as L

C, US, MS = L.C, L.US, L.MS; seq = C.W.seq
ALL = ("alarm", "take", "take+rd", "take+rd+q", "take+rd+qc"); FORMS = tuple(a for a in sys.argv[1:] if a in ALL) or ALL; GOOD = (1, 1, 0, 0)


def parts(form):
    if form in L.C.W.FORMS: return L.C.W.parts(form)                          # 集計に入れている形（受け直し・7 線の止めの前）
    if form.endswith("+qc"): ic = parts(form[:-3]); assert ic["S3"][1][12] == "C2_n" and ic["S7"][1].get(11, "NC") == "NC"; ic["S7"][1].update({12: "C2_n", 13: "Q22_n", 11: "CLEAN"}); ic["S3"][1][12] = "CLEAN"; return ic
    if form.endswith("+q"): ic = parts(form[:-2]); assert ic["S3"][1][12] == "C2_n"; ic["S3"][1][12] = "Q22_n"; return ic
    ic = L.parts("P", "late"); m = ic["M2"][1]; assert m[12] == m[13] == "GND" and ic["U22"][1][2] == "WRM" and ic["S2"][1][12] == ic["S2"][1][13] == "VCC"
    m.update({12: "WRM", 13: "ALLH", 11: "ARMED"}); ic["U22"][1][2] = "ARM2"; ic["S2"][1][12] = "CHECK2_n"
    ic["S3"] = ("74x21", {1: "LOE_n", 2: "LBUF_n", 4: "S_WOE_n", 5: "PWE_n", 6: "IDLE2", 9: "ARMED", 10: "IDLE2", 12: "C2_n", 13: "ALT_n", 8: "ARM2"})
    ic["S4"] = ("74x74", {1: "CHECK2_n", 2: "VCC", 3: "POR_n", 4: "VCC", 5: "ALT_n", 6: "ALT", 8: "RAIL", 9: "RAIL_n", 10: "VCC", 11: "POR_n", 12: "VCC", 13: "ERR_n"})
    ic["S5"] = ("74x32", {1: "LOCK", 2: "C2", 3: "BUSY2", 4: "BUSY2", 5: "IDLE2", 6: "CHECK2_n", 9: "ALT", 10: "RAIL", 8: "LIGHT2", 12: "GND", 13: "GND"})
    if form == "alarm": return ic
    pre = "SEE_n" if form == "take+rd" else "POR_n"
    ic["S6"] = ("74x74", {1: "VCC", 2: "ARM2", 3: "WI_n", 4: pre, 5: "ARMQ", 6: "NC", 8: "NC", 9: "FREEQ", 10: pre, 11: "WI_n", 12: "BCLR_n", 13: "VCC"})
    ic["S7"] = ("74x08", {1: "ARMQ", 2: "FREEQ", 3: "TAKEN", 4: "TAKEN", 5: "ALT_n", 6: "READY_ALT", 9: "GND", 10: "GND", 8: "NC", 12: "GND", 13: "GND"})
    if form == "take+rd": ic["S7"][1].update({9: "POR_n", 10: "WRM", 8: pre})
    ic["S2"][1][13] = "TAKEN"; ic["S3"][1][13] = "READY_ALT"; return ic


def bench(form, seed, lag=0):
    seq.parts = lambda: parts(form); seq.logic = C.W.logic; b = (L.C.W if form in L.C.W.FORMS else C).Bench(seed); b.d["D", 2] = lag; b.seen = {}; assert not alarm(b), (form, seed); return b


def alarm(b): return int(b.v["ERR"] or b.v.get("LIGHT2", 0))


def word(b): r = b.word(); return r[0], r[1], alarm(b), r[3]


def run(b): b.put("RUN", 1); b.put("RUNQ", 1); b.go(30 * MS); b.put("RUN", 0); b.put("RUNQ", 0); b.go(30 * MS)


def normal(job):
    """3 語、実行、1 語、READ の位置へ切り替えて戻し、1 語。余分なパルスの出た語と、PD のぶつかりも数える。"""
    form, seed, lag = job; b = bench(form, seed, lag); out = Counter(); extra = 0
    def one():
        nonlocal extra
        b.seen = {}; out[seq.name(word(b))] += 1; extra += any(len(t) > 2 * C.LINES[n] for n, t in b.seen.items())
    for _ in range(3): one()
    run(b); one(); b.put("WRM", 0); b.go(5 * MS); b.put("WRM", 1); b.go(5 * MS); one(); b.meet(); return out, extra, b.hit


def slip(job):
    """操作の順番の違い。返すのは（進んだ数・書いた数・印）と、続けて WRITE の位置で 1 語。"""
    form, what, seed = job; b = bench(form, seed); assert word(b) == GOOD; u, w = b.ups, b.writes
    if what == "READ の位置で WI": b.put("WRM", 0); b.go(5 * MS); b.key(); b.go(60 * MS); b.put("WRM", 1); b.go(5 * MS)
    elif what == "書込み中に READ へ切替": b.key(); b.go(2 * MS); b.put("WRM", 0); b.go(60 * MS); b.put("WRM", 1); b.go(5 * MS)
    elif what == "書込み中に WI": b.key(); b.go(2 * MS); b.key(); b.go(60 * MS)
    else: us = int(what.split()[1]); b.key(); L.until(b, "LOCK", 1); L.until(b, "LOCK", 0); b.go(us * US); b.key(); b.go(60 * MS)
    r = b.ups - u, b.writes - w, alarm(b); return job, r, word(b)


SLIPS = ("READ の位置で WI", "書込み中に READ へ切替", "書込み中に WI", *(f"書込み中の灯が消えて {us} us 後に WI" for us in (0, 1000, 6836, 8000, 14600)))


def stop(job):
    """書き終えた直後に時計が止まり、12 ms 後に WI、10 ms 後に戻る。返すのは（書いた数、番地が進んだ数、印）。"""
    form, seed, nets, us = job; b = bench(form, seed); b.key(); L.until(b, "Q22", 1); L.until(b, "CLR_n", 0); b.go(us * US)
    L.hold(b, nets); b.go(12 * MS); b.key(); b.go(10 * MS); L.free(b, nets); b.go(100 * MS); return job, (b.writes, b.ups, alarm(b))


def lost(job):
    """線 1 本を固定して 1 語。"""
    form, seed, (n, x) = job; b = bench(form, seed); b.fault(n, x); b.go(MS); return job, seq.name(word(b))


def stuck(job):
    """始めから、または書込みの途中から線 1 本を固定して 2 語。"""
    form, n, x, seed, mid = job; b = bench(form, seed)
    if mid: r = b.word((n, x, b.r.randint(0, 22 * MS))); r = r[0], r[1], alarm(b), r[3]
    else: b.fault(n, x); r = word(b)
    a = seq.name(r); return job, a if alarm(b) else f"{a}、次の語は{seq.name(word(b))}"


def table(fn, jobs, key, pool):
    got = pool.map(fn, jobs, chunksize=4)
    for k in dict.fromkeys(key(j) for j in jobs): print("-", *k, dict(Counter(r[1:] if len(r) > 2 else r[1] for r in got if key(r[0]) == k)), flush=True)


def main(pool):
    print("## 正常な操作（3 語・実行・1 語・READ へ切り替えて戻す・1 語、種 1〜60）", flush=True)
    for form in FORMS:
        own = sum(r not in (*seq.SHARED, "U19", "D") for r in parts(form))
        for lag in (0, 100): g = pool.map(normal, [(form, s, lag) for s in range(1, 61)], chunksize=2); print(f"- {form}（手順の IC {own} 個）、禁止の遅れ {lag} ns: {dict(sum((x[0] for x in g), Counter()))}、余分なパルス {sum(x[1] for x in g)} 語、PD のぶつかり {max(x[2] for x in g)} ns", flush=True)
    print("\n## 操作の順番の違い（種 1〜12。進んだ数・書いた数・印、続く 1 語〔進んだ・書いた・印・書込み中〕）", flush=True)
    table(slip, [(f, w, s) for w in SLIPS for f in FORMS for s in range(1, 13)], lambda j: j[1::-1], pool)
    print("\n## 書き終えた直後に時計が止まり、WI を押してから戻る（種 1〜12。書いた数・進んだ数・印）", flush=True)
    table(stop, [(f, s, n, us) for n in (("TICK",), L.CLOCKS) for us in (1, 75, 250) for f in FORMS for s in range(1, 13)], lambda j: ("・".join(j[2]), f"{j[3]} us 後", j[0]), pool)
    print("\n## 受付の線の固着（種 1〜12、1 語）", flush=True)
    table(lost, [(f, s, x) for x in (("WI_n", 1), ("C2_n", 0), ("ALT_n", 0), ("ARM2", 0), ("BCLR_n", 0), ("SEE_n", 0), ("WRM", 0)) for f in FORMS for s in range(1, 13) if x[0] != "SEE_n" or f.startswith("take+rd")], lambda j: (f"{j[2][0]}={'LH'[j[2][1]]}", j[0]), pool)


def main_stuck(pool):
    for form in (FORMS if FORMS != ALL else ("watch", "alarm", "take+rd", "take+rd+qc")):
        ic = parts(form); nets = sorted({n for r, (_, p) in ic.items() if r not in (*seq.SHARED, "U19", "D") for n in p.values()} | {"END_n", "UP_n", "BCLR_n"}); nets = [n for n in nets if n not in ("VCC", "GND", "NC", "RUN", "RUNQ", "RUNX", "FZ_n", "RDY2", "WRM", "G0", "G1", "W0", "W1")]
        for mid, seeds in ((0, 3), (1, 9)):
            got = pool.map(stuck, [(form, n, x, s, mid) for n in nets for x in (0, 1) for s in range(seeds)], chunksize=4); c = {}
            for (_, n, x, *_), k in got: c.setdefault(k, {}).setdefault(f"{n}={'LH'[x]}", 0); c[k][f"{n}={'LH'[x]}"] += 1
            print(f"\n## {form}、{'途中から' if mid else '始めから'}: 線 {len(nets)} 本、L・H × 種 {seeds}\n", flush=True)
            for k, x in sorted(c.items(), key=lambda a: -len(a[1])): print(f"- {k}: {len(x)} 通り・{sum(x.values())} 回（{'、'.join(x)}）", flush=True)


if __name__ == "__main__":
    with Pool(4) as pool: (main_stuck if "stuck" in sys.argv else main)(pool)
