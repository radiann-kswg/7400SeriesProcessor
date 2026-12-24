"""card.json の配線を、部品ごとに乱数の遅れ（2〜60 ns）を付けて動かす。J12 の先は pmem と EEPROM の簡単な模型。電圧は見ない。"""
import heapq, json, random, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "2026-12-23_pmem_sdp"))
from check_sdp import Eeprom, cell  # noqa: E402

CARD = json.loads((HERE / "card.json").read_text(encoding="utf-8"))
HALF = 15_259           # 32.768 kHz の半周期 [ns]
PULL = {"COL0", "COL1", "COL2", "COL3", "ROW6_n", "ROW7_n"}
FF = {"74x74": ((2, 3), (12, 11)), "74x174": ((3, 9), (4, 9), (6, 9), (11, 9), (13, 9), (14, 9)), "74x175": ((4, 9), (5, 9), (12, 9), (13, 9)),
      "74x273": tuple((d, 11) for d in (3, 4, 7, 8, 13, 14, 17, 18)), "74x163": ((7, 2), (9, 2), (10, 2)), "74x161": ((7, 2), (9, 2), (10, 2))}
CLOCKS = {"74x74": (3, 11), "74x174": (9,), "74x175": (9,), "74x273": (11,), "74x163": (2,), "74x161": (2,), "74x393": (1, 13), "74x193": (4, 5)}


def logic(part, g, q, up):
    """端子の値 g(n)、記憶 q、立上った端子の組 up から、出力を返す。負の番号は立下り。"""
    o = {}
    if part == "74x393":
        for i, (c, r, out) in enumerate(((1, 2, (3, 4, 5, 6)), (13, 12, (11, 10, 9, 8)))):
            if g(r): q[i] = 0
            elif -c in up: q[i] = (q[i] + 1) % 16
            o |= {p: q[i] >> b & 1 for b, p in enumerate(out)}
    elif part == "74x14":
        o = {y: 1 - g(a) for a, y in ((1, 2), (3, 4), (5, 6), (9, 8), (11, 10), (13, 12))}
    elif part == "74x156":
        i = g(13) + 2 * g(3)
        o = {y: 0 if g(1) and not g(2) and i == k else None for k, y in enumerate((7, 6, 5, 4))}
        o |= {y: 0 if not g(15) and not g(14) and i == k else None for k, y in enumerate((9, 10, 11, 12))}
    elif part == "74x153":
        i = g(14) + 2 * g(2)
        o = {7: 0 if g(1) else g((6, 5, 4, 3)[i])}
    elif part == "74x174":
        for i, (d, y) in enumerate(((3, 2), (4, 5), (6, 7), (11, 10), (13, 12), (14, 15))):
            if not g(1): q[i] = 0
            elif 9 in up: q[i] = g(d)
            o[y] = q[i]
    elif part == "74x175":
        for i, (d, y, n) in enumerate(((4, 2, 3), (5, 7, 6), (12, 10, 11), (13, 15, 14))):
            if not g(1): q[i] = 0
            elif 9 in up: q[i] = g(d)
            o[y], o[n] = q[i], 1 - q[i]
    elif part == "74x74":
        for i, (r, d, c, s, y, n) in enumerate(((1, 2, 3, 4, 5, 6), (13, 12, 11, 10, 9, 8))):
            if not g(r): q[i] = 0
            elif not g(s): q[i] = 1
            elif c in up: q[i] = g(d)
            o[y], o[n] = q[i], 1 - q[i]
    elif part == "74x273":
        for i, (d, y) in enumerate(((3, 2), (4, 5), (7, 6), (8, 9), (13, 12), (14, 15), (17, 16), (18, 19))):
            if not g(1): q[i] = 0
            elif 11 in up: q[i] = g(d)
            o[y] = q[i]
    elif part == "74x193":
        if g(14): q[0] = 0
        elif not g(11): q[0] = g(15) + 2 * g(1) + 4 * g(10) + 8 * g(9)
        elif 5 in up and g(4): q[0] = (q[0] + 1) % 16
        elif 4 in up and g(5): q[0] = (q[0] - 1) % 16
        o = {y: q[0] >> b & 1 for b, y in enumerate((3, 2, 6, 7))}
        o |= {12: int(not (q[0] == 15 and not g(5))), 13: int(not (q[0] == 0 and not g(4)))}
    elif part in ("74x161", "74x163"):       # 161 は 1 番が L の間、時計を待たずに 0
        if part == "74x161" and not g(1): q[0] = 0
        elif 2 in up:
            q[0] = 0 if not g(1) else g(3) + 2 * g(4) + 4 * g(5) + 8 * g(6) if not g(9) else (q[0] + 1) % 16 if g(7) and g(10) else q[0]
        o = {y: q[0] >> b & 1 for b, y in enumerate((14, 13, 12, 11))} | {15: int(q[0] == 15 and g(10))}
    elif part == "74x138":
        i = g(1) + 2 * g(2) + 4 * g(3)
        o = {y: int(not (g(6) and not g(4) and not g(5) and i == k)) for k, y in enumerate((15, 14, 13, 12, 11, 10, 9, 7))}
    elif part == "74x139":
        for e, a, b, ys in ((1, 2, 3, (4, 5, 6, 7)), (15, 14, 13, (12, 11, 10, 9))):
            o |= {y: int(not (not g(e) and g(a) + 2 * g(b) == k)) for k, y in enumerate(ys)}
    elif part == "74x11":
        o = {12: g(1) & g(2) & g(13), 6: g(3) & g(4) & g(5), 8: g(9) & g(10) & g(11)}
    elif part == "74x27":
        o = {12: 1 - (g(1) | g(2) | g(13)), 6: 1 - (g(3) | g(4) | g(5)), 8: 1 - (g(9) | g(10) | g(11))}
    elif part == "74x00":
        o = {3: 1 - (g(1) & g(2)), 6: 1 - (g(4) & g(5)), 8: 1 - (g(9) & g(10)), 11: 1 - (g(12) & g(13))}
    elif part == "74x08":
        o = {3: g(1) & g(2), 6: g(4) & g(5), 8: g(9) & g(10), 11: g(12) & g(13)}
    elif part == "74x02":
        o = {1: 1 - (g(2) | g(3)), 4: 1 - (g(5) | g(6)), 10: 1 - (g(8) | g(9)), 13: 1 - (g(11) | g(12))}
    elif part == "74x32":
        o = {3: g(1) | g(2), 6: g(4) | g(5), 8: g(9) | g(10), 11: g(12) | g(13)}
    elif part == "74x157":
        o = {y: 0 if g(15) else g(b if g(1) else a) for a, b, y in ((2, 3, 4), (5, 6, 7), (11, 10, 9), (14, 13, 12))}
    elif part == "74x245":
        o = {20 - a: g(a) if not g(19) else None for a in range(2, 10)}
        assert g(1)
    elif part == "74x541":
        o = {20 - a: g(a) if not g(1) and not g(19) else None for a in range(2, 10)}
    elif part == "74x688":
        o = {19: int(bool(g(1)) or any(g(p) != g(p + 1) for p in (2, 4, 6, 8, 11, 13, 15, 17)))}
    elif part != "74x4060":
        raise SystemExit(part)
    return o


