"""card.json の配線をそのまま動かして、確定した値だけが表示されることを確かめる。遅延と電気的な値は見ない。"""
import json, random
from pathlib import Path
C = json.loads((Path(__file__).resolve().parent / "card.json").read_text(encoding="utf-8"))
ICS = {c["ref"]: c for c in C["components"] if "part" in c}
R = {c["ref"]: c for c in C["components"] if c.get("kind") == "R"}
SER = [(f"XD{i}", f"HD{i}") for i in range(16)]       # 入力語の保持の出力の直列抵抗（手前, 先）。先を誰も出していなければ手前の値が出る
assert all(R[f"R{21+i}"]["pins"] == {"1": a, "2": b} for i, (a, b) in enumerate(SER))
# 7 セグメントの字形（0〜F）。前の下書きと独立に、消える棒で書く
OFF = dict(zip("0123456789ABCDEF", "g adefg cf ef ade be b defg - e d ab bcg af bc bcd".split()))
OFF = {k: set() if v == "-" else set(v) for k, v in OFF.items()}

class Board:
    def __init__(s, seed):
        s.rnd = random.Random(seed); s.q = {}; s.clk = {}; s.ext = {}; s.v = {"VCC": 1, "GND": 0}
        s.pull = {}
        for c in C["components"]:
            if c.get("kind") == "RN": s.pull.update({n: int(c["pins"]["1"] == "VCC") for k, n in c["pins"].items() if k != "1"})
        s.pull.update({"SHOW": 0, "INIT_n": 0, "WR": 0, "RUN": 1})
        for ref, a, b in (("R4", "SHOW", "GND"), ("R5", "INIT_n", "GND"), ("R6", "WR", "GND"), ("R3", "VCC", "RUN")): assert R[ref]["pins"] == {"1": a, "2": b}
    def outs(s, ref):
        c = ICS[ref]; p = c["pins"]; g = lambda n: s.v.get(p[str(n)], 1); t = c["part"]; o = {}
        if t == "74x574":
            q = s.q.setdefault(ref, [s.rnd.getrandbits(1) for _ in range(8)])
            if g(11) and not s.clk.get(ref, 1): q[:] = [g(i) for i in range(2, 10)]
            s.clk[ref] = g(11)
            if not g(1): o = {19 - i: q[i] for i in range(8)}
        elif t == "74x273":
            dq = {2: 3, 5: 4, 6: 7, 9: 8, 12: 13, 15: 14, 16: 17, 19: 18}; q = s.q.setdefault(ref, {k: s.rnd.getrandbits(1) for k in dq})
            if not g(1): q.update(dict.fromkeys(q, 0))
            elif g(11) and not s.clk.get(ref, 1): q.update({k: g(d) for k, d in dq.items()})
            s.clk[ref] = g(11); o = dict(q)
        elif t == "74x74":
            for k, (clr, d, ck, pre, q, qn) in enumerate(((1, 2, 3, 4, 5, 6), (13, 12, 11, 10, 9, 8))):
                key = (ref, k); s.q.setdefault(key, s.rnd.getrandbits(1)); assert g(pre)
                if not g(clr): s.q[key] = 0
                elif g(ck) and not s.clk.get(key, 1): s.q[key] = g(d)
                s.clk[key] = g(ck); o[q], o[qn] = s.q[key], 1 - s.q[key]
        elif t == "74x240":
            for oe, prs in ((1, ((2, 18), (4, 16), (6, 14), (8, 12))), (19, ((11, 9), (13, 7), (15, 5), (17, 3)))):
                if not g(oe): o |= {y: 1 - g(a) for a, y in prs}
        elif t == "74x154":
            i = g(23) + 2*g(22) + 4*g(21) + 8*g(20); en = not g(18) and not g(19)
            o = {(k + 1 if k < 11 else k + 2): int(not (en and i == k)) for k in range(16)}
        elif t == "74x541": o = {20 - a: g(a) for a in range(2, 10)} if not g(1) and not g(19) else {}
        elif t == "74x17": o = {y: 0 for a, y in ((1, 2), (3, 4), (5, 6), (9, 8), (11, 10), (13, 12)) if not g(a)}
        elif t == "74x14": o = {y: 1 - g(a) for a, y in ((1, 2), (3, 4), (5, 6), (9, 8), (11, 10), (13, 12)) if p[str(y)] != "OSC"}
        elif t == "74x138":
            i = g(1) + 2*g(2) + 4*g(3); en = not g(4) and not g(5) and g(6)
            o = {y: int(not (en and i == k)) for k, y in enumerate((15, 14, 13, 12, 11, 10, 9, 7))}
        elif t == "74x163":
            n = s.q.setdefault(ref, s.rnd.getrandbits(4)); assert g(1) and g(7) and g(10) and not any(map(g, (3, 4, 5, 6)))
            if g(2) and not s.clk.get(ref, 1): n = n + 1 & 15 if g(9) else 0
            s.clk[ref], s.q[ref] = g(2), n; o = {14: n & 1, 13: n >> 1 & 1, 12: n >> 2 & 1, 11: n >> 3}
        else: raise SystemExit(t)
        return {p[str(k)]: x for k, x in o.items() if p[str(k)] != "NC"}
    def set(s, **ext):
        s.ext.update(ext)
        for n in [n for n, x in s.ext.items() if x is None]: del s.ext[n]
        for _ in range(60):
            new, seen = {"VCC": 1, "GND": 0, **s.pull}, {}
            for ref in ICS:
                for n, x in s.outs(ref).items(): seen.setdefault(n, []).append(x)
            for n, xs in seen.items(): new[n] = min(xs)
            for a, b in SER:
                if a in seen and b not in seen: new[b] = new[a]
            new.update(s.ext)
            for c in C["components"]:
                if c.get("kind") == "DIODE" and new.get(c["pins"]["1"]) == 0 and c["pins"]["2"] in s.pull: new[c["pins"]["2"]] = 0
            if new == s.v:
                assert all(len(x) == 1 for n, x in seen.items()), {n: x for n, x in seen.items() if len(x) > 1}
                assert all((a in seen) != (b in seen) for a, b in SER), "保持した値を出している組が 1 つでない"
                return s
            s.v = new
        raise AssertionError("落ち着かない")
    def show(s):
        text = {}
        for _ in range(16):
            s.set(OSC=0); s.set(OSC=1); low = [k for k in range(6) if s.v.get(f"CC{k}") == 0]; assert len(low) <= 1
            for c in C["extra_connectors"]:
                if low and c["ref"].startswith("DS") and f"CC{low[0]}" in c["signals"]:
                    off = {x for x in "abcdefg" if not s.v[f"Q{x.upper()}"]}
                    text[int(c["ref"][2:])] = next(k for k, v in OFF.items() if v == off)
        return "".join(text[k] for k in sorted(text))
