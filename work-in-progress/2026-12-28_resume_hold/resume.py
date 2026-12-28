"""書きかけの後は、全 256 語の照合と手動の解除が済むまで再開（RUN）を止める回路。二者 DR 第 3 回の問い 13 の条件を、82 個の形（fight_cut.py の mrsb）に足す（机上の模型。審査前、採用していない）。

    python3 -B resume.py quick     回路の動き（書込みの前後、停電、照合の外れ、2 度押し、解除）
    python3 -B resume.py full      00〜FF の 256 語を 1 語ずつ照合して解除する通し（約 10 分）
    python3 -B resume.py glitch    照合の 1 語の間に線が 1 µs だけ切れて、語を飛ばしたまま数が合ってしまわないか（約 5 分、4 並列）
    python3 -B resume.py stuck     足した線と、つながる線 1 本の固着。書きかけで停電した後に、照合しないまま再開できてしまうものを探す（4 並列。約 10 分）
    python3 -B resume.py bits      CQ・LD の 1 bit の固着を、1 bit だけ違う語と正しい語で照合して見えるか（1 本ずつ、約 10 分）
    終わりに ses を付けると、停電も異常も無かった書込みの後は、照合しなくても解除できる形（比べるための形）

足すもの（IC 9 個、保持形リレー 1 個、キー 2 個）。止める印は電池でも EEPROM でもなく、保持形リレー RL1（2 巻線・2 回路）の接点が持つ。電源が切れても位置が残り、入れた直後から読める。
    RL1  A 極の共通 = ERR_n。HOLD 側 = W（書いてよい）。FREE 側 → B 極の共通、その FREE 側 = R（走らせてよい）。W・R は 10 kΩ で GND。
         W と R は同じ A 極の両側なので、同時には H にならない。接点が開けばどちらも L（書けず、走らせられない）
    B1   74x4040  照合できた語の数 E（0〜256）。Q8 = DONE
         数は HIT（B5 の 6 番）、番地は STEP_n（B5 の 5 番から）で別々に進める。どちらかの線が一瞬切れて 2 つ進むと、番地と数が食い違って次から合わなくなる
    B2   74x688   LA = E（00 から順に 1 語ずつ）。B3・B4 74x688  CQ（記憶を読んだ値）= LD（一覧から入れた値）。1 番を順につなぐので、3 個とも合って初めて VEQ_n が L
    B5・B6 74x74  HIT_n（照合キーの終わりに VEQ_n を取る）、REL1・REL2（解除の合図 15.6 ms）。残る 1 回路は ses の形だけが使う（この電源投入の間、異常なしで書き終えた印）
    B7 74x00、B8 74x08、B9 74x32
    キー 照合 = 20 番、解除 = 21 番（ROW5_n・U10 の空きの 11・10 番）
書く位置（WRITE）にすると、書く前に RL1 が HOLD へ動き、W が H になるまで WI を受けない。異常の印（ERRX）でも HOLD へ動く。
解除を受けるのは、DONE（全 256 語が合った）のときだけ。RUN の位置では照合も解除も受けないので、解除の後に改めて RUN にしたときだけ走る（D58）。
"""
import sys
from multiprocessing import Pool
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "2026-12-24_loader_mark16"))
import fight_cut as F
import guard as G
from joint import MS, WI

R, H, V = F.R, F.H, F.V; LA, WORD, OLD = 0x35, 0xA55A, 0x2F00; CHK, REL = 20, 21; HOLD, FREE = 0, 1; MOVE = 4 * MS; SES = "ses" in sys.argv
_logic = R.K.logic; EQP = ((2, 3), (4, 5), (6, 7), (8, 9), (11, 12), (13, 14), (15, 16), (17, 18))


def logic(part, g, q, up):
    if part == "74x4040":                               # 10 番の立下りで数え、11 番が H で 0。q は 4 bit ずつ
        n = q[0] + 16 * q[1] + 256 * q[2]
        n = 0 if g(11) else n + 1 & 4095 if -10 in up else n; q[:3] = [n & 15, n >> 4 & 15, n >> 8]
        return {p: n >> b & 1 for b, p in enumerate((9, 7, 6, 5, 3, 2, 4, 13, 12, 14, 15, 1))}
    return _logic(part, g, q, up)


R.K.logic = logic


