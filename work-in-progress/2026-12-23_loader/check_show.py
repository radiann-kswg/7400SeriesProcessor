"""ローダの表示の合図（SHOW・WRM・POR_n）が 16 進表示（hex_view2）の約束に合うかを、2 枚の card.json をつないで確かめる。
引数: 種の数（省くと 6）。電圧は見ない。遅れは sim_loader の乱数（2〜60 ns）。"""
import json, random, sys
from multiprocessing import Pool

from check_loader import AS, OLD, RD, RI, WI, Model, done
from sim_loader import CARD, HERE, Sim

HEX = HERE.parent / "2026-12-22_hex_view2"
HCARD = json.loads((HEX / "card.json").read_text(encoding="utf-8"))
# 表示基板の模型（Board）だけを借りる。check_hex.py の後ろ半分は試験なので読まない
SRC = (HEX / "check_hex.py").read_text(encoding="utf-8")
NS = {"__file__": str(HEX / "check_hex.py")}
exec(compile(SRC[:SRC.index("\nbits = lambda")], "check_hex.py", "exec"), NS)
Board = NS["Board"]

NAME = {"WRM": "WR", "POR_n": "INIT_n"}       # ローダの線の名前 → 表示基板の線の名前
BUS = [f"LA{i}" for i in range(8)] + [f"PD{i}" for i in range(16)] + [f"LD{i}" for i in range(16)]
WATCH = {"SHOW", "WRM", "POR_n", "LOCK", "RUN", "ERR", "LOE_n", "LBUF_n", *BUS}
bad = []


def need(ok, *what):
    if not ok: bad.append(what)


def pins():
    """J2 は 26 極とも同じ番号に同じ線。J1 は、表示基板が使う線が J12 と同じ番号にある。"""
    lj, hj = (next(j for j in c["extra_connectors"] if j["ref"] == "J2")["signals"] for c in (CARD, HCARD))
    need([NAME.get(n, n) for n in lj] == hj, "J2", lj, hj)
    used = {n for c in HCARD["components"] for n in c.get("pins", {}).values()} - {"NC"}
    l1, h1 = CARD["connector"]["signals"], HCARD["connector"]["signals"]
    diff = [(i + 1, a, b) for i, (a, b) in enumerate(zip(l1, h1)) if a != b and b in used]
    need(not diff and len(l1) == len(h1) == 64, "J1", diff)
    return len(lj), sum(n in used for n in h1)


class Link:
    """ローダの記録から SHOW の立上りを拾い、そのときの値を表示基板へ渡す。"""
    def __init__(k, s, seed):
        k.s, k.b = s, Board(seed)
        k.cur = {n: s.v[n] for n in WATCH}; k.at = dict.fromkeys(WATCH, -10**9)
        k.pos = 0; k.edges = []; k.pre = k.post = k.sw = 10**9; k.rise = k.up = k.last = None; k.pulses = []
        s.watch, s.log = set(WATCH), []
        k.b.set(OSC=1, SHOW=s.v["SHOW"], **k.feed())

    def feed(k):
        c = k.cur
        return {NAME.get(n, n): c[n] for n in ("WRM", "POR_n", *BUS)} | {"RUN": c["RUN"]}

    def pump(k):
        """記録を先へ進める。SHOW が上がるたびに、その瞬間の値で表示基板を動かす。"""
        log = k.s.log
        while k.pos < len(log):
            t, net, x = log[k.pos]; k.pos += 1
            if net == "SHOW":
                if x:
                    c = k.cur; data = BUS[:8] + (BUS[24:] if c["WRM"] else BUS[8:24])
                    k.pre = min(k.pre, t - max(k.at[n] for n in data)); k.rise = (t, data); k.sw = min(k.sw, t - k.at["WRM"])
                    now = tuple(c[n] for n in data); k.up = (t, now == k.last); k.last = now
                    need(not c["LOCK"] and not c["RUN"] and c["POR_n"], "出してはいけないときの SHOW", t, dict(LOCK=c["LOCK"], RUN=c["RUN"], POR_n=c["POR_n"]))
                    need(c["WRM"] or c["LOE_n"] and c["LBUF_n"], "READ の表示のときにローダが PD を使っている", t, dict(LOE_n=c["LOE_n"], LBUF_n=c["LBUF_n"]))
                    k.b.set(**k.feed()); k.b.set(SHOW=1); k.edges.append((t, c["WRM"]))
                else:
                    if k.up: k.pulses.append((t - k.up[0], "LOCK" if k.cur["LOCK"] else "RUN" if k.cur["RUN"] else "", k.up[1]))
                    k.b.set(**k.feed(), SHOW=0)
            else:
                if k.rise and net in k.rise[1]: k.post = min(k.post, t - k.rise[0]); k.rise = None
                if net == "WRM" and k.up: k.sw = min(k.sw, t - k.up[0])
                k.cur[net] = x; k.at[net] = t
                if net == "RUN": k.b.set(RUN=x)

    def text(k):
        k.pump(); k.b.set(**k.feed()); return k.b.show()


def want(m, write): return f"{m.la:02X}{m.ld if write else m.mem[m.la]:04X}"


