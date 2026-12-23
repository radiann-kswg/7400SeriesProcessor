"""書込みロック（SDP）付き EEPROM を pmem の SRAM の位置に置いたときの、部品・線 1 か所の故障の試験。

python -B check_sdp.py        全部（4 コアで約 25 分）
python -B check_sdp.py quick  番地・語 1 組だけ
python -B check_sdp.py session  3 回の順で書いて実行できる形に戻すまで（quick も付けられる）

SRAM のまま同じローダで 1 回だけ書く形を対照に置く。論理と順序だけで、電圧と波形は見ない。
"""
import sys
from collections import Counter
from multiprocessing import Pool

DT = 1.0            # 1 刻み [us]。1 組は 4 回の書込み × 4 刻み
T_BLC = 150.0       # AT28C64B 0270I: バイト間の上限 [us]
UNLOCK = ((0x1555, 0xAA), (0x0AAA, 0x55), (0x1555, 0xA0))
LOE_ON, FIRST = 2, 6
MARK, AGAIN, START = 0xF800, 0xF900, 0x1234  # 1 回目と 2 回目の印（どちらも HLT）と、00 番地の本来の語
SEE = 0xF900        # 印の読み返しで比べるビット。ローダの回路（../2026-12-23_loader/）に合わせる


class Sram:
    """WE_n が L の間は素通し。OE_n より WE_n が勝つ。"""
    busy = False

    def __init__(self, cells):
        self.cells = dict(cells)

    def step(self, t, adr, dq, we, oe, ce):
        if not we and not ce:
            self.cells[adr] = dq

    def finish(self):
        pass


class Eeprom:
    """立下りで番地、立上りで値を取る。OE_n=L・CE_n=H では受けない。
    anywhere: 先頭でなくても 3 回の並びがあれば解錠とみなす（甘い側の仮定）。
    late: 150 us を過ぎた書込みも受けるとみなす（資料は 150 us までしか保証しない）。"""
    def __init__(self, cells, anywhere=False, late=False, locked=True):
        self.cells, self.load, self.adr = dict(cells), [], None
        self.we, self.last, self.busy = 1, None, False
        self.anywhere, self.late, self.locked = anywhere, late, locked

    def step(self, t, adr, dq, we, oe, ce):
        if self.load and t - self.last > T_BLC and not self.late:
            self.finish()
        low = not we and not ce and oe
        if self.busy:
            self.we = 1
            return
        if low and self.we:
            self.adr, self.last = adr, t
        elif not low and not self.we:
            if oe:                          # OE_n が下がって切れた分は受けない
                self.load.append((self.adr, self.dq))
            self.last = t
        self.we, self.dq = int(not low), dq

    def finish(self):
        """時間切れ。並びが正しければ、続くバイトだけを書く。"""
        if not self.load:
            return
        starts = range(len(self.load)) if self.anywhere else (0,)
        hit = [i for i in starts if tuple(self.load[i:i + 3]) == UNLOCK]
        body = self.load[hit[0] + 3:] if hit else ([] if self.locked else self.load)
        for adr, dq in body:
            self.cells[adr] = dq
        self.load, self.busy = [], True


def bits(name, value, width, n):
    for i in range(width):
        n[f"{name}{i}"] = value >> i & 1


def num(n, name, width):
    return sum(n[f"{name}{i}"] << i for i in range(width))


UPPER = {8: 0, 9: 1, 10: 0, 11: 1, 12: 0}   # A8..A12 につなぐ PA の番号（いまの版は GND）


def cell(a, upper=True):
    return a | (sum((a >> UPPER[k] & 1) << k for k in UPPER) if upper else 0)


