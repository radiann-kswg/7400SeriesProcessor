"""電源電流の再集計（D157 で未確定のまま残った分）。計算だけで、実測ではない。
使い方: リポジトリ直下で  python -B work-in-progress/2026-12-22_slot_budget/power_recount.py
slot_budget.py の AMPS（スロットごとの今の値と仮の枠）に、スロットの外の負荷を足し、
降圧器・配線・接点・保持の 4 つに当てる。保護の最終段は型番が未定なので、電流 X を振って余りを出す。
配線と保持の式は 2026-12-22_order の power.py・rail_loss.py・test_buck.py と同じもの（数値が一致することを下で確かめる）。"""
import json, re, runpy, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
S = runpy.run_path(str(HERE/'slot_budget.py'))
sys.path.insert(0, str(ROOT/'work-in-progress/2026-12-22_order'))
import power, rail_loss                                  # noqa: E402

AMPS = S['AMPS']                                         # mA (今, 仮の枠)
LEFT = ['alu8', 'mul', 'ram', 'acc', 'bsel', 'rsel', 'io']   # 左の母板と J11 の先（hw/cards/main/DESIGN.md 8 章）
RIGHT = ['ctrl', 'pc', 'clk', 'pmem']
# スロットの外の負荷 mA (今の見込み, 仮の枠, 側)。どちらも部品表で確かめた値ではない
OUTSIDE = {
    'J11 の先の操作・表示基板': (370, 380, 'L'),          # 2026-12-22_panel/DESIGN.md 5 章。IC の約 225 mA 分は未照合の見込み
    'J12・J13（ローダ・操作部）': (500, 500, 'R'),         # 2026-12-22_order/power.md 1 章の仮の値。ローダの部品表が無い
}
PROTECT = [0, 36, 50, 100, 144, 200]                     # 保護の最終段・保持・照合（案 A、pmem と同じ板）の電流 X mA
HOLD_AUX = 45                                            # 保持の対象に入れる pmem 以外の分 mA（order/retention_check.md）
BUCK_A, BUCK_V, EFF, PS1_W = 6.0, 5.141, 0.88, 3.75      # PTN78020W の 25 ℃ 自然空冷の上限、設定例、仮の効率、絶縁電源の入力（order/buck.md）
# 配線（mΩ・mV）。power.py と同じ: 線 21 mΩ/m × 0.35 m ＋接点 2 個、右の板銅は core 0.910 A で J10 まで 6.0 mV、
# J12・J13 と保護の分は J10 と同じ幹線 7.51 mΩ に流すとみなす（大きめ）。左の板銅は 1.530 A で 15.1 mV
CORE10_MV, CORE10_A, TRUNK, LEFTCU_MV, LEFTCU_A = 4.3 + 1.7, 0.910, 5.68 + 1.83, 15.1, 1.530
# 動的な消費: I = N × C × V × f。境界の線は 300 pF（検討中の一番重い負荷の仮定）、カードの中は出力 8 本 × 50 pF（資料の試験負荷）
C_LINE, C_OUT, OUTS, VMAX = 300e-12, 50e-12, 8, 5.25


def lines():
    n = 0
    for k in S['LIMIT']:
        m = re.fullmatch(r'[A-Z]+(\d+)-(\d+)', k)
        n += int(m[2]) - int(m[1]) + 1 if m else 1
    return n


def ics(card):
    j = json.loads((ROOT/f'hw/cards/{card}/card.json').read_text('utf-8'))
    return sum(1 for p in j['components'] if 'part' in p and p.get('kind') not in ('R', 'RN'))


def dynamic(cards, f):
    """mA。境界の線は左右に半分ずつ数える。"""
    c = lines()/2*C_LINE + sum(ics(x) for x in cards)*OUTS*C_OUT
    return c*VMAX*f*1e3


def sides(col, x=0.0, f=0.0):
    """A。col 0 = 今、1 = 仮の枠。x は保護の最終段 mA（右）、f は動的な消費の周波数 Hz。"""
    l = sum(AMPS[c][col] for c in LEFT) + sum(v[col] for v in OUTSIDE.values() if v[2] == 'L') + dynamic(LEFT, f)
    r = sum(AMPS[c][col] for c in RIGHT) + sum(v[col] for v in OUTSIDE.values() if v[2] == 'R') + dynamic(RIGHT, f) + x
    return l/1000, r/1000


def drops(l, r, contact, rcore):
    """mV。J10 までと、左の最遠まで。右の core の分は電流の比で伸ばす（スロットごとの配分は変えていない近似）。"""
    cable = 21*.35 + 2*contact
    j10 = CORE10_MV*rcore/CORE10_A + (r - rcore)*TRUNK
    return j10, l*(cable + LEFTCU_MV/LEFTCU_A)


def warning_us(load_a):
    """12 V が落ち始めてから降圧器が外れるまで µs（test_buck.py と同じ式。C1 800 µF、9.38 → 7.25 V）。"""
    w = VMAX*load_a/EFF + PS1_W
    end = 7.25 + .1*w/7.25
    return 800*max(0, 9.38**2 - end**2)/(2*w), w