def wire(was):
    def more(part):
        new = was(part); by = {n[0]: n[3] for n in new}
        def put(ref, k, a, b): d, p = (by[ref], "p") if ref in by else (part[ref]["pins"], ""); assert d.get(f"{p}{k}", "NC") == a, (ref, k, d.get(f"{p}{k}")); d[f"{p}{k}"] = b
        put("U4", 6, "NC", "ROW5_n"); put("U10", 11, "NC", "CHK_n"); put("U10", 10, "NC", "RLK_n")
        put("A3", 10, "WRM", "WRMOK"); put("M12", 2, "ERR_n", "R"); put("U14", 4, "RI_n", "RIS_n"); put("X3", 13, "GND", "ERRX"); put("X3", 12, "NC", "ERRX_n")
        eq = lambda a, b, base: {f"p{x}": f"{a}{base + i}" for i, (x, _) in enumerate(EQP)} | {f"p{y}": f"{b}{base + i}" for i, (_, y) in enumerate(EQP)}
        new += [("B1", "74x4040", 16, dict(p10="HIT", p11="ECLR") | {f"p{p}": f"E{i}" for i, p in enumerate((9, 7, 6, 5, 3, 2, 4, 13))} | dict(p12="DONE")),
                ("B2", "74x688", 20, dict(p1="VG_n", p19="VA_n") | eq("LA", "E", 0)), ("B3", "74x688", 20, dict(p1="VA_n", p19="VL_n") | eq("CQ", "LD", 0)), ("B4", "74x688", 20, dict(p1="VL_n", p19="VEQ_n") | eq("CQ", "LD", 8)),
                ("B5", "74x74", 14, dict(p1="VCC", p2="VEQ_n", p3="CHK_n", p4="UPD", p5="HIT_n", p6="HIT", p13="SCLR_n", p12="GND", p11="GND", p10="SSET_n", p9="SES")),
                ("B6", "74x74", 14, dict(p1="R1CLR_n", p2="RELD", p3="RLK_n", p4="VCC", p5="REL1", p13="POR_n", p12="REL1", p11="CK64", p10="VCC", p9="REL2", p8="REL2_n")),
                ("B7", "74x00", 14, dict(p1="WRM", p2="LOCK_n", p3="WIDLE_n", p4="WIDLE_n", p5="ERRX_n", p6="SETC", p9="R", p10="WRM", p8="SSET_n", p12="RDM", p13="BUF_SAFE_n", p11="VG_n")),
                ("B8", "74x08", 14, dict(p1="RI_n", p2="STEP_n", p3="RIS_n", p4="WRM", p5="W", p6="WRMOK", p9="POR_n", p10="ERRX_n", p8="SCLR_n", p12="REL2_n", p13="OCLR_n", p11="R1CLR_n")),
                ("B9", "74x32", 14, dict(p1="PH3_n", p2="HIT_n", p3="STEP_n", p4="DONE", p5="SES", p6="RELD", p9="SETC", p10="POR", p8="EC1", p12="EC1", p13="R", p11="ECLR"))]
        if not SES:                                     # 3 つの門と FF を外す（入力は GND か VCC、出力は未接続）。IC の数は同じ
            d = {n[0]: n[3] for n in new}; d["B6"]["p2"] = "DONE"; d["B5"].update(p13="VCC", p10="VCC"); d["B7"].update(p9="GND", p10="GND"); d["B8"].update(p9="GND", p10="GND"); d["B9"].update(p4="GND", p5="GND")
            for ref, k in (("B5", "p9"), ("B7", "p8"), ("B8", "p8"), ("B9", "p6")): del d[ref][k]
        return new
    return more


