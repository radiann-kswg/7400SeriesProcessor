"""SRAM の案のローダで、1 語を 3 回送って pmem の側に書かせる手順の回路の下書き（机上の模型。審査前、採用していない）。

    python3 -B seq.py            足す IC の一覧、正常な 1 語 400 回、線 1 本の固着（始めから・途中から）。約 9 分

足の番号は模型の中の割り当てで、照合済みの端子表から取ったものではない。線の名前・向き・位相は、手順の試験（../2026-12-22_cutoff_fault/check_fault.mjs の STEPS）に合わせた仮のもの。
しくみ: 74x164 を 3 個つないだ 24 段に、P1 の立上りごとに 1 を詰める。各段は 1 度だけ 0 → 1 に変わるので、「a 段から b 段の手前まで H」は Qa XOR Qb で作れて、ひげが出ない。
待ちは、2 個めの 164 の 2 つめの直列入力に「記録できた」を入れるだけ（来るまで 1 が進まない）。始めは、P からの戻り 2 本が H であることを T1 の直列入力で確かめる（Q1 が立った後は見ない）。終わりは Q22 と「書けた」の両方。
pmem の側（P）はふるまいだけの模型で、回路ではない: TK を 3 回数えて値を見る・記録を返す・手順の並びが STEPS と同じなら「書けた」、違えば「異常」を返す。
"""
import heapq, random, sys
from collections import Counter
from pathlib import Path
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE.parent / "2026-12-23_loader"))
import sim_loader                                                          # noqa: E402

OSC = 15_259                                                               # 32.768 kHz の半周期（ns）
XORS = [("Q2", "Q3", "TKA"), ("Q4", "Q5", "TKB"), ("TKA", "TKB", "TKC"), ("Q6", "Q7", "TKD"),       # TK = 3 つの区間の XOR
        ("TKC", "TKD", "TK"), ("Q9", "Q10", "GRANT"), ("Q11", "Q20", "PROBE"), ("Q12", "Q21", "PWE"),
        ("Q13", "Q19", "TRACK"), ("Q14", "Q18", "FIRE"), ("Q1", "Q8", "LOE"), ("GND", "GND", "NC")]
SEQ = ("INIT_n", "GRANT", "PROBE", "PWE_n", "TRACK", "FIRE")
IDLE = (0, 0, 0, 1, 0, 0)


def parts():
    q = lambda k: {p: f"Q{k + i}" for i, p in enumerate((3, 4, 5, 6, 10, 11, 12, 13))}
    ic = {"T1": ("74x164", {1: "REST_A", 2: "REST_B", 8: "P1", 9: "CLR_n"} | q(1)), "T2": ("74x164", {1: "Q8", 2: "LOG", 8: "P1", 9: "CLR_n"} | q(9)), "T3": ("74x164", {1: "Q16", 2: "VCC", 8: "P1", 9: "CLR_n"} | q(17))}
    for i in range(3): ic[f"T{4 + i}"] = ("74x86", {p: n for (a, b, y), ps in zip(XORS[4 * i:], ((1, 2, 3), (4, 5, 6), (9, 10, 8), (12, 13, 11))) for p, n in zip(ps, (a, b, y))})
    ic["T7"] = ("74x04", {1: "PWE", 2: "PWE_n", 3: "LOE", 4: "LOE_n", 5: "RCO", 6: "RCO_n", 9: "LOG_n", 8: "LOG", 11: "Q22", 10: "Q22_n", 13: "P1", 12: "TICK"})
    ic["U30"] = ("74x32", {1: "OK_n", 2: "Q1", 3: "REST_A", 4: "RUN", 5: "RUNQ", 6: "RUNX", 9: "OK_n", 10: "Q22_n", 8: "DONE_n", 12: "LOG_n", 13: "Q1", 11: "REST_B"})
    ic["U24"] = ("74x08", {1: "VCC", 2: "VCC", 3: "FZ_n", 4: "VCC", 5: "LBUF_n", 6: "RDY2", 9: "LOCK", 10: "ERR_n", 8: "CLR_n", 12: "FAULT_n", 13: "RCO_n", 11: "PRE_n"})
    ic["U21"] = ("74x161", {1: "POR_n", 2: "UPD", 3: "GND", 4: "GND", 5: "VCC", 6: "GND", 7: "VCC", 9: "LOCK", 10: "ERR_n", 11: "G1", 12: "G0", 13: "W1", 14: "W0", 15: "RCO"})
    ic["U22"] = ("74x74", {1: "BCLR_n", 2: "WRM", 3: "WI_n", 4: "VCC", 5: "LOCK", 6: "LOCK_n", 13: "POR_n", 12: "GND", 11: "GND", 10: "PRE_n", 9: "ERR", 8: "ERR_n"})
    # 共通部にある IC の空き。IC は増えない: U8 の空いた FF（UPD で取り込む）で DONE_n を 1 周ぶん保ってから LOCK を消す
    ic["U8"] = ("74x273", {1: "POR_n", 11: "UPD", 13: "DONE_n", 12: "END_n"} | {p: "GND" for p in (3, 4, 7, 8, 14, 17, 18)} | {p: "NC" for p in (2, 5, 6, 9, 15, 16, 19)})
    ic["U14"] = ("74x08", {1: "GND", 2: "GND", 3: "NC", 4: "RI_n", 5: "DONE_n", 6: "UP_n", 9: "GND", 10: "GND", 8: "NC", 12: "END_n", 13: "POR_n", 11: "BCLR_n"})
    return ic


