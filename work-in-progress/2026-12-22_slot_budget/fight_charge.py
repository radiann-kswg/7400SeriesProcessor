"""問い K の切る配線（回路の担当の ../2026-12-24_loader_mark16/fight_cut.py の mrsb）で、切れるまでの間に、どの線が何 ms ぶつかるかを線ごとに数える（机上の模型。実測ではない。README 8.16 節）。
回路の担当の fight_pairs.py は、1 組ごとに「いちばん長い線の合計」だけを残す。ここは同じ組・同じ手順を kernel.py（C。GPU か CPU 4 本）で回し、PD 16 本と RQ 16 本の合計を全部残して、
IC 1 個（PD・RQ の 8 本ずつ）に重なる時間と、枠の 8.14 節の電流（直列抵抗 680 Ω・1 kΩ・620 Ω の 2 段）を掛けた熱の上限を出す。模型・配線・故障の組・判定は回路の担当のまま（読むだけ）。
使い方: python3 -B fight_charge.py [絞る | 全部 | 1つ] [形,形…] [種,種…]     既定 = 絞る mrsb,82 7（約 1 分）。全部は 1 つの形・1 つの種で約 7 分（CPU 4 本）
  絞る = 1 か所目を fight_cut.py の FIRST の 10 通りに絞った組。全部 = 制御の線と IC 1 個の全出力を 2 つずつ全部の組。1つ = 同じ故障を 1 か所だけ（RQ がぶつかる故障の一覧も出す）"""
import sys, time
from itertools import combinations
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / '2026-12-24_loader_mark16'))
import kernel as K, fight_cut as F, fight_pairs as FP

MA = {'680 Ω': (16.25, 8.13), '1 kΩ': (11.05, 5.53), '620 Ω の 2 段': (5.94, 5.94)}   # 8.14 節。記憶の足 1 本（押し直しも含める側）、ローダの出力 1 本。5.25 V、抵抗 −5 %
GROUP = {'PD0〜7': range(0, 8), 'PD8〜15': range(8, 16), 'RQ0〜7': range(16, 24), 'RQ8〜15': range(24, 32)}
TAIL = [(8,), K.GO(10), (9, 2000), K.GO(6), (9, 2000), (10,), K.GO(F.LATE), (9, 2000), K.GO(6), (9, 2000)]   # fight_pairs.py の sweep と同じ（10 ms で止まっていれば 16 ms まで）


def sweep(form, seed, pairs):
    """pairs = (時刻, 1 つ目, 2 つ目か None)。返すのは、組ごとの線 32 本の合計（ns）、終わりにぶつかっていた線、異常の印。"""
    base = {r: FP.start(form, seed, r) for r in (0, 1)}; whens = list(F.WHEN); s0 = base[0]; no = {n: i for i, n in enumerate(sorted(s0.v))}
    bases = [base[int(w == '実行中')] for w in whens]; warm = [[K.KEY(1), K.GO(w)] if isinstance(w, int) else [] for w in whens]; made = {}
    def nets(a):
        if a not in made: made[a] = dict(F.expand(s0, a)) if a else {}
        return made[a]
    acc = np.zeros((len(pairs), 32), np.int64); on = np.zeros(len(pairs), np.uint32); lamp = np.zeros(len(pairs), bool); lost = []
    for i in range(0, len(pairs), FP.BATCH):
        part = pairs[i:i + FP.BATCH]; v, _ = K.simulate(bases, [(whens.index(w), [(5, no[k], 0, x) for k, x in {**nets(a), **nets(b)}.items()] + TAIL) for w, a, b in part], warm=warm)
        for j, x in enumerate(v, i):
            if x is None: lost.append(j); continue          # 入れ物があふれた組。数は下で出す
            y = x.x; acc[j] = y['acc']; on[j] = y['on']; lamp[j] = bool(F.H.lamp(x))
    return acc, on, lamp, lost