def init(_=None):
    F.init("mrsb"); n = R.SET(R.L.BASE, wire(F.wire("mrsb", G.wire("82", V.swap("79", V.K.wire(), 1))))) + 2; assert n == 91, n
    global Sim
    class Sim(F.G.S):
        """RL1 の位置 pos は電源をまたいで残る。巻線に MOVE（4 ms）続けて電流が流れると動く。両方なら動かない。動く間の接点は両方とも開くと置く。"""
        pos0 = HOLD
        def __init__(s, seed, old=None, pos=None, stuck=None): s.pos = Sim.pos0 if pos is None else pos; s.want = None; s.fix = dict(stuck or {}); super().__init__(seed, old)
        stuck = property(lambda s: s.fix, lambda s, x: None)                    # 始めからの固着を、電源投入の前から効かせる
        def relay(s):
            v = s.v; e = v["ERR_n"]; F.G.S.put(s, "W", int(e and s.pos == HOLD), "RL1"); F.G.S.put(s, "R", int(e and s.pos == FREE), "RL1")
        def put(s, net, x, who):
            super().put(net, x, who)
            if net == "POR_RC" and "W" in s.v: s.relay()
            if net == "ERR_n": s.relay()
            if net in ("SETC", "REL2") and "REL2" in s.v:
                a, b = s.v["SETC"], s.v["REL2"]; w = HOLD if a and not b else FREE if b and not a else None
                if w != s.want: s.want, s.since = w, s.t
        def tick(s):
            if s.want is not None and s.pos != s.want and s.t - s.since >= MOVE: s.pos = s.want; s.relay()
        def go(s, d):
            end = s.t + d
            while s.t < end: super().go(min(MS, end - s.t)); s.tick()


def new(pos=FREE, mem=None, rec=None, seed=7, stuck=None):
    """電源を入れる。mem・rec は前の電源のときの中身。"""
    s = Sim(seed, (lambda a: mem[a]) if mem else (lambda a: OLD ^ a), pos=pos, stuck=stuck)
    if rec:
        for i, m in enumerate(s.rec): m.cells.update(rec[i])
    return s


def dump(s): return [s.word(a) for a in range(256)], [dict(m.cells) for m in s.rec]
def key(s, k): s.set_keys({k}); s.go(40 * MS); s.set_keys(set()); s.go(35 * MS)
def run(s): s.switch(run=1); s.go(2 * MS); x = s.run; s.switch(run=0); s.go(2 * MS); return x
def count(s): return s.q["B1"][0] + 16 * s.q["B1"][1] + 256 * s.q["B1"][2]
def write(s): s.set_keys({WI}); s.go((G.WAIT + 25) * MS); s.set_keys(set()); s.go(35 * MS)
def setcount(s, n): s.q["B1"][:3] = [n & 15, n >> 4 & 15, n >> 8]; s.eval("B1", ()); s.go(1000)


def cut_write(ms, stuck=None, seed=7):
    """WRITE にして 35h を書き始め、ms 後に電源を落とす。"""
    s = new(stuck=stuck, seed=seed); s.load(LA, WORD); s.switch(write=True); s.set_keys({WI}); s.go(ms * MS); return s.pos, s.we_seen, *dump(s)


def quick():
    out = []; say = lambda what, got, want: (out.append(got == want), print(f"- {'○' if got == want else '×'} {what}: {got}" + ("" if got == want else f"（求めた値 {want}）"), flush=True))
    s = new(); say("書いていない電源投入の後、RUN で走る", run(s), 1)
    s.load(LA, WORD); t = s.t; s.switch(write=True); say("WRITE にすると RL1 が HOLD", (s.pos, s.v["W"], s.v["R"]), (HOLD, 1, 0)); say("HOLD で RUN しても走らない", run(s), 0)
    write(s); say("1 語書けて番地が進み、印なし", (s.word(LA) == WORD, s.num("LC", 8), H.lamp(s)), (True, LA + 1, 0))
    s.switch(write=False); say("書き終えて READ にしても、解除までは走らない", run(s), 0); key(s, REL); say("異常も停電も無い書込みの後、照合せずに解除キー", (s.pos, run(s)), (FREE, 1) if SES else (HOLD, 0))
    for ms in (25, 60, 100):
        pos, n, mem, rec = cut_write(ms); s = new(pos, mem, rec); say(f"書き始めて {ms} ms で停電（合図 {n} 回）。入れ直すと走らない", (pos, run(s)), (HOLD, 0)); key(s, REL); say("  照合せずに解除しても走らない", (s.pos, run(s)), (HOLD, 0))
    s.load(0, s.word(0)); key(s, CHK); say("00h が合うと 1 語と数え、番地が進む", (count(s), s.num("LC", 8)), (1, 1)); key(s, CHK); say("一覧と違えば数えない", (count(s), s.num("LC", 8)), (1, 1))
    s.load(1, s.word(1)); s.set_keys({CHK}); s.go(300 * MS); s.set_keys(set()); s.go(35 * MS); say("押し続けても 1 語だけ", (count(s), s.num("LC", 8)), (2, 2))
    s.load(9, s.word(9)); key(s, CHK); say("番地を飛ばすと数えない", count(s), 2); s.load(2, s.word(2)); s.switch(write=True); key(s, CHK); s.switch(write=False); say("WRITE では数えず、数は 0 に戻る", count(s), 0)
    setcount(s, 255); s.load(255, s.word(255) ^ 1); key(s, CHK); key(s, REL); say("最後の 1 語が違えば解除できない", (count(s), s.pos), (255, HOLD))
    s.load(255, s.word(255)); key(s, CHK); say("最後の 1 語が合うと 256", (count(s), s.v["DONE"]), (256, 1)); say("解除の前は走らない", run(s), 0)
    s.switch(run=1); s.go(5 * MS); key(s, REL); say("RUN の位置のままでは解除を受けない", (s.pos, s.run), (HOLD, 0)); s.switch(run=0); s.go(5 * MS); key(s, REL); say("解除すると走る", (s.pos, run(s)), (FREE, 1)); say("数は 0 に戻る", count(s), 0)
    s = new(); s.fault("ERR", 1); s.fault("ERR_n", 0); s.go(20 * MS); say("異常の印が出ると HOLD になり、走らない", (s.pos, run(s)), (HOLD, 0)); mem, rec = dump(s); s = new(s.pos, mem, rec); key(s, REL); say("入れ直しても、照合なしでは解除できない", (s.pos, run(s)), (HOLD, 0))
    print(f"\n外れ {out.count(False)}/{len(out)}")


