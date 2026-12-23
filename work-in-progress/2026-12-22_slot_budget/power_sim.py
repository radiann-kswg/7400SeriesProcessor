"""再集計した電流を、右の入口の模型（2026-12-22_power_entry2 と 2026-12-22_power_buck）に入れて ngspice 42 で走らせる。
使い方: リポジトリ直下で  python -B work-in-progress/2026-12-22_slot_budget/power_sim.py   （約 2〜3 分）
模型のファイルは変えず、負荷の 3 行だけ power_recount.py の nodes() の値に書き換える。J10 の手前はコイル 10 µH・J10 側 470 µF の案。
部品の模型は簡単なもので、降圧器の制御の速さ・リップル・温度は入っていない。実物の試験の代わりにはならない。
終了コード 1 = 余りが負の場合がある（2026-12-23 の時点で、仮の割り当てを足した場合の悪い側が 1 件）。"""
import importlib.util, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
R = load('power_recount', HERE/'power_recount.py')
H = load('check_hold', HERE.parent/'2026-12-22_power_buck'/'check_hold.py')
E, AT = H.E, (10,)
CASES = (('now', '今の値'), ('frame', '仮の枠'), ('alloc', '仮の枠＋仮の割り当て'))
MARGIN = 12.5                                            # mV。止まる直前の J10 の谷 5.0125 V（2026-12-22_order/rail_loss.md）から 5.00 V まで
WORST = dict(tol=.8, sat=.7, ej=50, e3=50, eb=200)       # 電解 −20%、コイル −30%、ESR 大きめ（check_hold.py の「悪い側」。J10 の電流は nodes の値のまま）


def net(n, setup, stop, meas, **k):
    """check_hold.net の負荷を nodes の値にする。左の 0.12 A の行は消し、割り当ての側で数える。"""
    t = H.net(setup, stop, meas, ij=n['j10'], **k)
    t = H.swap(t, 'Bright vcc 0 I=0.91*', f'Bright vcc 0 I={n["right"]:.4f}*')
    t = H.swap(t, 'Bleft left 0 I=1.91*', f'Bleft left 0 I={n["left"]:.4f}*')
    return H.swap(t, 'Bled left 0 I=.12*', 'Bled left 0 I=0*')


def halt(n, **k):
    """降圧器だけが止まる。止まる直前の電圧と、J10 の下がり。"""
    m = ['.meas tran v0 FIND V(j10) AT=39.99m', '.meas tran m0 FIND V(vcc) AT=39.99m', '.meas tran l0 FIND V(left) AT=39.99m',
         *[f'.meas tran d{a} FIND V(j10) AT={40 + a/1000}m' for a in AT]]
    g = H.sim(net(n, E['ON'] + H.STOP, '40.4m', m, step='0.2u', **k))
    return g


def main():
    bad = []
    print('## 定常と、降圧器だけが止まったとき（J10 の手前 10 µH、J10 側 470 µF）\n')
    print('| 場合 | 負荷 A（左 / 右 / J10） | 出口 V | J10 V | 左 V | 止まって 10 µs の J10 の下がり mV（公称 / 悪い側） | 谷 5.0125 V からの余り mV（公称 / 悪い側） |')
    print('|---|---|---:|---:|---:|---|---|')
    for case, name in CASES:
        n = R.nodes(case)
        a, b = halt(n), halt(n, **WORST)
        d = [1e3*(g['v0'] - g['d10']) for g in (a, b)]
        print(f'| {name} | {n["left"]:.3f} / {n["right"]:.3f} / {n["j10"]:.3f} | {a["m0"]:.4f} | {a["v0"]:.4f} | {a["l0"]:.4f} | '
              f'{d[0]:.1f} / {d[1]:.1f} | {MARGIN - d[0]:+.1f} / {MARGIN - d[1]:+.1f} |', flush=True)
        if a['v0'] < 5.0 or a['l0'] < 4.75 or a['m0'] > 5.25: bad.append(f'定常 {name}')
        if d[0] > MARGIN: bad.append(f'保持 10 µs、公称 {name}')
        if d[1] > MARGIN: bad.append(f'保持 10 µs、悪い側 {name}')
    print('\n## 12 V を切ったとき（公称）\n')
    print('| 場合 | PWR が L になってから VBULK 7.25 V まで µs | J10 が 5.00 V を切るまで µs |\n|---|---:|---:|')
    for case, name in CASES:
        c = H.sim(net(R.nodes(case), H.OFF, '110m', ['.meas tran tp WHEN V(pwr)=1 FALL=1 TD=100m', '.meas tran tj WHEN V(j10)=5.0 FALL=1 TD=100m', '.meas tran tv WHEN V(vbulk)=7.25 FALL=1 TD=100m']))
        print(f'| {name} | {1e6*(c["tv"] - c["tp"]):.0f} | {1e6*(c["tj"] - c["tp"]):.0f} |', flush=True)
    print(f'\n外れ {len(bad)} 件'); [print('-', x) for x in bad]
    return bool(bad)


if __name__ == '__main__': sys.exit(main())
