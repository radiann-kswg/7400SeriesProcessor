"""1 語の終わりの消去を、出口の禁止（clear.py の mask）より後に遅らせる形を試す（机上の模型。審査前、採用していない）。

    python3 -B clear_late.py     約 3 分（4 並列）

設計側（Codex、2026-12-26 03:59、設計枝 845c06a の clear_stop.md）の案を、clear.py の 7 線の AND を足した形へ、設計側の道具を使わずに組み直したもの。
    T13 74x74  CLR_n を TICK で 2 回受ける（C1、C2）。T1〜T3 の 9 番を CLR_n でなく C2 へ。出口の AND は元の CLR_n のまま
    wait       消し終わるまで WI を受けない: WRMC = WRM AND C2_n（M2 の空き）を U22 の 2 番へ。IC は増えない。設計側は S3 の 12 番へ入れている
body は土台の 13 個。watch = watch.py のまま（「書けた」の線 DONE_n が L の間だけ送る）。P = 設計側の 2026-12-25 の「完了 P」（join.md の表の配線。T8 の空き、T9 74x32、T10 74x74）を watch3 に足したもの。
"""
from collections import Counter
from multiprocessing import Pool
import clear as C

US, MS = 1000, 1_000_000
FORMS = {"mask": (0, 0), "late": (1, 0), "wait": (1, 1)}
KINDS = [(b, f) for b in ("watch", "P") for f in FORMS]
CLOCKS = ("TICK", "P1", "UPD")


def body_p():
    """送る前に、完了の合図が 2 回続き、異常が無いことを確かめ、P1 で 1 拍受けてから出す（設計側の案）。"""
    ic = C.W.parts("watch3"); ic["T8"][1].update({10: "LOCKQ", 11: "PREV"}); ic["U14"][1].update({12: "FREE_n", 5: "SEND_n"})
    ic["T9"] = ("74x32", {1: "END_n", 2: "END2_n", 3: "A_n", 4: "END_n", 5: "END2_n", 6: "B_n", 9: "A_n", 10: "ERR", 8: "HOLD_n", 12: "B_n", 13: "ERR", 11: "STEP_n"})
    ic["T10"] = ("74x74", {1: "VCC", 2: "HOLD_n", 3: "P1", 4: "POR_n", 5: "FREE_n", 6: "NC", 8: "NC", 9: "SEND_n", 10: "POR_n", 11: "P1", 12: "STEP_n", 13: "VCC"})
    return ic


def parts(body, form):
    late, wait = FORMS[form]; ic = C.parts(1, body_p() if body == "P" else None)
    if late:
        ic["T13"] = ("74x74", {1: "POR_n", 2: "CLR_n", 3: "TICK", 4: "VCC", 5: "C1", 6: "NC", 8: "C2_n", 9: "C2", 10: "VCC", 11: "TICK", 12: "C1", 13: "POR_n"})
        for r in ("T1", "T2", "T3"): assert ic[r][1][9] == "CLR_n"; ic[r][1][9] = "C2"
    if wait: assert ic["M2"][1][12] == ic["M2"][1][13] == "GND" and ic["U22"][1][2] == "WRM"; ic["M2"][1].update({12: "WRM", 13: "C2_n", 11: "WRMC"}); ic["U22"][1][2] = "WRMC"
    return ic


def bench(kind, seed, lag=0):
    C.W.seq.parts = lambda: parts(*kind); C.W.seq.logic = C.W.logic; b = C.Bench(seed); b.d["D", 2] = lag; b.seen = {}; return b


def quiet(b): return all(b.v[n] == (n in ("PWE_n", "LOE_n")) for n in C.LINES)


def pulses(job):
    form, lag, seed = job; b = bench(form, seed, lag); out = []
    for _ in range(2): b.seen = {}; r = b.word(); assert r == (1, 1, 0, 0), (job, r); out.append([n for n, t in b.seen.items() if len(t) > 2 * C.LINES[n]])
    return out


def until(b, net, x, limit=120 * MS):
    end = b.t + limit
    while b.v[net] != x: b.go(50); assert b.t < end, net


def hold(b, nets):
    for n in nets: b.fault(n, b.v[n])


def free(b, nets):
    for n in nets: del b.stuck[n]
    b.eval("T7", ())