class Bench:
    """ローダ → J12 → pmem → メモリ 2 個。faults: 線の名前 → (値, 始まり, 終わり)。"""
    def __init__(self, kind, a, v, old, faults=(), stop=None, chip=None, nowire=False):
        self.kind, self.a, self.v = kind, a, v
        self.faults, self.stop = dict(faults), stop
        self.upper = kind == "eeprom" and not nowire
        make = (lambda c: Eeprom(c, **(chip or {}))) if kind == "eeprom" else Sram
        self.mem = [make({cell(i, self.upper): old(i) >> s & 255 for i in range(256)}) for s in (0, 8)]
        self.before = [dict(m.cells) for m in self.mem]
        self.read_ok = self.turn = 0
        self.time, self.k = 0.0, 0

    def tick(self, k, run=0, pc=0, phase=None):
        """k は故障の時刻の番号。phase=(手順, 0..3) で書込み、None で読出し。"""
        n, f = {}, self.faults

        def put(name, value):
            if name in f:
                x, t0, t1 = f[name]
                if t0 <= k < t1:
                    value = x
            n[name] = value
            return value

        step, part = phase if phase else (3, 3)
        q0, q1 = put("Q0", step & 1), put("Q1", step >> 1)
        even, odd, first, sel = (put("EVEN", 1 - q0), put("ODD", q0),
                                 put("FIRST", int(not (q0 or q1))), put("SEL", q0 & q1))
        for i in range(8):
            q = put(f"LAQ{i}", self.a >> i & 1)
            put(f"LA{i}", put(f"LAO{i}", q if sel else (odd if i & 1 else even)))
        loe = put("LOE_n", int(phase is None))
        pwe = put("PWE_n", put("PULSE_n", int(not (phase and part in (1, 2) and step < 4))))
        run_, t0 = put("RUN", run), put("T0_n", run)
        block = put("BUS_BLOCK", run_ | t0)
        read = put("READ", block | loe)
        want = put("WANT_WRITE", put("WRITE", 1 - read))
        oe = put("OE_n", 1 - (read & put("L_REL", int(self.turn <= 0))))
        lbuf = put("LBUF_IN", 1 - (want & put("R_REL", int(self.read_ok <= 0))))
        self.read_ok = 2 if not oe else self.read_ok - 1       # 相手が放してから 2 刻み待つ
        self.turn = 2 if not lbuf else self.turn - 1
        we = put("WE_n", put("NO_PULSE", pwe | lbuf) | put("INHIBIT", 0))
        ce = put("CE_n", 0)
        back = put("LBUF_n", lbuf)                             # ローダ側で受けた許可
        drive = not back
        for i in range(8):
            put(f"PA{i}", pc >> i & 1 if run_ else n[f"LA{i}"])
        adr = [n[f"PA{i}"] for i in range(8)] + [n[f"PA{UPPER[k]}"] if self.upper else 0 for k in UPPER]
        for j in (8, 9, 10, 11, 12):
            adr[j] = put(f"A{j}", adr[j])
        pins = []
        for c, s in enumerate((0, 8)):
            pa = sum(put(f"U{8+c}.A{j}", adr[j]) << j for j in range(13))
            pins.append((pa, put(f"U{8+c}.WE_n", we), put(f"U{8+c}.OE_n", oe), put(f"U{8+c}.CE_n", ce)))
        # PD: ローダ、メモリ、どちらも放せば引上げで H
        for i in range(16):
            c, bit = i >> 3, i & 7
            pa, w, o, e = pins[c]
            q = put(f"LDQ{i}", self.v >> i & 1)
            pat = odd if not bit & 1 else (even if bit in (5, 7) else first)
            if drive:
                x = put(f"PDO{i}", q if sel else pat)
            elif not o and not e and w:
                x = self.mem[c].cells.get(pa, 255) >> bit & 1
            else:
                x = 1
            put(f"PD{i}", x)
        for c, s in enumerate((0, 8)):
            pa, w, o, e = pins[c]
            dq = sum(put(f"U{8+c}.D{i}", n[f"PD{s+i}"]) << i for i in range(8))
            self.mem[c].step(self.time, pa, dq, w, o, e)
        self.time += DT
        return n

    def op(self, a, v, care=0xFFFF):
        """1 語を書き、10 ms 待って読み戻す。読んだ値が書こうとした値と同じなら真。care は比べるビット。"""
        self.a, self.v, k = a, v, self.k
        for _ in range(LOE_ON):
            self.tick(k); k += 1
        first = 0 if self.kind == "eeprom" else 3
        plan = [(first, 0)] * (FIRST - LOE_ON) + [(s, p) for s in range(first, 4) for p in range(4)] + [(3, 3)]
        for ph in plan:
            if self.stop and self.stop[0] == k:     # ローダの時計が止まって、また動く
                for _ in range(8):
                    self.time += self.stop[1] / 8
                    self.tick(k, phase=ph)
            self.tick(k, phase=ph); k += 1
        for _ in range(4):
            self.tick(k); k += 1
        self.time += 10_150
        for m in self.mem:
            m.finish()
            m.busy = False
        for _ in range(4):
            n = self.tick(k); k += 1
        self.k = k
        return not (num(n, "PD", 16) ^ v) & care

    def write(self):
        return self.judge(self.v if self.op(self.a, self.v) else None)

    def session(self):
        """1 語を 3 回の順で書き、続けて 00 番地の本来の語を同じ順で書いて、実行できる形に戻す。
        途中で合わなければ止まる。印の下位に、最後に書いた番地が残る。"""
        a, v, up = self.a, self.v, self.upper
        done = all(self.op(*w) for x, y in ((a, v), (0, START)) for w in ((0, MARK | x, SEE), (x, AGAIN | x, SEE), (x, y)))
        want = [dict(b) for b in self.before]
        for w, s in zip(want, (0, 8)):
            w[cell(a, up)], w[cell(0, up)] = v >> s & 255, START >> s & 255
        if done:
            return "正しく書けて実行できる" if [m.cells for m in self.mem] == want else "誤ったまま実行できる"
        keep = {cell(a, up), cell(0, up)}
        other = any(m.cells[x] != b.get(x) for m, b in zip(self.mem, self.before) for x in m.cells if x not in keep)
        halt = self.mem[1].cells[cell(0, up)] >= 0xF8
        return "止まる" + ("。別の番地も壊れた" if other else "") + ("" if halt else "。00 は HLT でない")

    def judge(self, seen):
        c = cell(self.a, self.upper)
        other = any(m.cells[x] != b.get(x) for m, b in zip(self.mem, self.before)
                    for x in m.cells if x != c)
        right = all(m.cells[c] == self.v >> s & 255 for m, s in zip(self.mem, (0, 8)))
        same = seen == self.v
        if right and not other:
            return "正しく書けて完了" if same else "正しいが止まる"
        if other:
            return "別の番地が壊れ、気づかない" if same else "別の番地が壊れ、止まる"
        return "その番地が誤りで、気づかない" if same else "その番地だけ誤りで、止まる"