def full():
    pos, n, mem, rec = cut_write(100); s = new(pos, mem, rec); assert s.pos == HOLD
    for a in range(256):
        x = s.word(a); s.load(s.num("LC", 8) if a else 0, x); key(s, CHK); assert count(s) == a + 1, (a, count(s))
        if a % 32 == 31: print(a + 1, s.v["DONE"], flush=True)
    s2 = run(s); key(s, REL); print("解除の前の RUN", s2, "、解除の後", (s.pos, run(s)))


NEAR = "W R SETC REL1 REL2 REL2_n R1CLR_n RELD SES SSET_n SCLR_n DONE ECLR EC1 STEP_n HIT_n HIT VG_n VA_n VL_n VEQ_n CHK_n RLK_n RIS_n RI_n WRMOK WIDLE_n ERRX_n ERRX ROW5_n RUNOK RUNREQ RUN_SW RUN WRM RDM LOCK LOCK_n BUF_SAFE_n POR POR_n POR_RC RC2 OCLR_n UPD CK64 PH3_n ERR ERR_n TAKE WI_n GO".split()
MANY = [f"{a}{i}" for a, n in (("E", 8), ("LA", 8), ("CQ", 16), ("LD", 16)) for i in range(n)]


def stuck(job):
    """1 本を始めから固着させたまま、①書き始めて 100 ms で停電 → 入れ直して、照合なしで走るか・解除できるか ②照合の前の点検 4 つ（HOLD で RUN、照合せずに解除、違う語 3 つの照合、番地を飛ばした照合）で見えるか。固着は停電の後も続く。"""
    net, x = job; fix = {net: x}; pos, n, mem, rec = cut_write(100, fix); s = new(pos, mem, rec, stuck=fix); lamp = H.lamp(s); a = run(s); key(s, REL); b, p = run(s), s.pos
    s = new(HOLD, mem, rec, stuck=fix); a2 = run(s); key(s, REL); a2 |= run(s); s = new(HOLD, mem, rec, stuck=fix); got = 0
    for bits in (0xFFFF, 0x0001, 0x8000): s.load(0, s.word(0) ^ bits); c = count(s); key(s, CHK); got += count(s) != c or s.num("LC", 8) != 0
    s.load(9, s.word(9)); c = count(s); key(s, CHK); skip = count(s) != c or s.num("LC", 8) != 9
    return job, n, pos, a, b, a2, got, lamp, skip