SHARED = ("U8", "U14")


def logic(part, g, q, up):
    if part == "74x164":
        if not g(9): q[:] = [0] * 8
        elif 8 in up: q[:] = [g(1) & g(2)] + q[:7]
        return dict(zip((3, 4, 5, 6, 10, 11, 12, 13), q))
    if part == "74x86": return {3: g(1) ^ g(2), 6: g(4) ^ g(5), 8: g(9) ^ g(10), 11: g(12) ^ g(13)}
    if part == "74x04": return {y: 1 - g(a) for a, y in ((1, 2), (3, 4), (5, 6), (9, 8), (11, 10), (13, 12))}
    return sim_loader.logic(part, g, q, up)


def want():
    """STEPS を TICK の立上りで見た並び。記録を待つ分（INIT_n だけ H）は長さを見ない。"""
    h = (1, 0, 0, 1, 0, 0); s = dict(zip(SEQ, h)); out = [h]
    for step in ({"GRANT": 1}, {"GRANT": 0}, {"PROBE": 1}, {"PWE_n": 0}, {"TRACK": 1}, {"FIRE": 1}, {}, {}, {}, {"FIRE": 0}, {"TRACK": 0}, {"PROBE": 0}, {"PWE_n": 1}): s |= step; out.append(tuple(s.values()))
    return out


class Bench:
    def __init__(s, seed, bad_word=False, mute=""):
        s.r = random.Random(seed); s.ic = parts(); s.t = s.n = 0; s.h = []; s.stuck = {}; s.bad_word, s.mute = bad_word, mute
        s.v = {n: s.r.getrandbits(1) for _, p in s.ic.values() for n in p.values()} | {"VCC": 1, "GND": 0}; s.fan = {}
        s.q = {r: [s.r.getrandbits(4 if p == "74x161" else 1) for _ in range(8)] for r, (p, _) in s.ic.items()}
        for r, (_, p) in s.ic.items():
            for k, n in p.items(): s.fan.setdefault(n, []).append((r, k))
        s.d = {(r, k): s.r.randint(2, 60) for r, (_, p) in s.ic.items() for k in p}
        s.ups = s.tk = s.ok = s.seqbad = 0; s.trace = []; s.sent = []; s.p_on = False; s.ticks = []; s.last = {}; s.width = {}; s.writes = 0; s.cnt = 0
        for n, x in dict(P1=0, UPD=1, POR_n=0, WI_n=1, RI_n=1, WRM=1, RUN=0, RUNQ=0, LBUF_n=1, LOG_n=1, OK_n=1, FAULT_n=1).items(): s.put(n, x)
        for r in s.ic: s.eval(r, ())
        s.at(OSC, ("osc",)); s.go(5_000_000); s.put("POR_n", 1); s.go(20_000_000)

    def at(s, d, j): s.n += 1; heapq.heappush(s.h, (s.t + d, s.n, j))

    def eval(s, r, up):
        part, pin = s.ic[r]
        for k, x in logic(part, lambda n: s.v[pin[n]], s.q[r], up).items():
            if pin.get(k, "NC") != "NC": s.at(s.d[r, k], ("out", r, k))

    def put(s, net, x):
        x = s.stuck.get(net, x)
        if x == s.v.get(net): return
        s.v[net] = x; ups = {}; s.width.setdefault(net, []).append(s.t - s.last.get(net, 0)); s.last[net] = s.t
        for r, k in s.fan.get(net, ()): ups.setdefault(r, []).append(k if x else -k)
        for r, u in ups.items(): s.eval(r, u)
        s.pmem(net, x)

    def pmem(s, net, x):
        """P のふるまい。線は LOE_n・TK・Q3・Q5（どの値か）・Q8（記録の要求）・SEQ・TICK を受け、LOG_n・OK_n・FAULT_n を返す。"""
        v = s.v
        if net == "UP_n" and x and s.t > 25_000_000: s.ups += 1
        if net == "INIT_n" or net == "Q1":
            if not v["Q1"]: s.tk = 0; s.sent = []; s.trace = []; s.p_on = False; s.back(); return
        if not v["Q1"]: return
        if net == "TK" and x: s.sent.append(v["Q3"] + 2 * v["Q5"])
        if net == "Q8" and x:
            if s.sent == [0, 1, 3] and not s.bad_word: s.reply("LOG_n", "記録")
            else: s.reply("FAULT_n", "")
        if net == "TICK" and x and not v["LOG_n"]:
            now = (v["Q1"],) + tuple(v[n] for n in SEQ[1:])
            if s.trace or now != (1, 0, 0, 1, 0, 0): s.trace.append(now)
            if s.trace and len(s.trace) == len(want()) - 1:
                if s.trace == want()[1:]: s.writes += 1; s.reply("OK_n", "結果")
                else: s.seqbad += 1; s.reply("FAULT_n", "")

    def reply(s, net, name):
        if name != s.mute or not name: s.at(s.r.randint(1_000, 8_000_000), ("ret", net, s.epoch()))

    def epoch(s): return s.cnt

    def back(s):
        s.cnt += 1
        for n in ("LOG_n", "OK_n", "FAULT_n"): s.put(n, 1)

    def go(s, d):
        end = s.t + d
        while s.h and s.h[0][0] <= end:
            s.t, _, j = heapq.heappop(s.h)
            if j[0] == "osc":                                              # P1 = 4 分周、UPD = 256 分周（1 周 7.8 ms）
                s.at(OSC * 4, ("osc",)); s.put("P1", 1 - s.v["P1"]) if "P1" not in s.stuck else None
                s.c = getattr(s, "c", 0) + 1
                if s.c % 128 == 0: s.put("UPD", 0)
                if s.c % 128 == 4: s.put("UPD", 1)
            elif j[0] == "out": part, pin = s.ic[j[1]]; s.put(pin[j[2]], logic(part, lambda n: s.v[pin[n]], s.q[j[1]], ())[j[2]])
            elif j[0] == "ret" and j[2] == s.cnt: s.put(j[1], 0)
        s.t = end

    def fault(s, net, x): s.stuck[net] = x; s.put(net, x)

    def key(s): s.put("WI_n", 0); s.go(s.r.randint(20_000, 60_000)); s.put("WI_n", 1)

    def word(s, inject=None):
        u, w = s.ups, s.writes; s.go(s.r.randint(0, 16_000_000)); s.key()
        if inject: s.go(inject[2]); s.fault(*inject[:2])
        s.go(60_000_000)
        if s.v["LOCK"] and not s.v["ERR"]: s.go(240_000_000)              # 時間切れ（最長 約 86 ms）まで待つ
        return s.ups - u, s.writes - w, s.v["ERR"], s.v["LOCK"]


