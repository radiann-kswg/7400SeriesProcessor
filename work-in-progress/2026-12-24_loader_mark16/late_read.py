"""記録の EEPROM が中で書いている間（最長約 10 ms）に、その出力を出させない形 mrsb5w（机上の模型。審査前、採用していない）。IC 0 増。

    python3 -B late_read.py when [形 …]      正常な 1 語で、記録への最後の合図から読み返しが始まるまでと、中の書込みに重なる時間（種 7・12・23）
    python3 -B late_read.py good|sweep|alarm|one|diff …   fight_cut.py と同じ試験。形に mrsb5w も書ける

いまの形（mrsb5 も 82 も同じ）は、最後の合図から約 0.06 ms で読み返しを始める。中の書込みは続いているので、読み返しの電流と必ず重なる。
mrsb5w は、読み返しを 1 組の 4 つ目の区間（W1 = W0 = 1）だけにする。結果を取る VZ_n は同じ区間の終わりなので、取る時刻は変わらない。
    N16 の 2 つ目の 74x20: 入力が 4 本とも LONG の反転だった。GY0・LOEW_n・W0・W1 を入れて EOE_n を作る
    M9 の 4〜6 番 74x00: EOE_n を作っていた門。空くので、LONG の反転（LONG_n）に使う
"""
import sys
import fight_cut as F

BASE = F.wire
MOVE = [("M9", 4, "GY0", "LONG"), ("M9", 5, "LOEW_n", "LONG"), ("M9", 6, "EOE_n", "LONG_n"), ("N16", 9, "LONG", "GY0"), ("N16", 10, "LONG", "LOEW_n"), ("N16", 12, "LONG", "W0"), ("N16", 13, "LONG", "W1"), ("N16", 8, "LONG_n", "EOE_n")]


def late(was):
    def more(part):
        new = was(part); by = {n[0]: n[3] for n in new}
        for ref, k, a, b in MOVE: d, p = (by[ref], "p") if ref in by else (part[ref]["pins"], ""); assert d[f"{p}{k}"] == a, (ref, k, d[f"{p}{k}"]); d[f"{p}{k}"] = b
        return new
    return more


F.wire = lambda form, was: late(BASE(form[:-1], was)) if form[-1] == "w" else BASE(form, was); F.FORMS["mrsb5w"] = 82


def when(job):
    form, seed = job; F.init(form); Old = F.G.S; log = []
    class S(Old):
        def put(s, net, x, who):
            was = s.v.get(net); super().put(net, x, who)
            if net in ("PWER_n", "EOE_n", "GY0_n", "VZ_n") and s.v.get(net) != was: log.append((s.t, net, s.v[net]))
    F.G.S = S; s = S(seed, lambda a: F.OLD); s.load(F.LA, F.WORD); s.switch(write=1); log.clear(); F.V.WAIT = F.G.WAIT; F.V.press(s); F.G.S = Old
    end = max(t for t, n, x in log if n == "PWER_n"); on = [t for t, n, x in log if n == "EOE_n" and x == 0 and t > end][0]; off = [t for t, n, x in log if n == "EOE_n" and x == 1 and t > on][0]; vz = [t for t, n, x in log if n == "VZ_n" and x == 1 and t > on][0]; busy = 150_000 + 10_000_000
    early = sum(1 for t, n, x in log if n == "EOE_n" and x == 0 and t < end)
    return f"- {form}、種 {seed}: 最後の合図の {(on - end) / 1e6:.2f} ms 後に読み返しを始め、結果を取るのは {(vz - end) / 1e6:.2f} ms 後、終わりは {(off - end) / 1e6:.2f} ms 後。中の書込み（合図の後 {busy / 1e6} ms まで）と重なる時間 {max(0, min(off, end + busy) - on) / 1e6:.2f} ms。書く前に出した回数 {early}。書けた {s.word(F.LA) == F.WORD}、印 {F.H.lamp(s)}"


if __name__ == "__main__":
    if sys.argv[1] == "when": [print(when((f, s)), flush=True) for f in sys.argv[2:] or ("mrsb5", "mrsb5w") for s in (7, 12, 23)]
    else: import runpy; src = compile(open(F.__file__, encoding="utf-8").read().split('if __name__ == "__main__":')[1].join(["if 1:", ""]), "fight_cut", "exec"); exec(src, F.__dict__)
