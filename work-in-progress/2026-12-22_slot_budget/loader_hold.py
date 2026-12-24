"""ローダの電流が仮の値 500 mA を超えたときの、降圧器だけが止まった場合の J10 の下がり（README 8.6 節）。ngspice 42 が要る。
使い方: リポジトリ直下で  python -B work-in-progress/2026-12-22_slot_budget/loader_hold.py   （4 並列で約 1 分）
模型・悪い側の置き方・別の解き方（hand）は 2026-12-22_power_buck/compare_hold.py のまま。負荷は nodes('alloc') の右の母板にだけ、500 mA を超えた分を足す。
部品の模型は簡単なもので、実物の試験の代わりにはならない。"""
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent/'2026-12-22_power_buck'))
import compare_hold as C
P, H, E = C.P, C.H, C.E
R, alloc = P.R, P.R.nodes('alloc')
CAP = R.OUTSIDE['J12・J13（ローダ・操作部）'][1]
R.nodes = lambda ma: dict(alloc, right=alloc['right'] + (ma - CAP)/1000)   # compare_hold の halt・hand に mA をそのまま渡せるようにする
LOADS = (CAP, 576, 606, 648)                             # 仮の値、8.7 節の EEPROM の案の全部入り（表示の故障、PD のぶつかり 1 kΩ、同 680 Ω）
PAIR = dict(cj=440, esr=(25, 15))                        # J10 側 220 µF 2 個（第 3 案の C19・C20）
WAYS = (('470 µF', {}), ('220 µF 2 個', PAIR), ('220 µF 2 個、コイル 15 µH', dict(PAIR, L=15)))


def rise(ma, start, end=.8):
    """止まって 5 µs 後に J10 の負荷が start から end A へ上がる（0.1 µs で）。悪い側、220 µF 2 個。止まって 15 µs と 20 µs の下がり mV。"""
    n = dict(R.nodes(ma), j10=max(start, 1e-4))
    jump = f'\nIjump j10 0 PWL(0 0 40.005m 0 40.0051m {end - start:.4f})'
    m = ['.meas tran v0 FIND V(j10) AT=39.99m', *[f'.meas tran d{t} FIND V(j10) AT={40 + t/1000}m' for t in (15, 20)]]
    g = H.sim(P.net(n, E['ON'] + H.STOP + jump, '40.1m', m, step='0.05u', **C.args(PAIR, True)))
    return [1e3*(g['v0'] - g[f'd{t}']) for t in (15, 20)]


def main():
    bad = []
    with ThreadPoolExecutor(4) as pool:
        a = {(ma, n): (pool.submit(C.halt, ma, k), pool.submit(C.hand, ma, k)) for ma in LOADS for n, k in WAYS}
        b = {(ma, s): pool.submit(rise, ma, s) for ma in (LOADS[0], LOADS[-1]) for s in (0, alloc['j10'])}
    print('止まって 10 µs の余り mV（悪い側。谷 5.0125 V から 5.00 V までの 12.5 mV に対して。止まった後に負荷は増えない）\n')
    print('| ローダ mA | 5 V の合計 A | ' + ' | '.join(n for n, _ in WAYS) + ' | 左が 4.75 V を切るまで µs（220 µF 2 個） |\n|---:|---:|' + '---:|'*(len(WAYS) + 1))
    for ma in LOADS:
        d = {n: a[ma, n][0].result() for n, _ in WAYS}
        for n, _ in WAYS:
            if abs(a[ma, n][1].result() - d[n][0]) > 1: bad.append(f'別の解き方と 1 mV 以上違う {ma} {n}')
        print(f'| {ma} | {sum(R.nodes(ma).values()):.2f} | ' + ' | '.join(f'{P.MARGIN - d[n][0]:+.1f}' for n, _ in WAYS) + f' | {d["220 µF 2 個"][2]:.0f} |')
    print('\n止まって 5 µs 後に J10 の負荷が 0.80 A へ上がる場合の、15・20 µs の下がり mV（悪い側、220 µF 2 個）\n\n| ローダ mA | 0 A から | ' + f'{alloc["j10"]:.3f} A から |\n|---:|---:|---:|')
    for ma in (LOADS[0], LOADS[-1]): print(f'| {ma} | ' + ' | '.join('・'.join(f'{x:.1f}' for x in b[ma, s].result()) for s in (0, alloc['j10'])) + ' |')
    print(f'\n計算の食い違い {len(bad)} 件'); [print('-', x) for x in bad]
    return bool(bad)


if __name__ == '__main__': sys.exit(main())