class Sim:
    def __init__(s, seed, old=None, stuck=None, locked=True):
        s.rnd = random.Random(seed)
        s.t, s.n, s.heap = 0, 0, []
        s.ics = {c["ref"]: (c["part"], {int(k): v for k, v in c["pins"].items()}) for c in CARD["components"] if "part" in c}
        s.v = {n: s.rnd.getrandbits(1) for _, p in s.ics.values() for n in p.values()} | {"VCC": 1, "GND": 0}
        s.drv, s.fan, s.last, s.bump, s.fight, s.clash = {}, {}, {}, {}, {}, {}      # fight は続いた長さの最長、clash は合計
        s.stuck = stuck or {}
        s.q = {r: [s.rnd.getrandbits(4 if p in ("74x393", "74x161", "74x163", "74x193") else 1) for _ in range(8)] for r, (p, _) in s.ics.items()}
        for r, (_, p) in s.ics.items():
            for k, n in p.items():
                if n not in ("VCC", "GND", "NC"): s.fan.setdefault(n, []).append((r, k))
        s.delay = {(r, k): s.rnd.randint(2, 60) for r, (_, p) in s.ics.items() for k in p}
        for r, (p, _) in s.ics.items():       # 393 は中も順送りなので、下の桁から順に変わる
            if p == "74x393":
                for bits in ((3, 4, 5, 6), (11, 10, 9, 8)):
                    for lo, hi in zip(bits, bits[1:]): s.delay[r, hi] = s.delay[r, lo] + s.rnd.randint(1, 20)
        s.setup, s.hold, s.edge = 10**9, 10**9, {}
        s.log, s.watch, s.bad = [], set(), []
        # J12 の先
        s.run = s.rel = 0
        s.keys, s.col = set(), {}
        s.mem = [Eeprom({cell(i): (old or (lambda i: 0xFFFF))(i) >> sh & 255 for i in range(256)}, locked=locked) for sh in (0, 8)]
        s.busy = [0, 0]
        s.lbuf, s.oe = 1, 0
        s.adr_t = s.dat_t = s.we_seen = 0
        s.we_margin = 10**9
        for n, x in dict(OSC=0, POR_RC=0, RUN_K=1, RD_K=0, WR_K=1, RUN=0, LBUF_n=1).items(): s.put(n, x, "pmem" if n == "LBUF_n" else "ext")
        for r in s.ics: s.eval(r, ())
        s.cols()
        s.after(HALF, ("osc",)); s.after(500_000, ("ck4",))
        s.go(3_000_000); s.put("POR_RC", 1, "ext"); s.go(20_000_000)
        s.bad.clear(); s.fight.clear(); s.clash.clear()

    def after(s, d, job):
        s.n += 1; heapq.heappush(s.heap, (s.t + d, s.n, job))

    def put(s, net, x, who):
        """who が net に x を出す。None は離す。"""
        s.drv.setdefault(net, {})[who] = x
        vals = {y for y in s.drv[net].values() if y is not None}
        new = s.stuck.get(net, min(vals) if vals else 1)
        if len(vals) > 1: s.bump.setdefault(net, s.t)
        elif net in s.bump:
            d = s.t - s.bump.pop(net); s.fight[net] = max(s.fight.get(net, 0), d); s.clash[net] = s.clash.get(net, 0) + d
        if new == s.v.get(net): return
        s.v[net] = new
        s.last[net] = s.t
        if net in s.watch: s.log.append((s.t, net, new))
        if s.v["RUN_SW"] and (s.v["LOCK"] or not s.v["PWE_n"]) or s.run and not s.v["PWE_n"]: s.bad.append((s.t, net))
        ups = {}
        for r, k in s.fan.get(net, ()):
            ups.setdefault(r, []).append(k if new else -k)
        for r, ks in ups.items():
            s.margin(r, ks); s.eval(r, ks)
        if net.startswith("ROW"): s.cols()
        if net in ("LOE_n", "PWE_n", "RUN_SW") or net[:2] in ("LA", "PD") and net[2:].isdigit(): s.pmem(net)

    def margin(s, r, ks):
        part, pin = s.ics[r]
        for d, c in FF.get(part, ()):
            if c in ks:
                s.edge[r, c] = s.t
                if s.t > 4_000_000 and pin[d] not in ("VCC", "GND"): s.setup = min(s.setup, s.t - s.last.get(pin[d], -10**9))
            if d in ks or -d in ks:
                if s.t > 4_000_000: s.hold = min(s.hold, s.t - s.edge.get((r, c), -10**9))

    def eval(s, r, ks):
        part, pin = s.ics[r]
        for k, x in logic(part, lambda n: s.v[pin[n]], s.q[r], ks).items():
            if pin[k] != "NC" and pin[k] != "OSC": s.after(s.delay[r, k], ("out", r, k, x))

    def cols(s):
        """押しているキーをたどって、L の行につながる列を求める（回り込みも出る）。"""
        low = {f"ROW{i}_n" for i in range(6) if s.v.get(f"ROW{i}_n") == 0}
        seen = set(low)
        while True:
            more = {y for i in s.keys for x, y in ((f"ROW{i >> 2}_n", f"COL{i & 3}"), (f"COL{i & 3}", f"ROW{i >> 2}_n")) if x in seen} - seen
            if not more: break
            seen |= more
        for i in range(4):
            if s.col.get(i) != (x := int(f"COL{i}" not in seen)): s.col[i] = x; s.put(f"COL{i}", x, "ext")

    # ---- J12 の先。受け渡しの遅れは 0.8〜4.3 us
    def pmem(s, net):
        want = int(s.v["LOE_n"] or s.run)
        if want != s.lbuf:
            s.lbuf = want; s.rel += 1
            if want: s.put("LBUF_n", 1, "pmem")
            else: s.oe = 1
            s.after(s.rnd.randint(800, 4300), ("bus", s.rel, want))
        if net[:2] == "LA": s.adr_t = s.t
        if net[:2] == "PD": s.dat_t = s.t
        s.chips()

    def chips(s):
        oe = s.oe
        we = s.v["PWE_n"] | s.v["LBUF_n"] if s.lbuf == 0 else 1
        adr = cell(sum(s.v[f"LA{i}"] << i for i in range(8)))
        if we != getattr(s, "we", 1):
            s.we_margin = min(s.we_margin, s.t - (s.dat_t if we else s.adr_t)); s.we_t = s.t; s.we_seen += 1 - we
        s.we = we
        for i, m in enumerate(s.mem):
            t = s.t / 1000
            if m.load and t - m.last > 150: m.finish(); s.busy[i] = int(m.last * 1000) + 10_150_000; s.after(max(0, s.busy[i] - s.t) + 1, ("mem",))
            if m.busy and s.t > s.busy[i]: m.busy = False
            dq = sum(s.v[f"PD{8 * i + b}"] << b for b in range(8))
            n = len(m.load)
            m.step(t, adr, dq, we, oe, 0)
            if len(m.load) > n: s.after(150_001, ("mem",))
            x = m.cells.get(adr, 255)
            if m.busy: x ^= 0xC0                  # 書いている間は D7 が反転、D6 が入れ替わる
            for b in range(8): s.put(f"PD{8 * i + b}", None if oe or not we else x >> b & 1, "mem")

    def go(s, d):
        end = s.t + d
        while s.heap and s.heap[0][0] <= end:
            s.t, _, job = heapq.heappop(s.heap)
            if job[0] == "out":
                r, k, x = job[1:]
                part, pin = s.ics[r]
                s.put(pin[k], logic(part, lambda n: s.v[pin[n]], s.q[r], ())[k], r)
            elif job[0] == "osc":
                s.put("OSC", 1 - s.v["OSC"], "ext"); s.after(HALF, ("osc",))
            elif job[0] == "ck4":                 # 命令 1 個ぶん。実行中と停止だけを見る
                if s.run != s.v["RUN_SW"]: s.run = s.v["RUN_SW"]; s.put("RUN", s.run, "ext"); s.pmem("RUN")
                s.after(s.rnd.randint(200_000, 300_000), ("ck4",))
            elif job[0] == "mem": s.chips()
            elif job[0] == "bus" and job[1] == s.rel:
                if job[2]: s.oe = 0
                else: s.put("LBUF_n", 0, "pmem")
                s.chips()
        s.t = end

    # ---- 操作
    def num(s, name, w): return sum(s.v[f"{name}{i}"] << i for i in range(w))

    def set_keys(s, keys): s.keys = set(keys); s.cols()

    def bounce(s, a, b):
        """a から b へ、5 ms 以内の揺れをはさんで変わる。"""
        for _ in range(s.rnd.randint(0, 6)):
            s.set_keys(b); s.go(s.rnd.randint(20_000, 400_000)); s.set_keys(a); s.go(s.rnd.randint(20_000, 400_000))
        s.set_keys(b)

    def press(s, *keys, hold=None):
        s.bounce(set(), set(keys)); s.go(hold or s.rnd.randint(25, 90) * 1_000_000)
        s.bounce(set(keys), set()); s.go(s.rnd.randint(25, 40) * 1_000_000)

    def switch(s, run=None, write=None):
        if run is not None: s.put("RUN_K", 1 - run, "ext")
        if write is not None:
            s.put("RD_K", 1, "ext"); s.put("WR_K", 1, "ext"); s.go(500_000)
            s.put("WR_K" if write else "RD_K", 0, "ext")
        s.go(20_000_000)

    def load(s, la, ld):
        """番地と入力語を直に入れる（キーの試験を省くとき）。"""
        for r, x, w in (("U17", la, 4), ("U18", la >> 4, 4)): s.q[r][0] = x & 15; s.eval(r, ())
        for r, x in (("U15", ld), ("U16", ld >> 8)): s.q[r][:8] = [x >> b & 1 for b in range(8)]; s.eval(r, ())
        s.go(1000)

    def fault(s, net, x):
        s.stuck[net] = x; s.put(net, None, "fault")

    def word(s, a):
        return sum(m.cells[cell(a)] << sh for m, sh in zip(s.mem, (0, 8)))
