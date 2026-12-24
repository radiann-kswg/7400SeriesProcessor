"""片方ずつ試す点検（../2026-12-24_side_check/）の 4 場面で、46 種の故障が見えるかを、こちらの模型で確かめる（2026-12-24。机上・審査待ち）。

使い方: python3 -B side_seen.py [状態の数]　（既定は 128。4 並列で約 1 分）

- 故障の名前と側は side_check.md の表から読む。模型は recheck.py の `wait` の形（7400SeriesEmulator は使わない）。
- 「見える」は、IC の足の線の値の移り変わりの並びが、故障なしと違うこと（side_check.py と同じ比べ方）。
- 電源を入れた直後の FF の状態（26 個）を変えて数え直す。比べる行は 2 通り: 台本の始めから／取引の始まり（INIT_n を H にする行）から。
  始めからの比べ方には、FF の始まりの値がたまたま違うだけの差が混ざる。点検の回路が見られるのは、あとのほう。
"""
import re
import sys
from collections import Counter
from multiprocessing import Pool
import numpy as np
import recheck as R

HERE = R.HERE
ROW = re.findall(r'^\|([AB])\|([^|]+)\|([^|]+)\|[^|]+\|\d+\|', (HERE.parent / '2026-12-24_side_check/side_check.md').read_text('utf-8'), re.M)
SIDE = {n.replace('RC が働かない', '1 本目の RC low'): s for s, n, _ in ROW}
THEIRS = {n.replace('RC が働かない', '1 本目の RC low') for _, n, x in ROW if x != '無い'}  # 回路の担当の表で、正常な 1 語で違いが出る故障
PARTS = R.chips('wait')
EV = {n: (f, dict(dict(a=24, b=24), **kw)) for n, f, kw in R.every(PARTS)}
NETS = sorted({n for p in PARTS for n in p['pins'].values() if n not in ('VCC', 'GND') and not n.startswith('NC')} - set(R.INPUTS) | {'HOT', 'HOT2', 'EXPA_n', 'EXPB_n', 'WR_n'})
FROM = len(R.HEAD) + 1
WORD = '正常な 1 語'
back = lambda n: [{n: 0}, {}, {n: 1}]
SCENE = {'離脱と停止': dict(cut=7, half=1, event=[{'LINK': 0}, {'LINK': 1}], stop='both'), 'STOP': dict(cut=0, half=0, event=back('STOP')),
         'INIT_n': dict(cut=0, half=0, event=back('INIT_n')), '電源': dict(cut=0, half=0, event=back('A')), '電源と停止': dict(cut=7, half=1, event=[{'A': 0}], stop='both')}
SETS = {'回路の担当の 4 場面': ['離脱と停止', 'STOP', 'INIT_n', '電源'], '4 つ目を「電源と停止」に替えた 4 場面': ['離脱と停止', 'STOP', 'INIT_n', '電源と停止']}
SCRIPT = {k: R.script(**s) for k, s in SCENE.items()} | {WORD: R.HEAD + [x for t in R.STEPS for x in (t, {'TICK': 1}, {'TICK': 0})]}


def trace(name, k):
    f, kw = EV.get(name, (None, dict(a=24, b=24)))
    rows = R.sel(R.run(SCRIPT[k], PARTS, f, **kw))
    seq = lambda r: {n: tuple(v[n] for i, v in enumerate(r) if i == 0 or v[n] != r[i - 1][n]) for n in NETS}
    return seq(rows), seq([v for v in rows if v['index'] >= FROM])


def one(up):
    """電源直後の状態 1 通りで、故障ごと・場面ごとの違う線。[始めから, 取引から]"""
    R.POWER = up
    base = {k: trace(None, k) for k in SCRIPT}
    out = ({}, {})
    for n in SIDE:
        got = {k: trace(n, k) for k in SCRIPT}
        for w in (0, 1):
            out[w][n] = {k: frozenset(x for x in NETS if got[k][w][x] != base[k][w][x]) for k in SCRIPT}
    return out


def main(count):
    n = 2 * sum(p['part'] == '74x74' for p in PARTS)
    one1, rng = np.eye(n, dtype=int), np.random.default_rng(1224)
    ups = np.vstack([np.zeros((1, n), int), np.ones((1, n), int), one1, 1 - one1, rng.integers(0, 2, (128, n))])[:count].tolist()
    print(f"故障 {len(SIDE)} 種（A {list(SIDE.values()).count('A')}・B {list(SIDE.values()).count('B')}）、線 {len(NETS)} 本、電源直後の状態 {len(ups)} 通り")
    with Pool(4) as pool:
        got = pool.map(one, ups, chunksize=4)
    for w, how in enumerate(('台本の始めから', '取引の始まりから')):
        g = [x[w] for x in got]
        word = Counter(f for s in g for f in s if s[f][WORD])
        print(f"\n{how}比べる\n- 正常な 1 語で見える: どの状態でも {sum(c == len(g) for c in word.values())} 種、どれかの状態で {len(word)} 種（回路の担当の {len(THEIRS)} 種と{'同じ' if set(word) == THEIRS else '違う'}）")
        for name, ks in SETS.items():
            miss = Counter(f for s in g for f in s if not any(s[f][k] for k in ks))
            print(f"- {name}で見えない: " + ('、'.join(f'{f}（{c}／{len(g)} 通り）' for f, c in miss.items()) or '無い'))
            if w:  # どの状態でも同じ線で見えるものだけを使い、線を欲張りに選ぶ
                sure = {f: {(k, x) for k in ks for x in frozenset.intersection(*[s[f][k] for s in g])} for f in SIDE}
                sure, pick = {f: {x for _, x in v} for f, v in sure.items() if v}, []
                m = len(sure)
                while sure:
                    x = max(NETS, key=lambda x: sum(x in v for v in sure.values()))
                    pick.append(f"{x}（{sum(x in v for v in sure.values())}）")
                    sure = {f: v for f, v in sure.items() if x not in v}
                print(f"  どの状態でも同じ線に出るのは {m} 種。見る線（欲張り法）{len(pick)} 本: {'、'.join(pick)}")


if __name__ == '__main__':
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 128)
