"""EEPROM の案のローダに条件の IC を足した形ごとの電流の増分を、配線の写しから数える（机上・資料の最大の値の足し算。実測ではない）。
写しは回路の担当の ../2026-12-24_loader_mark16/mark16.py、単価と数え方は ../2026-12-23_loader/check_power.py と同じ。型番が未定の IC は HCT 級と置く。
「別集計」の行は、まだ採っていない形（回路の担当の rearm.py・accept.py と、設計側〈Codex〉の 3c783fe・845c06a・622794a が足した IC）。
使い方: python3 -B loader_forms.py"""
import math, sys
from collections import Counter
from pathlib import Path

WIP = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(WIP/'2026-12-24_loader_mark16'), str(WIP/'2026-12-23_loader'), str(WIP/'2026-12-25_sram_seq')]
import mark16                                              # noqa: E402
import check_power as P                                    # noqa: E402
import watch                                               # noqa: E402  SRAM の案の手順に、個別の停止と見張りを足した下書き（回路の担当）
import accept                                              # noqa: E402  SRAM の案の手順 24 個の形（回路の担当。未採用）
import rearm                                               # noqa: E402  EEPROM の案の、キーを 2 回路の品に替えた 62 個の形（回路の担当）

OUT = {p: set(d) for p, d in P.DEPS.items()} | {           # 出力の足。check_hold.py の表に無い型の分
    '74x30': {8}, '74x540': set(range(11, 19)), '74x259': {4, 5, 6, 7, 9, 10, 11, 12}, '74x86': {3, 6, 8, 11}, '74x21': {6, 8}, '74x10': {6, 8, 12}, '74x4075': {6, 9, 10}, '74x151': {5, 6}, '74x20': {6, 8}}


def count(form, more=None):
    n = mark16.set_form(form, more); ics = [c for c in mark16.sim_loader.CARD['components'] if 'part' in c]; assert n == len(ics)
    hits = [(net, c['ref'], P.DICC[P.family(c.get('device', 'HCT'))]) for c in ics if P.family(c.get('device', 'HCT')) != 'LS'
            for k, net in c['pins'].items() if net in P.TTL_H and int(k) not in OUT[c['part']]]
    moving = (n*P.CPD + sum(len(OUT[c['part']]) for c in ics)*P.CL)*P.VCC*P.F*1e3
    return n, hits, sum(h[2] for h in hits), n*P.ICC_CMOS, moving


