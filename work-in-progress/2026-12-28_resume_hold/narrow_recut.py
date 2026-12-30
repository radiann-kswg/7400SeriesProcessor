"""narrow.py の形で、照合で止まった 03h を直している途中にもう一度停電すると、戻れるか（机上の模型。審査前）。

    python3 -B narrow_recut.py go         停電の時刻 12 点。03h・00h を書き直せるかと、DISCARD の後に書き直せるか（元の 111 個の形は narrow_recut.py go 111）
"""
from copy import deepcopy
from multiprocessing import Pool
import narrow as N
T, S, W, X = N.T, N.S, N.W, N.X; LA, WORD, OLD = N.LA, N.WORD, N.OLD


def one(ms):
    p = S.cut(); assert W.put1(p, LA, WORD)[0] and W.put1(p, 0, OLD)[0]; p.mem_bad = 3; [S.check(p, i, (OLD ^ i) ^ (i == 3)) for i in range(4)]
    out = []
    for discard in (0, 1):
        t = S.begin(deepcopy(p), 3, 0x1111, ms); at = f"{t.word(0):04X}", f"{t.word(3):04X}", S.flags(t)
        if discard: S.press(t)
        a = W.put1(t, 3, 0x1111)[:2]; n = S.check(t, 0, OLD); b = W.put1(t, 0, OLD)[:2]
        ns = [S.check(t, i, OLD ^ i if i != 3 else 0x1111) for i in range(6)]; c = None
        if ns[3:] == [3, 3, 3]: c = W.put1(t, 3, 0x1111)[:2], W.put1(t, 0, OLD)[:2], [S.check(t, i, OLD ^ i if i != 3 else 0x1111) for i in range(6)]
        out.append((a, n, b, ns, c, S.old(t), X.run(t)))
    return ms, at, out


if __name__ == "__main__":
    with Pool(4, T.init) as p:
        for ms, at, out in p.imap(one, [17, 18, 20, 25, 40, 60, 70, 80, 90, 100, 110, 120]):
            print(f"{ms} ms で停電: 00h・03h・印（WIP・SEAL） {at}")
            for k, r in zip(("そのまま", "DISCARD の後"), out): print(f"  {k}: 03h を書く {r[0]}、00h の照合の数 {r[1]}、00h を書く {r[2]}、照合 00〜05h {r[3]}、03h で止まったら 03h・00h を書いて照合 {r[4]}、封 {r[5]}、走った {r[6]}", flush=True)