def glitch(job):
    """00h の照合の間（押してから 8.5〜12 ms の 41 か所と、押す前後の 4 か所）に、線 1 本を 1 µs だけ x にする。番地と数が、そろって 2 つ以上進むと語が飛ぶ。"""
    net, x = job; out = []
    for at in [int(8.5 * MS + k * 3.5 * MS / 40) for k in range(41)] + [10_925_000, 10_935_000, 11_410_000, 11_425_000, 50 * MS]:
        s = new(HOLD); s.load(0, s.word(0)); s.set_keys({CHK}); s.go(min(at, 40 * MS)); up = at > 40 * MS
        if up: s.set_keys(set()); s.go(at - 40 * MS)
        s.fault(net, x); s.go(1000); del s.stuck[net]; s.put(net, None, "fault")
        if not up: s.go(40 * MS - at); s.set_keys(set())
        s.go(35 * MS); out.append((count(s), s.num("LC", 8), at / MS))
    return job, out


def glitches():
    nets = [n for n in NEAR if n not in ("SES", "SSET_n", "SCLR_n", "RELD")]
    with Pool(4, init) as pool: res = pool.map(glitch, [(a, x) for a in nets for x in (0, 1)], chunksize=1)
    n = sum(len(o) for _, o in res); print(f"線 {len(nets)} 本、{len(res)} 通り × {len(res[0][1])} か所 = {n} 回"); say = lambda t, f: print(f"- {t}: " + ("、".join(f"{j[0]}={'LH'[j[1]]}（{len(b)} か所、{b[0][2]:.2f} ms ほか）" for j, o in res if (b := [y for y in o if f(*y[:2])])) or "0"))
    say("**数と番地がそろって 2 つ以上進んだ（語が飛ぶ）**", lambda c, a: c == a > 1); say("数だけ、または番地だけが動いた（次から合わない）", lambda c, a: c != a); say("数えなかった（押し直す）", lambda c, a: c == a == 0)


def bits():
    """00 番地に 2F00h、01 番地にその反転を置き、固着した bit だけ違う語と、正しい語で照合キーを押す。違う語を数えるか、正しい語を数えなければ、固着が見える。"""
    mem = [OLD ^ a for a in range(256)]; mem[1] = mem[0] ^ 0xFFFF; see = {}
    for net in (f"{a}{i}" for a in ("CQ", "LD") for i in range(16)):
        for x in (0, 1):
            for a in (0, 1):
                got = []
                for w in (mem[a] ^ 1 << int(net[2:]), mem[a]):
                    s = new(HOLD, mem, stuck={net: x}); setcount(s, a); s.load(a, w); key(s, CHK); got.append(count(s) - a)
                see.setdefault((net[:2], "番地の bit が" + ("固着と同じ" if mem[a] >> int(net[2:]) & 1 == x else "固着と逆"), f"違う語を数えた {got[0]}、正しい語を数えた {got[1]}"), []).append(f"{net}={'LH'[x]}")
    for k, v in sorted(see.items()): print("- " + "、".join(k) + f": {len(v)} 通り", flush=True)


def faults(nets):
    with Pool(4, init) as pool: res = pool.map(stuck, [(a, x) for a in nets for x in (0, 1)], chunksize=1)
    name = lambda r: f"{r[0][0]}={'LH'[r[0][1]]}" + ("（印あり）" if r[7] else "")
    show = lambda title, rows: print(f"- {title}: {len(rows)}　" + "、".join(map(name, rows)), flush=True)
    print(f"線 {len(nets)} 本、{len(res)} 通り\n- 書込みの合図が出たもの: {sum(r[1] > 0 for r in res)}")
    show("**合図が出たのに RL1 が HOLD でない**", [r for r in res if r[1] and r[2] != HOLD]); show("**停電の後、照合も解除もせずに走った**", [r for r in res if r[1] and r[3]]); show("**停電の後、照合せずに解除して走った**", [r for r in res if r[1] and r[4] and not r[3]])
    show("点検 1・2: HOLD なのに走った、または照合せずに解除して走った", [r for r in res if r[5]]); show("点検 3: 違う語を合ったと数えた", [r for r in res if r[6]]); show("点検 4: 番地を飛ばしたのに数えた、または番地が動いた", [r for r in res if r[8]])


if __name__ == "__main__":
    init()
    if sys.argv[1] == "stuck": faults([n for n in NEAR + MANY if SES or n not in ("SES", "SSET_n", "SCLR_n", "RELD")])
    else: {"quick": quick, "full": full, "glitch": glitches, "bits": bits}[sys.argv[1]]()