def main():
    n0, h0, *base = count('元')
    assert sum(net.startswith('PD') for net, *_ in h0) == 22      # check_power.py の表（PD を受ける入力 22 本）と同じ
    print('| 形 | IC | TTL の H を受ける入力の増分 mA | 静止 mA | 動く分 mA | 計 mA | 足した入力 |\n|---|---:|---:|---:|---:|---:|---|')
    got = {}
    for form in ('watchx', 'mark16', 'mark16+rec', 'mark16+rec+x', 'watchx+mark16+rec+x', 'watch+mark16+rec+x', 'r62'):
        n, h, *now = count(rearm.L.BASE, rearm.wire) if form == 'r62' else count(form); d = [a - b for a, b in zip(now, base)]; got[n, form] = sum(d)
        new = Counter(f'{ref} の {net.rstrip("0123456789")}' for net, ref, _ in (Counter(h) - Counter(h0)).elements())
        assert not Counter(h0) - Counter(h)
        print(f'| `{form}` | {n} | {d[0]:.1f} | {d[1]:.2f} | {d[2]:.2f} | {sum(d):.2f} | {"、".join(f"{k} {v} 本" for k, v in sorted(new.items())) or "無し"} |')
    est = P.FRAME['LOADER_EST']                            # power_recount.py の表が、ここで数えた値を使っていること
    for (n, form), x in got.items():
        row = [v for k, v in est.items() if f'IC {n} 個' in k]
        if row and not form.startswith('watch+'): assert abs(row[0][0] - 261.653 - x) < .001, (form, x, row)
    mark16.set_form('元'); ics = P.chips(); every = [c['ref'] for c in ics[20:]]
    full = next(v[0] for k, v in est.items() if '58〜60' in k) - 261.653; sram = next(v for k, v in est.items() if k.startswith('SRAM'))
    one = lambda part: P.ICC_CMOS + (P.CPD + len(OUT[part])*P.CL)*P.VCC*P.F*1e3
    gate = one('74x32')                                    # EEPROM の案の個別の停止に足す 74x32 を 1 個。入力はどれも CMOS の線
    a, b = watch.F.parts(0), watch.parts('watch'); new = [b[r] for r in b if r not in a and r != 'U19']   # SRAM の案で足す IC。U19 は共通部で数えてある
    assert [p for p, _ in new] == ['74x32', '74x21'] and not {n for _, pins in new for n in pins.values()} & {*P.TTL_H, *P.TTL_L}
    split, stay = {2: 2*gate, 3: 3*gate}, {len(new): sum(one(p) for p, _ in new)}   # LBUF_n は、いまの U24 の 5 番と同じく CMOS の H と置く。LOCKQ は U8 の空きの FF で、U8 は前から出力 8 本とも動くと数えてある
    print(f'\nSRAM の案の個別の停止と見張り: {len(new)} 個で ＋{stay[len(new)]:.2f} mA')
    rows = [('EEPROM の案、いまの配線', '37', every, 0, split), ('同、印の条件', '44', every, got[44, 'mark16'], split), ('同、印の条件と完了の記録', '48', every, got[48, 'mark16+rec'], split),
            ('同、待機中の見張りまで', '52', every, got[52, 'watchx+mark16+rec+x'], split), ('同、条件と見張りを全部（復旧記録を除く小計）', '58〜60', every, full, split),
            ('SRAM の案', '43', P.SRAM_KEEP, sram[0], stay), ('同、ローダにも読み返しの比較を残す', '45', P.SRAM_KEEP | P.SRAM_BACK, sram[1], stay)]
    t8 = watch.parts('watch3')['T8'][0]                    # 設計側（Codex）の 3c783fe の join.md・clear_edge.py・trip_watch.py が足す IC。型番だけを写した。入力はどれも CMOS の線
    late, clear, again, alarm, seen = [sum(map(one, x)) for x in ((t8, '74x32', '74x74'), ('74x08',)*2, ('74x21',), ('74x74', '74x74', '74x32'), ('74x74', '74x08'))]; keep = stay[len(new)]   # alarm は 845c06a の order_clear.py の T13 と second_alarm.py の S4・S5
    full24 = accept.parts('take+rd+q'); mine = {r: v for r, v in full24.items() if r not in b and r != 'D'}      # 回路の担当の accept.py（手順 24 個）。ここまでに足した IC と同じ組で、足した入力に TTL の線が無いこと
    assert sum(r not in (*accept.seq.SHARED, 'U19', 'D') for r in full24) == 24 and Counter(p for p, _ in mine.values()) == Counter((t8, '74x32', '74x74', *('74x08',)*2, '74x21', '74x74', '74x74', '74x32', '74x74', '74x08'))
    assert not {n for _, pins in mine.values() for n in pins.values()} & {*P.TTL_H, *P.TTL_L}
    rest = full - got[52, 'watchx+mark16+rec+x']           # 配線していない 6〜8 個（語と番地の写し、受付の見張り）の見積もり
    rows += [('（別集計）EEPROM の案、WI のキーを 2 回路の品にした形', '62', every, got[62, 'r62'], split), ('（別集計）同、写しと受付の見張りの見積もりも', '68〜70', every, got[62, 'r62'] + rest, split)]
    rows += [(f'{name}、個別の停止は 4 個', *v, {4: 4*gate}) for name, *v, _ in rows[-2:]]   # 622794a の pd_cut.py の 4 個の分け方
    for name, n, refs, x, _ in rows[5:7]:
        rows += [(f'（別集計）{name}、{what}', n, refs, x, {ics: ma}) for what, ics, ma in (('完了を P1 で受け直す', 5, keep + late), ('さらに送る 7 線の禁止', 7, keep + late + clear), ('さらに再検査 S3', 8, keep + late + clear + again), ('さらに消去の 2 段と別の印', 11, keep + late + clear + again + alarm), ('さらに受付の見張り（手順 24 個）', 13, keep + late + clear + again + alarm + seen))]
    print(f'別集計で SRAM の案に足す分: 完了の受け直し 3 個 ＋{late:.2f}、送る 7 線の禁止 2 個 ＋{clear:.2f}、再検査 1 個 ＋{again:.2f}、消去の 2 段と別の印 3 個 ＋{alarm:.3f}、受付の見張り 2 個 ＋{seen:.2f} mA。全部で {(keep + late + clear + again + alarm + seen):.2f} mA')
    print('\n状態ごとの最大（所有者決定 2026-12-25 17:30: 比べるのはこの値で、表示の故障 1 つまで含める。仮の値 500 mA は変えない。mA、切り上げ）')
    print('| 形 | IC | 状態 | ＋16 進表示 | ＋表示の故障 | 仮の値 500 mA の残り | 個別の停止（SRAM の案は見張りも）を入れた IC | 同、＋16 進表示 | 同、＋表示の故障 | 残り |\n|---|---:|---|---:|---:|---:|---:|---:|---:|---:|')
    top = {}                                               # 名前 → 個別の停止まで入れた最大（端数つき。dr1_rows.py が使う）
    for name, n, refs, x, stop in rows:                    # x は、EEPROM の案では 37 個との差、SRAM の案では LOADER_EST の単純な和
        part = {'共通部': ics[:20], '書込みの手順': [c for c in ics[20:] if c['ref'] in refs]}; items, _ = P.build(part)
        if refs is not every:                              # 手順の 4 個（0.544）と送る側 12 個は、どの状態でも流れると置く
            x -= sum(ma for _, _, ma, _, _ in items); assert abs(x - .544 - P.SEND_ICS*P.ICC_CMOS - (P.SEND_ICS*P.CPD + P.SEND_OUT*P.CL)*P.VCC*P.F*1e3 - P.SEND_LC*P.DICC['HCT']) < .001
        a, st = max((P.at(items, st, tuple(part)) + P.HEX_BY[st], st) for st in P.STATES); a += x; f = P.FRAME['HEX_FAULT']
        top[name] = a + max(stop.values())
        up = lambda y: '・'.join(dict.fromkeys(str(math.ceil(y + k)) for k in stop.values())); left = lambda y: f'{500 - math.ceil(y):+d}'
        print(f'| {name} | {n} | {st} | {math.ceil(a)} | {math.ceil(a + f)} | {left(a + f)} | ＋{"か".join(map(str, stop))} | {up(a)} | {up(a + f)} | {left(a + f + max(stop.values()))} |')
    return top

if __name__ == '__main__': main()