def nets(kind, a=0x35, v=0xA55A):
    """1 回動かして、名前の付いた線を全部集める。"""
    b = Bench(kind, a, v, lambda i: 0)
    return [x for x in b.tick(0, phase=(0, 0)) if kind == "eeprom" or not x.startswith(("Q", "EVEN", "ODD", "FIRST", "SEL"))]


def old_word(a, v, same):
    return lambda i: v if same and i == a else (i * 0x0101 ^ 0x5AC3) & 0xFFFF


def one(job):
    kind, chip, (a, v, same), net = job
    total, worst = Counter(), Counter()
    length = 6 + (16 if kind == "eeprom" else 4) + 1
    pin = net.split(".")
    group = (pin[0][0] + "." + pin[1] if len(pin) > 1 else net).rstrip("0123456789")
    for x in (0, 1):
        for t0 in range(length):
            for d in (1, 2, 3, 10**9):
                r = Bench(kind, a, v, old_word(a, v, same), {net: (x, t0, t0 + d)}, chip=chip).write()
                life = "続く" if d == 10**9 else "戻る"
                total[life, r] += 1
                if "気づかない" in r or "別の番地" in r:
                    worst[r, life, group, t0] += 1
    return total, worst


def campaign(kind, cases, chips):
    total, worst = Counter(), Counter()
    for a, v, same in cases:
        for chip in chips:
            assert Bench(kind, a, v, old_word(a, v, same), chip=chip).write() == "正しく書けて完了"
    with Pool() as pool:
        for t, w in pool.imap_unordered(one, [(kind, h, c, x) for h in chips for c in cases for x in nets(kind)]):
            total += t
            worst += w
    return total, worst


def one_session(job):
    (a, v, same), net = job
    out, bad = Counter(), Counter()
    group = net.split(".")[-1].rstrip("0123456789")
    for x in (0, 1):
        for t0 in range(0, 6 * 31):
            for d in (2, 10**9):
                r = Bench("eeprom", a, v, old_word(a, v, same), {net: (x, t0, t0 + d)}).session()
                out["続く" if d == 10**9 else "戻る", r] += 1
                if r == "誤ったまま実行できる":
                    bad[net if net.startswith("U") else group, "続く" if d == 10**9 else "戻る"] += 1
    return out, bad


def sessions(cases):
    out, bad = Counter(), Counter()
    for a, v, same in cases:
        assert Bench("eeprom", a, v, old_word(a, v, same)).session() == "正しく書けて実行できる"
    with Pool() as pool:
        for o, b in pool.imap_unordered(one_session, [(c, n) for c in cases for n in nets("eeprom")]):
            out += o
            bad += b
    return out, bad