bits = lambda n, v, w: {f"{n}{i}": v >> i & 1 for i in range(w)}
def noise(b, rnd): b.set(**bits("LA", rnd.getrandbits(8), 8), **bits("PD", rnd.getrandbits(16), 16), **bits("LD", rnd.getrandbits(16), 16), WR=rnd.getrandbits(1))
def latch(b): b.set(SHOW=1); b.set(SHOW=0)
rnd = random.Random(115); held = 0
for seed in range(40):
    b = Board(seed); b.set(OSC=1, RUN=0, SHOW=0, INIT_n=0); noise(b, rnd); assert b.show() == ""
    latch(b); assert b.show() == "", "初期化中の SHOW で点灯"
    b.set(SHOW=1); b.set(INIT_n=1); assert b.show() == "", "SHOW が H のまま初期化を解いたら点灯"
    b.set(SHOW=0); noise(b, rnd); assert b.show() == "", "最初の SHOW の前に点灯"
    cases = [(17*v, 0x1111*v, 0x1111*(15 - v), v & 1) for v in range(16)] if seed == 0 else [(rnd.getrandbits(8), rnd.getrandbits(16), rnd.getrandbits(16), rnd.getrandbits(1)) for _ in range(12)]
    for la, pd, ld, wr in cases:
        b.set(**bits("LA", la, 8), **bits("PD", pd, 16), **bits("LD", ld, 16), WR=wr); b.set(SHOW=1); want = f"{la:02X}{ld if wr else pd:04X}"
        noise(b, rnd); assert b.show() == want, "SHOW が H の間の変化が出た"
        b.set(SHOW=0)
        assert b.show() == want, (want, b.show())
        for _ in range(4): noise(b, rnd); assert b.show() == want; held += 1       # 保護処理の通信に当たる変化
        b.set(RUN=1); assert b.show() == ""; b.set(RUN=0); assert b.show() == want
    b.set(**{n: None for n in ["SHOW", "INIT_n", "WR", *bits("LD", 0, 16)]}); assert b.show() == "", "J2 が抜けたのに点灯"
    b.set(INIT_n=1, SHOW=0); assert b.show() == ""
print(f"合格: 投入後は最初の SHOW まで消灯（初期化中の SHOW と、SHOW が H のままの解除を含む）、SHOW が H の間の変化も出ない、0〜F と乱数の計 {16 + 39*12} 組が一致、番地・データ・選択が動いても表示は不変（{held} 回）、RUN 中は消灯して停止後に戻る、J2 の抜けで消灯、出力の衝突と抜けなし")
