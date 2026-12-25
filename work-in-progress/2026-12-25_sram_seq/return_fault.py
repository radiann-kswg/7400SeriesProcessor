"""3 回送る手順で、線が短い間だけ化ける故障と、終わりの受け方の比較（机上の模型。審査前、採用していない）。

    python3 -B return_fault.py          Codex の反例の再現と、正常な語（電源を入れた後から）。約 2 分
    python3 -B return_fault.py all      手順の線の全部を、L・H へ 3 us と 16 ms だけ化けさせる（4 並列）
    python3 -B return_fault.py stuck    形 3 を seq.py の試験（正常な 1 語 400 回、線 1 本の固着）に通す。約 9 分

終わりの受け方は 4 つ。seq.py の配線の写しに重ねる。足の番号は模型の中の割り当て。
    0   seq.py のまま（番地を進める合図は DONE_n、書込み中を消す合図は U8 で 1 周保った END_n）
    1   番地を進める合図も END_n から取る（Codex の 1 回案。IC は増えない）
    2   DONE の正の値を UPD ごとに 2 回続けて見る（Codex の 2 回案。T8 = 74x00 を 1 個）
    3   この文書の案。T8 を 74x10 にして、2 回続けて見る判定に最後の段 Q22 を足し、番地の合図と書込み中を消す合図を別の FF から出す（IC は 2 と同じ数）
"""
import sys
from collections import Counter
from multiprocessing import Pool
import seq

BASE = seq.parts
FORMS = (0, 1, 2, 3)
_logic = seq.logic


def logic(part, g, q, up):
    if part == "74x10": return {12: 1 - (g(1) & g(2) & g(13)), 6: 1 - (g(3) & g(4) & g(5)), 8: 1 - (g(9) & g(10) & g(11))}
    return _logic(part, g, q, up)


def parts(form):
    ic = BASE(); u8, u14, t6 = ic["U8"][1], ic["U14"][1], ic["T6"][1]
    if form: u14[5] = "END_n"
    if form > 1: u8.update({13: "NOW", 12: "PREV", 14: "BOTH", 15: "QUAL"})
    if form == 2:
        ic["T8"] = ("74x00", {1: "DONE_n", 2: "DONE_n", 3: "NOW", 4: "NOW", 5: "PREV", 6: "BOTH_n", 9: "BOTH_n", 10: "BOTH_n", 8: "BOTH", 12: "QUAL", 13: "QUAL", 11: "END_n"})
    if form == 3:
        t6.update({12: "DONE_n", 13: "VCC", 11: "NOW"})                    # 余っている XOR を反転に使う
        ic["T8"] = ("74x10", {1: "NOW", 2: "PREV", 13: "Q22", 12: "BOTH_n", 3: "BOTH_n", 4: "BOTH_n", 5: "BOTH_n", 6: "BOTH", 9: "QUAL", 10: "QUAL", 11: "QUAL", 8: "END_n"})
        u8.update({17: "BOTH_n", 16: "END2_n"}); u14[12] = "END2_n"        # 書込み中を消す側は、負の値を別の FF に取る（電源を入れた直後は L で害が無い）
    return ic


def set_form(form): seq.parts = lambda: parts(form); seq.logic = logic


def run(seed, net=None, x=0, at=0, width=3000, mute=""):
    """1 語。net を、WI を離した at ns 後から width ns だけ x にする。返すのは 進んだ数・書いた数・ERR・LOCK。"""
    b = seq.Bench(seed, mute=mute); b.key()
    if net:
        b.go(at); old = b.v[net]; b.fault(net, x); b.go(width); del b.stuck[net]
        drv = [(r, k) for r, (_, p) in b.ic.items() for k, n in p.items() if n == net and k in seq.logic(b.ic[r][0], lambda q: b.v[p[q]], b.q[r][:], ())]
        for r, _ in drv: b.eval(r, ())
        if not drv: b.put(net, old)
    b.go(80_000_000)
    if b.v["LOCK"] and not b.v["ERR"]: b.go(240_000_000)
    return b.ups, b.writes, b.v["ERR"], b.v["LOCK"]