def run(seed):
    global bad
    bad = []
    s = Sim(seed, lambda a: OLD ^ a * 0x0101); m = Model(s); r = random.Random(seed); k = Link(s, seed)
    write = False; n = 0; mid = 0
    s.go(20_000_000); need(k.text() == want(m, write), "投入後", seed, k.text(), want(m, write))
    for _ in range(18):
        if r.random() < .2: write = not write; s.switch(write=write)
        key = r.choice([*range(16), AS, WI, WI, RI, RD])
        before = k.text()
        if key == WI and write:           # 書いている間は、前の表示のまま
            s.bounce(set(), {key}); s.go(30_000_000)
            for _ in range(4):
                if s.v["LOCK"]: mid += 1; need(k.text() == before, "書込みの途中で表示が変わった", seed, k.text(), before)
                s.go(12_000_000)
            s.bounce({key}, set()); s.go(30_000_000)
        else: s.press(key)
        m.key(key, write); n += 1
        need(done(s) and not m.diff(s), "ローダの動き", seed, key)
        s.go(20_000_000); need(k.text() == want(m, write), "表示", seed, key, write, k.text(), want(m, write))
    # 実行中は消灯し、止めると同じ表示に戻る
    s.switch(write=False); s.go(20_000_000); shown = k.text(); need(shown == want(m, False), "READ", seed)
    s.switch(run=True); s.go(5_000_000); need(s.run and k.text() == "", "実行中に点灯", seed, k.text())
    e = len(k.edges); s.go(40_000_000); k.pump(); need(len(k.edges) == e, "実行中の SHOW", seed)
    s.switch(run=False); s.go(30_000_000); need(k.text() == shown, "停止後", seed, k.text(), shown)
    # 読み返しが合わない（PD の 1 本が固着）と、表示は前のまま
    s.switch(write=True); s.go(20_000_000); before = k.text(); bit = r.randrange(16)
    s.fault(f"PD{bit}", 1 - (m.ld >> bit & 1)); s.press(WI); done(s); s.go(40_000_000)
    k.pump(); e = len(k.edges); s.go(40_000_000)
    need(s.v["ERR"] and s.v["LOCK"] and k.text() == before and len(k.edges) == e, "異常のあと", seed, s.v["ERR"], s.v["LOCK"], k.text(), before, len(k.edges) - e)
    return n, mid, len(k.edges), k.pre, k.post, k.pulses, sum(w for _, w in k.edges), k.sw, bad


def stop(seed):
    """実行が止まる瞬間（RUN の立下り）を、表示の合図の区間の前後にずらして置く。止まってから最初の SHOW までの時間を返す。"""
    s = Sim(seed, lambda a: OLD ^ a * 0x0101); s.watch, s.log = {"SHOW"}, []; s.go(30_000_000)
    up = [t for t, n, x in s.log if x]; t0, per = up[-1], up[-1] - up[-2]; out = []
    for off in range(-3000 + 250 * seed, 34_000, 1000):
        s.switch(run=True); assert s.run
        s.go(t0 + ((s.t - t0) // per + 2) * per + off - s.t); s.log.clear(); t = s.t
        s.run = 0; s.put("RUN", 0, "ext"); s.pmem("RUN"); s.put("RUN_K", 1, "ext"); s.go(25_000_000)
        out.append(min((u - t for u, n, x in s.log if x), default=10**9))
    return out


if __name__ == "__main__":
    j2, j1 = pins()
    print(f"端子: J2 の {j2} 極は同じ番号に同じ線（WRM→WR、POR_n→INIT_n）。J1 は表示基板が使う {j1} 極が J12 と同じ番号")
    with Pool(4) as p: res = p.map(run, range(int(sys.argv[1]) if len(sys.argv) > 1 else 6))
    for x in res: bad += x[-1]
    n, mid, e, pre, post, pulses, w, sw = (f(x[i] for x in res) for i, f in enumerate((sum, sum, sum, min, min, lambda g: sum(g, []), sum, min)))
    full = max(x[0] for x in pulses); cut = [x for x in pulses if x[0] < full - 1000]
    print(f"操作 {n} 回（うち書込みの途中の確認 {mid} 回）、SHOW {e} 回（入力語 {w}、読出語 {e - w}）")
    print(f"SHOW の前に番地と語が止まっている時間 最短 {pre / 1000:.1f} µs、後 {post / 1000:.1f} µs（約束の仮の目標は前 50 ns・後 100 ns）")
    print(f"READ/WRITE のスイッチ（WRM）は周と無関係に動く。この試験で SHOW の立上りに一番近かったのは {sw / 1000:.1f} µs")
    print(f"SHOW の幅 ふつうは {full / 1000:.1f} µs。短いもの {len(cut)} 回（最短 {min(x[0] for x in pulses) / 1000:.1f} µs）: "
          + "、".join(f"{a or '始まりが遅い'} {sum(x[1] == a for x in cut)}" for a in ("LOCK", "RUN", "")) + f"。うち前回の SHOW と違う値を取り込んだもの {sum(not x[2] for x in cut)} 回")
    with Pool(4) as p: gap = sum(p.map(stop, range(4)), [])
    print(f"実行が止まってから最初の SHOW まで: {len(gap)} 通りで最短 {min(gap) / 1e6:.3f} ms、最長 {max(gap) / 1e6:.3f} ms")
    need(min(gap) > 1_000_000, "止まった直後の SHOW", sorted(gap)[:5])
    for x in bad[:10]: print("外れ", *x)
    print(f"外れ {len(bad)} 件")
    sys.exit(bool(bad))