def main():
    bad = []
    # 式が元の計算と同じ値を返すこと
    j, far = drops(power.LEFT, power.RIGHT, 10, .910)
    assert abs(j - power.drops(10)[0]) < 1e-9 and abs(far - power.drops(10)[1]) < 1e-9
    assert abs(warning_us(power.LEFT + .12 + power.RIGHT)[0] - 501.88) < .01
    hold = rail_loss.max_load(5.0125, 10, 800, 10.079)*1000          # 保持できる電流の上限 mA（rail_loss.md の一番よい例）
    assert 552 < hold < 554

    print('## 1. 静的な電流（mA）')
    print('| 区分 | 今 | 仮の枠 |\n|---|---:|---:|')
    for name, cs in (('左のスロットと io', LEFT), ('右のスロット', RIGHT)):
        print(f'| {name} | {sum(AMPS[c][0] for c in cs):.2f} | {sum(AMPS[c][1] for c in cs):.0f} |')
    for k, v in OUTSIDE.items(): print(f'| {k} | {v[0]} | {v[1]} |')
    for col, n in ((0, '今'), (1, '仮の枠')):
        l, r = sides(col); print(f'合計 {n}: 左 {l:.3f} A、右 {r:.3f} A、計 {l + r:.3f} A（保護の最終段と動的な消費を除く）')

    print('\n## 2. 動的な消費（mA）')
    n, k = lines(), sum(ics(c) for c in LEFT + RIGHT)
    for f, why in ((1e5, '命令 1 回に 1 往復'), (4e5, '位相ごとに 1 往復。上限')):
        print(f'- {why}: 左 {dynamic(LEFT, f):.1f}、右 {dynamic(RIGHT, f):.1f}、計 {dynamic(LEFT, f) + dynamic(RIGHT, f):.1f}'
              f'（境界 {n} 本 × 300 pF、IC {k} 個 × 8 本 × 50 pF、5.25 V）')

    print('\n## 3. 仮の枠＋動的な消費の上限に、保護の最終段 X を足したとき')
    print('| X mA | 5 V の負荷 A | 6 A に対して | 出力 W・損失 W | 12 V 側 A（12 / 10.8 / 9.38 V） | 予告の時間 µs | J10 まで mV | 左の最遠 mV（接点 10 / 20 mΩ） | 55 mVpp・5.130 V の谷の余り mV |')
    print('|---:|---:|---:|---|---|---:|---:|---|---:|')
    rcore = sum(AMPS[c][1] for c in RIGHT)/1000
    for x in PROTECT:
        l, r = sides(1, x, 4e5); a = l + r
        us, w = warning_us(a)
        out = BUCK_V*a
        j10, far10 = drops(l, r, 10, rcore + dynamic(RIGHT, 4e5)/1000); far20 = drops(l, r, 20, rcore)[1]
        margin = 5130*(1 - power.TOL) - 27.5 - j10 - 5000
        print(f'| {x} | {a:.3f} | {a/BUCK_A*100:.0f}% | {out:.1f}・{out/EFF - out:.2f} | '
              f'{w/12:.2f} / {w/10.8:.2f} / {w/9.38:.2f} | {us:.0f} | {j10:.2f} | {far10:.1f} / {far20:.1f} | {margin:+.2f} |')
        if a > BUCK_A: bad.append(f'降圧器 X={x}')
        if margin < 0: bad.append(f'J10 の谷 X={x}')
        if 5130*(1 - power.TOL) - 27.5 - far20 < 4750: bad.append(f'左の最遠 X={x}')

    print('\n## 4. 降圧器だけが止まったときの保持（D134）')
    print(f'保持できる電流の上限は、一番よい例（800 µF・10 mΩ・10.079 µs）で {hold:.0f} mA。')
    print('| pmem | 保持回路 | 保護の最終段に残る分 mA |\n|---|---:|---:|')
    for n, p in (('今 364', AMPS['pmem'][0]), ('仮の枠 400', AMPS['pmem'][1])):
        print(f'| {n} | {HOLD_AUX} | {hold - p - HOLD_AUX:.0f} |')
    print(f'pmem と同じ板に載せる場合、pmem の仮の枠 {AMPS["pmem"][1]} mA の残りは {AMPS["pmem"][1] - AMPS["pmem"][0]} mA。')

    print('\n## 5. J1 の電源の極（仮の枠の電流。均等に分かれるとは仮定しない）')
    print('| カード | VCC の極 | 均等なら mA / 極 | 1 極に片寄ると mA |\n|---|---:|---:|---:|')
    ports = json.loads((ROOT/'hw/system.json').read_text('utf-8'))['ports']
    for c in LEFT + RIGHT:
        conn = json.loads((ROOT/f'hw/cards/{c}/card.json').read_text('utf-8'))['connector']
        sig = (ports[conn['port']] if 'port' in conn else conn)['signals']
        v = list(sig if isinstance(sig, list) else sig.values()).count('VCC')
        print(f'| {c} | {v} | {AMPS[c][1]/v:.0f} | {AMPS[c][1]} |')

    print(f'\n外れ {len(bad)} 件'); [print('-', b) for b in bad]
    return bool(bad)


if __name__ == '__main__': sys.exit(main())