def boot(seed):
    """電源を入れてから 1 語めまでに、番地を進める合図の立上りが何回出るか（本来 0 回。seq.Bench は 25 ms まで数えない）。"""
    b = seq.Bench.__new__(seq.Bench); n = [0]; put = seq.Bench.put
    def watch(s, net, x):
        was = s.v.get(net); put(s, net, x)
        if net == "UP_n" and was == 0 and s.v[net] == 1 and s.v.get("POR_n"): n[0] += 1
    seq.Bench.put = watch
    try: b.__init__(seed)
    finally: seq.Bench.put = put
    b.go(20_000_000); return n[0]


def job(j):
    form, net, x, width, at, seed, mute = j; set_form(form)
    up, wr, err, lock = run(seed, net, x, at, width, mute)
    return j, ("書かずに番地が進んだ" if up and not wr else "番地が余分に進んだ" if up > 1 else "正しく終わる" if (up, wr) == (1, 1) else "書いたが進まない" if wr else "何も書かない") + ("・異常の印" if err else "")


CASES = [("故障なし",), ("OK_n", 2_720_000), ("DONE_n", 400_000), ("DONE_n", 6_419_000, 3000, "記録"), ("OK_n", 6_419_000, 3000, "結果"), ("OK_n", 6_419_000, 16_000_000, "結果"),
         ("DONE_n", 6_419_000, 16_000_000, "記録"), ("END_n", 400_000), ("END2_n", 400_000), ("FAULT_n", 6_419_000)]

if __name__ == "__main__":
    if "stuck" in sys.argv: set_form(3); seq.main()
    elif "all" not in sys.argv:
        print("進んだ数・書いた数・ERR・LOCK（種 7、L へ）\n\n|線|WI から us|長さ us|返らない応答|0|1|2|3|\n|---|---:|---:|---|---|---|---|---|")
        for c in CASES:
            net, at, w, mute = (*c, *(0, 0, 3000, "")[len(c):]); out = []
            for f in FORMS:
                set_form(f); has = net == "故障なし" or any(net in p.values() for _, p in parts(f).values())
                out.append("".join(map(str, run(7, None if net == "故障なし" else net, 0, at, w, mute))) if has else "—")
            print(f"|{net}|{at/1000:.0f}|{w/1000:.0f}|{mute or '—'}|" + "|".join(out) + "|")
        for f in FORMS:
            set_form(f); n = sum(r not in seq.SHARED for r in parts(f)); ok = Counter()
            for seed in range(40):
                b = seq.Bench(seed)
                for _ in range(3): ok[seq.name(b.word())] += 1
            print(f"\n形 {f}（{n} 個）: 正常な 3 語 × 40 = {dict(ok)}。電源を入れた後、1 語めの前に番地が進む種 {sum(boot(s) > 0 for s in range(40))}／40")
    else:
        for f in FORMS:
            nets = sorted({n for r, (_, p) in parts(f).items() for n in p.values()} - {"VCC", "GND", "NC", "RUN", "RUNQ", "RUNX", "FZ_n", "RDY2", "LBUF_n", "WRM", "G0", "G1", "W0", "W1", "UPD", "P1", "POR_n", "WI_n", "RI_n"})
            jobs = [(f, n, x, w, at, 7 + k, m) for n in nets for x in (0, 1) for w in (3000, 16_000_000) for k, at in enumerate(range(100_000, 24_000_000, 3_000_000)) for m in ("", "記録")]
            c = {}
            with Pool(4) as pool:
                for j, r in pool.imap_unordered(job, jobs, chunksize=32): c.setdefault((j[6], j[3], r), Counter())[f"{j[1]}={'LH'[j[2]]}"] += 1
            print(f"\n## 形 {f}: 線 {len(nets)} 本、{len(jobs)} 通り\n", flush=True)
            for (m, w, r), x in sorted(c.items(), key=lambda a: (a[0][0], a[0][1], -sum(a[1].values()))):
                if not r.endswith("異常の印") and r not in ("正しく終わる", "何も書かない"): print(f"- {'記録が返らない場合、' if m else ''}{w/1000:.0f} us: {r} {sum(x.values())}（{'、'.join(f'{k} {v}' for k, v in sorted(x.items()))}）", flush=True)
