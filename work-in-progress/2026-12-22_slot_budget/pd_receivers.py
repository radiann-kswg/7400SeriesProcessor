"""PD の 16 本（記憶が TTL の H を出す線）を受ける入力の増分を、減らす形と、記憶の側に部品を足す形で数える（机上・資料の最大の値の足し算。実測ではない。未採用。README 8.7 節）。
形と数え方は loader_forms.py と同じ。増分は、型番が未定の HCT 級と SN74HCT が 1 本 2.9 mA、CD74HCT688E が 1.8 mA（SCHS196E p.5 の注 1。入力 2.4 V、VCC 5.5 V）。
使い方: python3 -B pd_receivers.py [切替]
  切替 = 切離しの手前（PDI）の引上げに電流が流れる時と、記憶が PD に H を出す時が重ならないことを、1 語書いて確かめる（約 1 分）"""
import math, sys
from collections import Counter
from loader_forms import OUT, P, count, mark16, rearm

SN, CD = P.DICC['HCT'], 1.8
PULL = {r: 16*P.VCC/(P.TOL*r) for r in (3.3, 3.9)}          # PDI の引上げ 16 本に、ローダが全部 L を出したとき（kΩ、−5 %）。設計側の deadline.md の 26.79・22.67 と同じ
one = lambda part, n=1: n*(P.ICC_CMOS + (P.CPD + len(OUT[part])*P.CL)*P.VCC*P.F*1e3)
up = lambda x: math.ceil(x - 1e-9)


def forms():
    """(名前, 停止・READ の位置の最大〈16 進表示と表示の故障 1 つ込み〉, PD を受ける入力の数, 688 が受ける TTL の H の入力の数)"""
    n0, h0, *b = count('元'); ics = P.chips(); grp = {'共通部': ics[:20], '書込みの手順': ics[20:]}; items, _ = P.build(grp)
    peak = max(P.at(items, st, tuple(grp)) + P.HEX_BY[st] for st in P.STATES) + P.FRAME['HEX_FAULT']; stop = one('74x32', 4)
    est = P.FRAME['LOADER_EST']; full = next(v[0] for k, v in est.items() if '58〜60' in k); part = next(v[0] for k, v in est.items() if 'IC 52 個' in k); rest = full - part
    for name, form, more, extra in (('いまの配線（37 個）', '元', None, 0), ('条件と待機中の見張りまで（52 個）', 'watchx+mark16+rec+x', None, 0), ('条件と見張りを全部（58〜60 個）', 'watchx+mark16+rec+x', None, rest),
                                    ('WI のキーを 2 回路の品に（62 個）', rearm.L.BASE, rearm.wire, 0), ('同、写しと受付の見張りの見積もりも（68〜70 個）', rearm.L.BASE, rearm.wire, rest)):
        _, h, *now = count(form, more); kind = {c['ref']: c['part'] for c in mark16.sim_loader.CARD['components'] if 'part' in c}
        assert all(ma == SN for _, r, ma in h if kind[r] == '74x688')
        yield name, peak + sum(now) - sum(b) + extra + stop, sum(n.startswith('PD') for n, *_ in h), sum(kind[r] == '74x688' for _, r, _ in h)


def reduce():
    print('| ローダの形（EEPROM の案、個別の停止 4 個込み） | PD を受ける入力 | いまの数え方 | 688 を CD74HCT688E と決める（IC は増えない） | PD を SN74HCT541N 2 個で受け直す（＋2 個） |\n|---|---:|---:|---:|---:|')
    for name, x, pd, cmp688 in forms():
        a, b = x - cmp688*(SN - CD), x - (pd - 16)*SN + one('74x541', 2)
        print(f'| {name} | {pd} | {up(x)}（{500 - up(x):+d}） | {up(a)}（{500 - up(a):+d}） | {up(b)}（{500 - up(b):+d}） |')
    print(f'SRAM の案で読み返しの比較をローダに残す形（45 個）は、U35・U36 が受ける 16 本で {16*(SN - CD):.1f} mA 減る。16 進表示の 574 も CD74HCT574E なら、どの形もさらに {16*(SN - CD):.1f} mA 減る。')


