"""EEPROM の案のローダに条件の IC を足した形ごとの電流の増分を、配線の写しから数える（机上・資料の最大の値の足し算。実測ではない）。
写しは回路の担当の ../2026-12-24_loader_mark16/mark16.py、単価と数え方は ../2026-12-23_loader/check_power.py と同じ。型番が未定の IC は HCT 級と置く。
使い方: python3 -B loader_forms.py"""
import math, sys
from collections import Counter
from pathlib import Path

WIP = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(WIP/'2026-12-24_loader_mark16'), str(WIP/'2026-12-23_loader')]
import mark16                                              # noqa: E402
import check_power as P                                    # noqa: E402

OUT = {p: set(d) for p, d in P.DEPS.items()} | {           # 出力の足。check_hold.py の表に無い型の分
    '74x30': {8}, '74x540': set(range(11, 19)), '74x259': {4, 5, 6, 7, 9, 10, 11, 12}, '74x86': {3, 6, 8, 11}, '74x21': {6, 8}}


def count(form):
    n = mark16.set_form(form); ics = [c for c in mark16.sim_loader.CARD['components'] if 'part' in c]; assert n == len(ics)
    hits = [(net, c['ref'], P.DICC[P.family(c.get('device', 'HCT'))]) for c in ics if P.family(c.get('device', 'HCT')) != 'LS'
            for k, net in c['pins'].items() if net in P.TTL_H and int(k) not in OUT[c['part']]]
    moving = (n*P.CPD + sum(len(OUT[c['part']]) for c in ics)*P.CL)*P.VCC*P.F*1e3
    return n, hits, sum(h[2] for h in hits), n*P.ICC_CMOS, moving


def main():
    n0, h0, *base = count('元')
    assert sum(net.startswith('PD') for net, *_ in h0) == 22      # check_power.py の表（PD を受ける入力 22 本）と同じ
    print('| 形 | IC | TTL の H を受ける入力の増分 mA | 静止 mA | 動く分 mA | 計 mA | 足した入力 |\n|---|---:|---:|---:|---:|---:|---|')
    got = {}
    for form in ('watchx', 'mark16', 'mark16+rec', 'mark16+rec+x', 'watchx+mark16+rec+x', 'watch+mark16+rec+x'):
        n, h, *now = count(form); d = [a - b for a, b in zip(now, base)]; got[n, form] = sum(d)
        new = Counter(f'{ref} の {net.rstrip("0123456789")}' for net, ref, _ in (Counter(h) - Counter(h0)).elements())
        assert not Counter(h0) - Counter(h)
        print(f'| `{form}` | {n} | {d[0]:.1f} | {d[1]:.2f} | {d[2]:.2f} | {sum(d):.2f} | {"、".join(f"{k} {v} 本" for k, v in sorted(new.items())) or "無し"} |')
    est = P.FRAME['LOADER_EST']                            # power_recount.py の表が、ここで数えた値を使っていること
    for (n, form), x in got.items():
        row = [v for k, v in est.items() if f'IC {n} 個' in k]
        if row and not form.startswith('watch+'): assert abs(row[0][0] - 261.653 - x) < .001, (form, x, row)
    mark16.set_form('元'); ics = P.chips(); groups = {'共通部': ics[:20], '書込みの手順': ics[20:]}; items, _ = P.build(groups)
    print('\n状態ごとの最大で数えた場合（mA、切り上げ）\n| 形 | 状態 | ＋16 進表示 | ＋表示の故障 |\n|---|---|---:|---:|')
    full = next(v[0] for k, v in est.items() if '58〜60' in k) - 261.653
    for name, x in (('印の条件（44 個）', got[44, 'mark16']), ('待機中の見張りまで（52 個）', got[52, 'watchx+mark16+rec+x']), ('全部（58〜60 個）', full)):
        a, st = max((P.at(items, st, tuple(groups)) + P.HEX_BY[st], st) for st in P.STATES)
        print(f'| {name} | {st} | {math.ceil(a + x)} | {math.ceil(a + x + P.FRAME["HEX_FAULT"])} |')


if __name__ == '__main__': main()