def restart(job):
    """1 語を書き終えた直後に時計を止め、12 ms 後に WI、10 ms 後に時計を戻す。戻してから次の語も 1 つ書く。"""
    form, seed, nets, us = job; b = bench(form, seed); b.key(); until(b, "Q22", 1); until(b, "CLR_n", 0); assert b.writes == 1 and not b.v["LOCK"]; b.go(us * US)
    hold(b, nets); b.go(12 * MS); b.key(); b.go(1 * MS); lamp = b.v["LOCK"]; b.go(9 * MS); free(b, nets); b.go(100 * MS)
    a = b.ups, b.writes, b.v["ERR"]; return job, a, lamp, b.word()


def edge(job):
    """FIRE が出て 1 us 後に時計を全部止める。trip なら同時に FAULT_n を L。2 ms 後の線と、戻した後。"""
    form, seed, trip = job; b = bench(form, seed); b.key(); until(b, "FIRE", 1); b.go(1 * US); hold(b, CLOCKS); t = b.t
    if trip: b.put("FAULT_n", 0)
    b.go(2 * MS); q, f = quiet(b), b.v["FIRE"]; last = max((x[-1] for x in b.seen.values() if x and x[-1] > t), default=t) - t
    free(b, CLOCKS); b.go(100 * MS); return job, q, f, last, (b.ups, b.writes, b.v["ERR"])


def race(job):
    """見張り（ALM_n）が異常にした gap ns 後に、pmem の「書けた」（OK_n の L）が届く。最後の段 Q22 が立った後。"""
    form, seed, gap = job; b = bench(form, seed); b.mute = "結果"; b.key(); until(b, "Q22", 1); b.go(3 * MS); assert b.v["OK_n"] and not b.v["ERR"]
    b.fault("ALM_n", 0); b.go(gap); b.put("OK_n", 0); b.go(100 * MS); return job, (b.ups, b.v["ERR"])


if __name__ == "__main__":
    with Pool(4) as pool:
        print("## 終わりの余分なパルス（種 1〜24 × 2 語）", flush=True)
        for form, lag in [((k, f), x) for k in ("watch", "P") for f, x in (("mask", 0), ("mask", 20), ("mask", 40), ("mask", 100), ("late", 100), ("wait", 100), ("wait", 60_000), ("wait", 200_000))]:
            got = [w for r in pool.imap(pulses, [(form, lag, s) for s in range(1, 25)]) for w in r]
            print(f"- {'・'.join(form)}、禁止の遅れ {lag} ns: {sum(map(bool, got))}/{len(got)} 語（{dict(Counter(n for w in got for n in w))}）", flush=True)
        for title, fn, jobs, key in (
                ("書き終えた直後に時計が止まり、WI を押してから戻る（通しで 進んだ数・書いた数・印）、WI のとき書込み中の灯、戻った後の次の語", restart, [(f, s, n, us) for f in KINDS for n in (("TICK",), CLOCKS) for us in (1, 75, 300) for s in range(1, 13)], lambda j: ("・".join(j[0]), "・".join(j[2]), f"{j[3]} us 後")),
                ("FIRE の途中で時計が止まる（全線が待機の値か・FIRE・最後に動いた線まで ns・戻した後）", edge, [(f, s, t) for f in KINDS for t in (0, 1) for s in range(1, 13)], lambda j: ("・".join(j[0]), "FAULT_n も L" if j[2] else "時計だけ")),
                ("見張りが異常にした後に「書けた」が届く（進んだ数・印）", race, [(f, s, g) for f in KINDS for g in (0, 200, 60_000, 120_000, 180_000, 240_000, 300_000, 1_000_000) for s in range(1, 13)], lambda j: ("・".join(j[0]), f"{j[2]} ns 後"))):
            print(f"\n## {title}", flush=True); got = pool.map(fn, jobs, chunksize=4)
            for k in dict.fromkeys(key(j) for j in jobs):
                g = [r[1:] for r in got if key(r[0]) == k]
                if fn is edge: print("-", *k, dict(Counter((r[0], r[1], r[3]) for r in g)), f"{min(r[2] for r in g)}〜{max(r[2] for r in g)} ns", flush=True)
                else: print("-", *k, dict(Counter(r if len(r) > 1 else r[0] for r in g)), flush=True)