def sides():
    """62 個＋個別の停止 4 個の形に、設計側の deadline.md の部品を足したときの、ローダ（J13）と pmem（J10）の増分を状態ごとに。"""
    mark16.set_form('元'); ics = P.chips(); grp = {'共通部': ics[:20], '書込みの手順': ics[20:]}; items, _ = P.build(grp); name, x, pd, _ = next(f for f in forms() if f[0].startswith('WI'))
    stop, run, write = P.STATES; more = x - P.at(items, stop, tuple(grp)) - P.HEX_BY[stop]; z = one('74x541', 2); hexpd = 16*SN; h = 16*P.PD_H
    print(f'\nローダ（16 進表示と表示の故障 1 つ込み。688 は {SN} mA のまま）と、pmem に足す分。mA、切り上げ\n| 状態 | 足さない: ローダ | 切離し 2 個と、同じ線の保持 2 個: ローダ | 同: pmem | 保持を分け、照合と読出しの受け直しも: ローダ | 同: pmem |\n|---|---:|---:|---:|---:|---:|')
    cmos = lambda n: n*P.ICC_CMOS                              # pmem に足す IC の静止だけ（動く分は数えていない）
    same, split = 16*SN + cmos(2), 16*(SN + CD) + cmos(9)       # 分ける形: DQ を 688 と 541 が 1 本ずつ受ける。573 2、688 2、32・74・08 が 1 ずつ、541 2
    rows = [(st, st, P.HEX_BY[st], pd*SN, hexpd, same, split, 0) for st in (stop, run)]
    rows += [('書込み中、ローダが送る間', write, P.HEX_BY[write], 0, 0, cmos(2), cmos(9), PULL[3.3]), ('書込み中、読み返す間', write, P.HEX_BY[stop], pd*SN, hexpd, same, split, 0)]
    got = []
    for label, st, hexma, inner, outer, j1, j2, pull in rows:
        a = P.at(items, st, tuple(grp)) + more + hexma - (pd*SN - inner) - (h if '読み返す' in label else 0); b, c = a + z + pull, a + z + pull - inner - outer; got.append((a, b, c))
        print(f'| {label} | {up(a)} | {up(b)} | {up(j1)} | {up(c)} | {up(j2)} |')
    top = [max(col) for col in zip(*got)]; assert all(abs(top[k] - got[0][k]) < .01 for k in (0, 1)) and top[2] == got[2][2]     # 引上げの分は、分ける形でだけ最大になる
    print(f'状態ごとの最大: 足さない {up(top[0])}、切離しと同じ線の保持 {up(top[1])}、保持を分ける {up(top[2])}（引上げ 3.9 kΩ なら {up(top[2] - PULL[3.3] + PULL[3.9])}）')
    pin = 5250/(.95*680); print(f'\n二重故障のとき、読出しの受け直し（SN74HCT541N）が記憶の代わりにぶつかる: 1 本 {pin:.2f} mA（絶対最大 35）、IC 1 個 8 本で {8*pin:.1f} mA（VCC・GND の絶対最大 70。CD74HCT541E なら 50 で超える）。SCLS306E p.4・SCHS189E p.4')


def pdi():
    """切離し（74x541 2 個）を足すと、ローダの内側の線（PDI）に引上げが要る。出力ごとの 680 Ω（56 本）が同じ線にあると、L がどこまで下がるか。"""
    rs = 680*(1 + 1 - P.TOL); print(f'\n切離しの手前の線の L（出力ごとに 680 Ω、引上げ −5 %・直列 +5 %、VCC {P.VCC} V。受けの上限 0.8 V）')
    for name, vol, leak, want in (('下位（SN74HCT541N）', .33, 21e-6, 1.255), ('上位（SN74AHCT541N）', .44, 8.5e-6, 1.337)):
        v = {r: (P.VCC/(P.TOL*r*1e3) + leak + vol/rs)/(1/rs + 1/(P.TOL*r*1e3)) for r in (3.3, 3.9)}; need = (P.VCC - .8)/((.8 - vol)/rs - leak)/P.TOL; assert abs(v[3.3] - want) < .001     # 設計側の値
        print(f'{name}: 引上げ 3.3 kΩ で {v[3.3]:.3f} V、3.9 kΩ で {v[3.9]:.3f} V。0.8 V に収まるのは {need/1e3:.2f} kΩ 以上')


def swap():
    import cut
    class Watch(cut.J.Key):
        seg = t0 = None
        def put(s, net, x, who):
            super().put(net, x, who)
            if s.seg is None or not net.startswith('PD'): return
            low = sum(any(y == 0 for y in s.drv.get(f'PDI{i}', {}).values()) for i in range(16)); high = sum(s.drv.get(f'PD{i}', {}).get('mem') == 1 for i in range(16))
            s.seg[s.sig] += s.t - s.t0; s.sig, s.t0 = (low, high), s.t
    for word in (0x0000, 0xFFFF, 0xA55A):
        for seed in (7, 12):
            cut.set_form(('4', 1, 0)); s = Watch(seed, lambda a: 0xFFFF); s.load(0x35, word); s.switch(write=True); s.seg, s.sig, s.t0 = Counter(), (0, 0), s.t
            s.set_keys({cut.WI}); s.go(165*cut.MS); s.set_keys(set()); s.go(35*cut.MS); assert (s.v['ERR'], s.word(0x35)) == (0, word)
            both = {k: t for k, t in s.seg.items() if min(k)}; ma = lambda k: k[0]*PULL[3.3]/16 + k[1]*3.5*SN
            print(f'{word:04X}h 種 {seed}: 重なりの合計 {sum(both.values())/1000:.1f} µs（1 語 200 ms の中）、引上げだけの最大 {max(k[0] for k in s.seg)} 本、記憶の H の最大 {max(k[1] for k in s.seg)} 本', {k: t for k, t in sorted(both.items(), key=lambda a: -a[1])[:4]})


if __name__ == '__main__':
    assert abs(PULL[3.3] - 26.79) < .01 and abs(PULL[3.9] - 22.67) < .01
    swap() if '切替' in sys.argv else (reduce(), sides(), pdi())
