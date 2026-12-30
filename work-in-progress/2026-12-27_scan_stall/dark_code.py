"""消灯の点検で、線を 1 本ずつ見分ける列（設計側の 2026-12-29 の splice.py の比較の続き。机上の組合せだけ。審査前、採用していない）。

    python3 -B dark_code.py find [標本の数]    列を探す（種を固定。見つけた列は CODE に写してある）
    python3 -B dark_code.py check              CODE の 64 列を、線の切替 1〜4 回・1 標本のずれ・OR と AND で全部調べる。設計側の 10・12 標本の列も同じ数え方で調べる
    python3 -B dark_code.py long               CODE の後に bit 10〜15 を繰り返して延ばした列（設計側の 2026-12-30 の提案）を、切替 3〜6 回で全部調べる
    python3 -B dark_code.py time               点検の長さ

考え方: 64 本の列（送り 32、戻り 32 = 送りの反転）で、連続するどの 6 標本を見ても 64 本が全部違えば、違う線が正解とそろって見えるのは続けて 5 標本まで。
切替が k 回なら区間は k + 1 個なので、標本が 5(k + 1) を超えれば、どの組み合わせでも正解にならない。2 回なら 16 標本。
"""
import random
import sys
from itertools import combinations

CODE = [56016, 31505, 8130, 64515, 52374, 24197, 48390, 19031, 60296, 40137, 54858, 36312, 4319, 44557, 21838, 26767, 32576, 56705, 14226, 14675, 7124, 47637, 30404, 27719, 26379, 63513, 61530, 49563, 53916, 2909, 45342, 22988]      # find の出力に、設計側の提案（2026-12-29 22:08、設計枝 f6ee28a の routes.md）で 6 組の入れ替えをしたもの。0〜15 が 1 回目、16〜31 が 2 回目。先に送る bit が下位
OLD10 = [x + 256 * s for s in (1, 2) for x in (15, 23, 27, 43, 45, 51, 53, 57, 75, 77, 83, 113, 147, 163, 177, 195)]
OLD12 = [i + 64 * (63 - ((k & 21) << 1) - ((k & 42) >> 1)) for i in range(32) for k in [{11: 21, 21: 11}.get(i, i)]]


def words(pick, n):
    """pick[t][下 5 bit の組] = 次の bit。組は反転の対で同じ値を使うので、列の集まりは反転で閉じる。"""
    out = []
    for s in range(64):
        w = s
        for t in range(n - 6):
            c = w >> (t + 1) & 31; b = pick[t][min(c, 31 - c)] ^ w >> t & 1; w |= b << (t + 6)      # 同じ 5 bit を持つ 2 本（前の 1 bit だけ違う）には、違う bit を渡す
        out.append(w)
    return out
def slips(ws, n): S = set(ws); return sum((w >> 1 | f << n - 1) in S or (w << 1 & (1 << n) - 1 | f) in S for w in ws for f in (0, 1))


def times():
    """1 標本を走査の 1 周期に合わせたときの長さ（ms）。周期 55・147・432 µs は check.py の幅。"""
    print("|標本|周期 55 µs|147 µs|432 µs|\n|---|---:|---:|---:|"); [print(f"|{n}|" + "|".join(f"{n * c / 1000:.1f}" for c in (55, 147, 432)) + "|") for n in (10, 12, 16, 21, 26, 31)]


def find(n=16, seed=1):
    r = random.Random(seed); cost = lambda p: (lambda ws: sum((w.bit_count() - n // 2) ** 2 for w in ws) + slips(ws, n))(words(p, n))
    while True:
        p = [[r.randrange(2) for _ in range(16)] for _ in range(n - 6)]; c = cost(p); still = 0
        while c and still < 6000:
            q = [(r.randrange(n - 6), r.randrange(16)) for _ in range(r.choice((1, 1, 2, 3)))]
            for t, k in q: p[t][k] ^= 1
            d = cost(p); still = 0 if d < c else still + 1
            if d <= c: c = d
            else:
                for t, k in q: p[t][k] ^= 1
        if not c: return words(p, n)[:32]
        print("やり直し", c, flush=True)


def misses(al, y, n, cuts):
    """正解 y 以外の線を cuts 回切り替えて（続く 2 つは違う線）、全部の標本が正解とそろう組の数。"""
    bad = [a for a in al if a != y]; ok = lambda a, i: not (a ^ y) >> i & 1; now = [{a: 1 for a in bad if ok(a, 0)}] + [{} for _ in range(cuts)]
    for i in range(1, n):
        tot = [sum(d.values()) for d in now]; now = [{a: d.get(a, 0) + (tot[k - 1] - now[k - 1].get(a, 0) if k else 0) for a in bad if ok(a, i)} for k, d in enumerate(now)]
    return sum(now[cuts].values())


def check(tx, n):
    """正解 y の先頭から、y 以外の線だけで何標本ずつ覆えるかを欲張りに数える（どこからでも最長を取るのが最善）。覆うのに要る区間の最小 − 1 = 見逃す切替の最小の回数。"""
    m = (1 << n) - 1; al = tx + [m - x for x in tx]; assert len(set(al)) == 64; least = {}
    for y in al[32:]:
        at = parts = 0
        while at < n:
            run = max(next((i for i in range(at, n) if (a ^ y) >> i & 1), n) for a in al if a != y)
            if run == at: parts = 99; break
            at = run; parts += 1
        least[parts - 1] = least.get(parts - 1, 0) + 1
    longest = max(len(x) for a, y in combinations(al, 2) for x in format((a ^ y) ^ m, f"0{n}b").split("0"))
    many = "、".join(f"{k} 回 {sum(misses(al, y, n, k) for y in al[32:]):,}" for k in (1, 2, 3))
    half = [[m - x for x in tx[k:k + 16]] for k in (0, 16)]; same = "、".join(f"{k} 回 {sum(misses(h, y, n, k) for h in half for y in h):,}" for k in (2, 3))
    return f"{n} 標本: 列の中の H の数 {sorted({x.bit_count() for x in al})}、違う 2 本がそろって見える最長 {longest} 標本、1 標本ずれて別の列になるもの {slips(al, n)}、見逃しが起きる切替の最小の回数（正解の列の数） {dict(sorted(least.items()))}、見逃す組の数 {many}。切り替わる先を同じ回の戻り 16 本に限ると {same}"


def longer(tx, n):
    """16 標本の列の後に、bit 10〜15 を順に繰り返して n 標本にする。連続するどの 6 標本も 64 本で全部違うままになる。"""
    return [x | sum((x >> 10 + (i - 16) % 6 & 1) << i for i in range(16, n)) for x in tx]


def long():
    for n in (16, 20, 21, 25, 26, 30, 31):
        tx = longer(CODE, n); al = tx + [(1 << n) - 1 - x for x in tx]; uniq = all(len({x >> i & 63 for x in al}) == 64 for i in range(n - 5))
        print(f"- {n} 標本: 連続するどの 6 標本も 64 本で違う {uniq}、1 標本ずれて別の列になるもの {slips(al, n)}、見逃す組の数 " + "、".join(f"{k} 回 {sum(misses(al, y, n, k) for y in al[32:]):,}" for k in (3, 4, 5, 6)))


if __name__ == "__main__":
    if sys.argv[1] == "find": n = int((sys.argv + ["16"])[2]); ws = find(n); print(ws); print(check(ws, n))
    elif sys.argv[1] == "time": times()
    elif sys.argv[1] == "long": long()
    else:
        for tx, n in ((OLD10, 10), (OLD12, 12), (CODE, 16)): print("-", check(tx, n))