def show(title, total):
    print(title)
    for life in ("続く", "戻る"):
        n = sum(c for (l, _), c in total.items() if l == life)
        print(f"  故障が{life}: {n} 通り", "、".join(f"{r} {c}" for (l, r), c in sorted(total.items(), key=str) if l == life))


def idle(kind, pairs):
    """実行中と停止の読出し中。線 1 か所（pairs なら、気づけない故障の上にもう 1 か所）で値が変わるか。"""
    names, bad, n, hit = nets(kind), 0, 0, Counter()
    a, v = 0x35, 0xA55A
    first = [None]
    if pairs:
        first = [(x, s) for x in names for s in (0, 1)
                 if Bench(kind, a, v, old_word(a, v, False), {x: (s, 0, 10**9)}).write() == "正しく書けて完了"]
    for one in first:
        for net in names:
            for x in (0, 1):
                for d in (1, 2, 10**9):
                    if one and one[0] == net:
                        continue
                    for run in (1, 0):
                        faults = {net: (x, 3, 3 + d)}
                        if one:
                            faults[one[0]] = (one[1], 0, 10**9)
                        b = Bench(kind, a, v, old_word(a, v, False), faults)
                        for k in range(12):
                            b.tick(k, run=run, pc=(k * 37) & 255)
                        for m in b.mem:
                            m.finish()
                        n += 1
                        if any(m.cells != p for m, p in zip(b.mem, b.before)):
                            bad += 1
                            hit[net.rstrip("0123456789")] += 1
    return len(first) if pairs else 0, n, bad, hit


def clock_stop(kind):
    out = Counter()
    for t in range(2, 6 + (16 if kind == "eeprom" else 4)):
        for wait in (100.0, 160.0, 1000.0, 1e6):
            for late in ((False, True) if kind == "eeprom" else (False,)):
                chip = dict(late=late) if kind == "eeprom" else None
                out[Bench(kind, 0x35, 0xA55A, old_word(0x35, 0xA55A, False), stop=(t, wait), chip=chip).write()] += 1
    return out


def main():
    quick = "quick" in sys.argv
    if "session" in sys.argv:
        out, bad = sessions([(0x35, 0xA55A, False)] + ([] if quick else [(0x35, 0xA55A, True), (0x55, 0xAAAA, False), (0xFF, 0xFF00, False)]))
        show("== eeprom 1 語を書いて、00 番地で実行できる形に戻す（3 回の順 × 2）", out)
        print("  誤ったまま実行できる:", dict(sorted(bad.items())))
        return
    cases = [(0x35, 0xA55A, False)] + ([] if quick else [(0x00, 0xFFFF, False), (0xFF, 0x0000, False), (0x55, 0xAAAA, False), (0x35, 0xA55A, True)])
    # 対応: 256 番地が別々のセルに入り、55・AA が解錠の番地になる
    assert len({cell(i) for i in range(256)}) == 256 and cell(0x55) == 0x1555 and cell(0xAA) == 0x0AAA
    for kind, chips in (("sram", [None]), ("eeprom", [dict(), dict(anywhere=True)])):
        total, worst = campaign(kind, cases, chips)
        show(f"== {kind} 1 語の書込みの間に線 1 か所が 0／1 に固着", total)
        for key, c in sorted(worst.items(), key=lambda x: (x[0][0], x[0][1], x[0][2], x[0][3])):
            if quick or kind == "eeprom":
                print("   ", *key, c)
        print("  ローダの時計が途中で止まって戻る:", dict(clock_stop(kind)))
        for pairs in (False, True):
            m, n, bad, hit = idle(kind, pairs)
            print(f"  実行中・読出し中、{'気づけない故障 %d の上にもう 1 か所' % m if pairs else '1 か所'}: {n} 通りのうち値が変わる {bad}", dict(hit.most_common(6)))
    # 検査が働いているかの対照
    a, v = 0x35, 0xA55A
    print("対照: A8〜A12 を GND のままにした EEPROM:", Bench("eeprom", a, v, old_word(a, v, False), nowire=True).write())
    b = Bench("eeprom", a, v, old_word(a, v, False), {"WE_n": (0, 3, 5)}, chip=dict(locked=False))
    b.faults["OE_n"] = (1, 0, 99)
    for k in range(12):
        b.tick(k, run=1, pc=k)
    b.mem[0].finish()
    print("対照: ロックを掛けていない EEPROM に WE_n の誤りの 1 回:", "値が変わる" if b.mem[0].cells != b.before[0] else "変わらない")


if __name__ == "__main__":
    main()