def report(form, seed, mode):
    t = time.time(); two = F.second(FP.start(form, seed, 0))
    pairs = [(w, a, b) for w in F.WHEN for a, b in (combinations(two, 2) if mode == '全部' else ((a, None) for a in two) if mode == '1つ' else ((a, b) for a in F.FIRST for b in two))]
    acc, on, lamp, lost = sweep(form, seed, pairs); ms = acc / 1e6; keep = np.ones(len(pairs), bool); keep[lost] = False; stop = keep & (on == 0); top = ms.max(1)
    name = lambda j: f'{pairs[j][0]}、{pairs[j][1]}' + (f' × {pairs[j][2]}' if pairs[j][2] else '')
    print(f'## {form}、種 {seed}、{mode}: {len(pairs):,} 組（模型の外へ出た組 {len(lost)}、{time.time() - t:.0f} 秒、{"GPU" if K.GPU else "CPU 4 本"}）')
    print(f'続く組 {int((keep & (on != 0)).sum()):,}（印なし {int((keep & (on != 0) & ~lamp).sum())}）。止まった組 {int(stop.sum()):,} のうち、いちばん長い線が 16 ms を超える組 {int((stop & (top > 16)).sum()):,}、最長 {top[stop].max():.1f} ms')
    if not stop.any(): return
    j = int(np.where(stop, ms.sum(1), -1).argmax()); n = (ms > 1).sum(1)
    print(f'止まった組で、線 32 本の合計がいちばん大きい組: {ms[j].sum():.0f} 本·ms（{name(j)}。1 ms を超える線 {int(n[j])} 本、いちばん長い線 {top[j]:.1f} ms）')
    print(f'1 ms を超えてぶつかる線の数: 最大 {int(n[stop].max())} 本。16 ms を超える組に限ると ' + '、'.join(f'{k} 本 {int(((n == k) & stop & (top > 16)).sum())} 組' for k in sorted(set(n[stop & (top > 16)].tolist()))))
    print('\n|8 本の組|合計の最大（本·ms）|その組のいちばん長い線（ms）|8 本とも 1 ms を超える組|' + '|'.join(f'{k}: 熱の上限（J）' for k in MA) + '|\n|---|---:|---:|---:|' + '---:|' * len(MA))
    for g, r in GROUP.items():
        s = np.where(stop, ms[:, list(r)].sum(1), -1); j = int(s.argmax()); full = int((stop & ((ms[:, list(r)] > 1).all(1))).sum()); side = 0 if g.startswith('PD') else 1
        print(f'|{g}|{s[j]:.0f}|{ms[j, list(r)].max():.1f}|{full:,}|' + '|'.join(f'{s[j] * 1e-3 * a[side] * 1e-3 * 5.25:.3f}' for a in MA.values()) + '|')
    print('（熱の上限 = 合計の時間 × 足 1 本の電流 × 5.25 V。ぶつかりの電力が全部その IC の中で熱になると置いた上限で、PD は記憶の足の値を使った。RQ の列は、RQ にも同じ抵抗を入れたと仮定したときのローダの出力の値で、いまの 56 本は RQ に掛からない）', flush=True)
    if mode == '1つ':
        rq = ms[:, 16:]; pd = ms[:, :16]
        for bus, m in (('RQ', rq), ('PD', pd)):
            hit = [j for j in np.argsort(-m.max(1)) if keep[j] and m[j].max() > .001]
            print(f'{bus} が 1 µs を超えてぶつかる故障 1 か所: {len(hit)} 通り。長い順に ' + '、'.join(f'{name(j)}（{m[j].max():.1f} ms、{int((m[j] > .001).sum())} 本{"、続く" if on[j] else ""}）' for j in hit[:12]), flush=True)


if __name__ == '__main__':
    a = sys.argv[1:] + ['絞る', 'mrsb,82', '7'][len(sys.argv) - 1:]
    for form in a[1].split(','):
        for seed in map(int, a[2].split(',')): report(form, seed, a[0])
