"""問い H の答え（2026-12-30、要件の改訂）を受けた、J10 で保つ電流の上限の数え直し。計算だけで、実測ではない。審査待ち。
使い方: リポジトリ直下で  python -B work-in-progress/2026-12-22_slot_budget/j10_window.py
式は 8.3 節（power_recount.py の hold）と同じ rail_loss.max_load。保つ時間だけを、SRAM の 10.079 µs から、
EEPROM の形の書込みの合図 1 回（30.5 µs。回路の担当の 2026-12-24_entry3_dr/README.md）と、問い 16 の窓の見込み（約 31 µs。未決）に替える。
J10 の電流は 8.15 節の読み（0.400 / 0.445 A）と、前の 0.545 A。どれを採るか、容量の値、合格の線（5.00 V か下がりの幅か）は、ここでは決めない。"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/'2026-12-22_order'))
import rail_loss                                         # noqa: E402

START = 5.0125                                           # 8.3 節と同じ始まりの電圧 V（rail_loss.md の一番よい例）
WINDOWS = (('SRAM の前提（8.3 節）', 10.079), ('合図 1 回', 30.5), ('問い 16 の窓の見込み', 31.0))
CAPS = ((352, 25), (376, 17), (750, 10), (800, 10), (1000, 5), (1500, 5), (2200, 2))   # µF・mΩ。352・25 はいまの図、750 以上は回路の担当の表の組
LOADS = (('pmem の仮の枠だけ', 400), ('同 ＋保持回路 45', 445), ('前の置き方（＋仮の割り当て 100）', 545))


def main():
    hold = lambda c, e, t: rail_loss.max_load(START, e, c, t)*1000
    assert 552 < hold(800, 10, 10.079) < 554             # 8.3 節の 553 mA
    print('## 保てる電流の上限 mA（5.00 V に届く電流。始まり 5.0125 V）')
    print('| 容量・直列抵抗 | ' + ' | '.join(f'{n} {t} µs' for n, t in WINDOWS) + ' | 31 µs で 400 / 445 / 545 mA |\n|---|' + '---:|'*len(WINDOWS) + '---|')
    for c, e in CAPS:
        row = [hold(c, e, t) for _, t in WINDOWS]
        ok = ' / '.join('入る' if row[-1] >= l else f'{row[-1] - l:.0f}' for _, l in LOADS)
        print(f'| {c} µF・{e} mΩ | ' + ' | '.join(f'{x:.0f}' for x in row) + f' | {ok} |')
    print('\n## 31 µs を保つのに要る容量 µF（同じ式。直列抵抗ごと）')
    esrs = (2, 5, 10, 17, 25)
    print('| J10 の電流 | ' + ' | '.join(f'{e} mΩ' for e in esrs) + ' |\n|---|' + '---:|'*len(esrs))
    for n, l in LOADS:
        cells = []
        for e in esrs:
            room = (START - 5)/(l/1000) - e/1000         # 時間 ÷ 容量 に残る Ω
            cells.append(f'{31.0/room:.0f}' if room > 0 else '保てない')
        print(f'| {n} {l} mA | ' + ' | '.join(cells) + ' |')
    print('\n12.5 mV の下がりで比べた数（8.3 節と同じ線）。回路の担当の SPICE の表（悪い側の合成の値、5.00 V の線）とは条件が別。')


if __name__ == '__main__': main()
