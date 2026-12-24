"""スロットの枠で、いまの設計値が枠ちょうどの所を並べる（README 3.2 節の注記の出どころ）。標準ライブラリのみ。
使い方: リポジトリの直下で  py -3 -B work-in-progress/2026-12-22_slot_budget/slot_tight.py
枠と計算は slot_budget.py のまま（このファイルは表を変えない）。値は card.json と hw/elec の設計値で、実測ではない。"""
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import slot_budget as S

def span(nets):
    b, lo = S.split(nets[0])
    if lo is None: return '`・`'.join(nets)                  # 番号の無い線は名前を並べる
    return nets[0] if len(nets) == 1 else f'{b}{lo}〜{S.split(nets[-1])[1]}'

def main():
    load, drive, miss = S.loads()
    ins, outs, total = defaultdict(list), defaultdict(list), {}
    for net in sorted(load, key=lambda n: (S.split(n)[0], S.split(n)[1] or 0)):
        base = S.split(net)[0] if S.split(net)[0] in S.DRIVE else net
        if base not in S.DRIVE: continue
        dc, dl, dh = S.DRIVE[base]
        for d, got in S.cases(net, load, drive, dc, S.ALSO.get(base, [])):
            dev, ol, oh = drive[net][d]
            side = ('L' if abs(ol - dl) < 1e-9 else '') + ('H' if dh and abs(oh - dh) < 1e-6 else '')
            if side: outs[(d, dev, side, dl, dh)].append(net)
            for c, (l, h) in got.items():
                lim = S.limit(net, c)
                side = ('L' if abs(l - lim[0]) < 1e-6 else '') + ('H' if lim[1] and abs(h - lim[1]) < 1e-6 else '')
                if side: ins[(c, d, side, lim)].append(net)
            sl, sh = (sum(S.limit(net, c)[i] for c in S.CARDS if S.limit(net, c)) for i in (0, 1))
            total[net] = (sum(l for l, _ in got.values()), sum(h for _, h in got.values()), sl, sh, dl, dh)
    word = {'LH': 'L・H とも', 'L': 'L だけ', 'H': 'H だけ'}
    print('## いまの負荷が入力の枠ちょうどの入力（L mA / H µA）')
    for (c, d, side, lim), nets in sorted(ins.items(), key=lambda k: (S.CARDS.index(k[0][0]), k[0][2] != 'LH')):
        print(f'| {c} | `{span(nets)}` | {lim[0]:g} / {lim[1]:g} | {word[side]} | {d} が駆動 |')
    print('\n## 出力の保証が、いまの駆動 IC の規格値ちょうどの線（L mA / H µA）')
    for (d, dev, side, dl, dh), nets in sorted(outs.items(), key=lambda k: (S.CARDS.index(k[0][0]), k[0][2] != 'LH')):
        print(f'| `{span(nets)}` | {d} | {dev} | {dl:g} / {dh:g} | {word[side]} |')
    print('\n## 線ごとの余り（いま / 入力の枠の合計 / 出力の保証 → 入力の枠に対する余り、保証に対する余り）')
    for net in ('T3_n', 'RST_n', 'CN_n', 'B0', 'IR8'):
        nl, nh, sl, sh, dl, dh = total[net]
        print(f'| `{net}` | {nl:.3f} / {nh:.0f} | {sl:.2f} / {sh:g} | {dl:g} / {dh:g} | {sl-nl:.3f} / {sh-nh:.0f} | {dl-sl:.2f} / {dh-sh:g} |')
    return bool(miss)

if __name__ == '__main__': sys.exit(main())