def name(r):
    up, wr, err, lock = r
    if err: return "止まる（異常の印）" if not up else "番地が進んで、異常の印"
    if up == 1 and wr == 1 and not lock: return "正しく書けて次へ"
    if up and not wr: return "書いていないのに次へ（印なし）"
    if up > 1: return "番地が余分に進む（印なし）"
    return "書けたが次へ進まない（印なし）" if wr else "何も書かない（印なし）"


def main():
    ic = parts(); own = [r for r in ic if r not in SHARED]
    print(f"IC {len(own)} 個: " + "、".join(f"{r} {ic[r][0]}" for r in own) + "\n（U8・U14 は共通部の空き）\n")
    ok = Counter(); narrow = 10**9
    for seed in range(200):
        b = Bench(seed); b.width.clear()
        for _ in range(2): ok[name(b.word())] += 1
        narrow = min([narrow] + b.width.get("UP_n", [])[1::2] + b.width.get("DONE_n", [])[1::2])
    print(f"正常な 1 語 400 回: {dict(ok)}。番地を進める合図（UP_n・DONE_n の L）の最短 {narrow / 1000:.1f} us")
    for k, kw in (("値が合わない", dict(bad_word=True)), ("記録が返らない", dict(mute="記録")), ("結果が返らない", dict(mute="結果"))): print(f"{k}: {dict(Counter(name(Bench(i, **kw).word()) for i in range(40)))}")
    nets = sorted({n for r in own for n in ic[r][1].values()} | {"END_n", "UP_n", "BCLR_n"} - {"x"}); nets = [n for n in nets if n not in ("VCC", "GND", "NC", "RUN", "RUNQ", "RUNX", "FZ_n", "RDY2", "LBUF_n", "WRM", "G0", "G1", "W0", "W1")]
    for when in ("始めから", "途中から"):
        c = {}
        for n in nets:
            for x in (0, 1):
                got = set()
                for seed in range(3 if when == "始めから" else 9):
                    b = Bench(seed)
                    if when == "始めから": b.fault(n, x); r = b.word()
                    else: r = b.word((n, x, b.r.randint(0, 22_000_000)))
                    k = name(r)
                    if k in ("正しく書けて次へ", "何も書かない（印なし）"):       # 気づくか。もう 1 語
                        k2 = name(b.word()); k = k if k == k2 else f"{k}、次の語は{k2}"
                    got.add(k)
                for k in got: c.setdefault(k, []).append(f"{n}={'LH'[x]}")
        print(f"\n## 線 {len(nets)} 本の固着（{when}、L・H の {2 * len(nets)} 通り。場面ごとに数えるので重なる）\n")
        for k, x in sorted(c.items(), key=lambda a: -len(a[1])): print(f"- {k}: {len(x)}（{'、'.join(x)}）")


if __name__ == "__main__": main()
