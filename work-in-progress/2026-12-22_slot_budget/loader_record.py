"""復旧記録まで配線した 76 個の形と、記録を読み返す間の電流を減らした 79 個の形（回路の担当の ../2026-12-24_loader_mark16/ の record.py と record_keep.py）の電流を、1 語を書く間の区間ごとに数える（机上・資料の最大の値の足し算。実測ではない。未採用。README 8.7 節）。
単価と数え方は loader_forms.py・pd_receivers.py と同じ。足したのは次の 2 つ。
  記録の AT28C64B: 許可（76 個の形は GY0_n、79 個の形は REC_n）が L の間は 1 個 40 mA、H の間は 0.1 mA（Microchip DS20006432B の 4.3 節、ICC と ISB。HTML 版の画面で 2026-12-26 に見た。ICC は 5 MHz・出力の電流 0 の値）
  RQ の 16 本: 記録を読み返す間は記録の AT28C64B が出すので、TTL の H と数える。ほかの間は受け直しの 541 が出すので CMOS の H
  79 個の形は、RQ を 541 ×2 がもう一度受けて比較へ配り（CQ）、記録の組の間はローダが PD を持ち続ける
使い方: python3 -B loader_record.py [区間]
  区間 = 記録を読み返す間に TTL の H が何本重なるかと、その長さ、異常で止まったあとも続くかを、2 つの形で 1 語書いて確かめる（約 40 秒）"""
import sys
from collections import Counter
from loader_forms import OUT, P, count, mark16
from pd_receivers import CD, SN, one, up
import hold_copy
import record
R76 = record.wire, record.Sim                               # record_keep.py は、読み込むと record.py の配線と模型を 79 個の形に差し替える
import record_keep                                          # noqa: E402
R79 = record.wire, record.Sim

OUT['74x132'] = {3, 6, 8, 11}
ICC, ISB = 40, .1
LAMP = (P.VCC - P.VF_MIN)/P.TOL                              # 2 つ目の灯（ERRX）。1 kΩ と置いた。いまの 3 灯と同じ数え方
FAULT = P.FRAME['HEX_FAULT']
stop, run, write = P.STATES


def base():
    mark16.set_form('元'); ics = P.chips(); grp = {'共通部': ics[:20], '書込みの手順': ics[20:]}; items, _ = P.build(grp); _, h, *b = count('元')
    return {st: P.at(items, st, tuple(grp)) - sum(b) for st in P.STATES}     # 37 個の、形で変わらない分


def form(more):
    """(記録の EEPROM を除く IC の数, TTL の H・静止・動く分の和から PD の分を除いた値, PD を受ける入力, RQ を受ける入力, 688 が受ける〈PD, RQ, ほか〉の入力)"""
    n, h, *now = count(mark16_base, more); ics = [c for c in mark16.sim_loader.CARD['components'] if 'part' in c]; kind = {c['ref']: c['part'] for c in ics}
    pd = [r for net, r, _ in h if net.startswith('PD')]; rq = [c['ref'] for c in ics for k, net in c['pins'].items() if net.startswith('RQ') and int(k) not in OUT[c['part']]]
    is688 = lambda x: sum(kind[r] == '74x688' for r in x)
    return n, sum(now) - len(pd)*SN, len(pd), len(rq), (is688(pd), is688(rq), is688([r for net, r, _ in h if not net.startswith('PD')]))


mark16_base = hold_copy.R.L.BASE


def states(f, ma688=SN, again=False, keep=False):
    """区間ごとの、ローダ＋16 進表示。ma688 = 比較の IC の 1 入力の増分、again = RQ を 541 ×2 でもう一度受けてから配る、keep = 記録を読み返す間もローダが PD を持ち続ける"""
    n, rest, pd, rq, (pd6, rq6, other6) = f; rec = bool(rq); b = base(); drop = lambda k: k*(SN - ma688)
    x = {st: b[st] + rest - drop(other6) + (one('74x541', 2) if again else 0) + (2*ISB if rec else 0) for st in P.STATES}
    inp = pd*SN - drop(pd6); busy = 2*(ICC - ISB) if rec else 0; rqin = 16*SN if again else rq*SN - drop(rq6); h = 16*P.PD_H
    out = {'停止（READ の位置）': x[stop] + inp + P.HEX_BY[stop], '実行中': x[run] + inp + P.HEX_BY[run], '書込み中、記憶へ送る間': x[write] + P.HEX_BY[write],
           '書込み中、記憶を読み返す間': x[write] - h + inp + P.HEX_BY[stop]}
    if rec: out |= {'書込み中、記録へ送る間': x[write] + busy + P.HEX_BY[write], '書込み中、記録を読み返す間': x[write] + busy + rqin + (P.HEX_BY[write] if keep else -h + inp + P.HEX_BY[stop])}
    return out


def main():
    forms = [form(hold_copy.wire(*hold_copy.FORMS['65'])), form(hold_copy.wire(*hold_copy.FORMS['71 写し＋初期化'])), form(R76[0]()), form(R79[0]())]; keeps = (0, 0, 0, 1)
    assert [f[0] for f in forms] == [65, 71, 74, 77] and [f[2:4] for f in forms] == [(40, 0), (40, 0), (16, 40), (16, 16)] and forms[3][4] == (0, 0, 0)     # 79 個の形の比較は、TTL の H を受けない
    names = ['65 個（62 個＋個別の停止 3 個）', '71 個（写しと初期化の見張りも）', '76 個（復旧記録も）', '79 個（記録を読み返す間の電流を減らす）']
    for label, k in (('比較の 74x688 は型番未定（1 入力 2.9 mA）', dict()), ('比較の 74x688 を CD74HCT688E と決める（1.8 mA）', dict(ma688=CD))):
        got = [states(f, keep=q, **k) for f, q in zip(forms, keeps)]; print(f'\n{label}。故障なし／＋表示の故障 1 つ（500 mA の残り）\n| 区間 | ' + ' | '.join(names) + ' |\n|---|' + '---:|'*4)
        for st in got[-1]: print(f'| {st} | ' + ' | '.join(f'{up(g[st])}／{up(g[st] + FAULT)}（{500 - up(g[st] + FAULT):+d}）' if st in g else '—' for g in got) + ' |')
    print('\n76 個の形の、記録を読み返す間を減らす手（配線する前の計算。①と②を配線したのが上の 79 個の形）\n| 手 | 足す IC | 1 入力 2.9 mA | CD74HCT688E |\n|---|---:|---:|---:|')
    for what, ics, k in (('何もしない', 0, {}), ('RQ を SN74HCT541N 2 個でもう一度受けてから比較へ配る', 2, dict(again=True)), ('記録を読み返す間も、ローダが PD へ語を出し続ける（記憶に渡さない）', '見ていない', dict(keep=True)), ('上の 2 つとも', '2＋', dict(again=True, keep=True))):
        y = [max(states(forms[2], m, **k).items(), key=lambda a: a[1]) for m in (SN, CD)]; print(f'| {what} | {ics} | ' + ' | '.join(f'{up(v)}／{up(v + FAULT)}（{500 - up(v + FAULT):+d}、{s}）' for s, v in y) + ' |')
    s = states(forms[2]); top = s['書込み中、記録を読み返す間']; print(f'\n76 個の形の、記録を読み返す間の中身: RQ を受ける比較の入力 {forms[2][3]} 本 {40*SN:.1f}、記録の AT28C64B 2 個 {2*ICC}、PD を受ける 541 の 16 本 {16*SN:.1f}、16 進表示の 16 本 {16*SN:.1f}、そのほか {top - 40*SN - 2*ICC - 32*SN:.1f} mA')
    top = got[3]['書込み中、記録を読み返す間']; print(f'79 個の形の同じ間の中身: RQ を受ける 541 の 16 本 {16*SN:.1f}、記録の AT28C64B 2 個 {2*ICC}、そのほか {top - 16*SN - 2*ICC:.1f} mA')
    print(f'2 つ目の灯（ERRX）が点く間は、どの区間も ＋{LAMP:.2f} mA（1 kΩ と置いた。表には入れていない）')


def spans():
    def watch(base):
        class Watch(base):
            seg = None
            def put(s, net, x, who):
                super().put(net, x, who)
                if s.seg is None or net[:2] not in ('PD', 'RQ') and net != s.CE: return
                high = lambda bus, w: sum(s.drv.get(f'{bus}{i}', {}).get(w) == 1 for i in range(16)); s.seg[s.sig] += s.t - s.t0; s.sig, s.t0 = (s.v[s.CE], high('RQ', 'rec'), high('PD', 'mem'), any(m.busy or m.load for m in s.rec)), s.t
        return Watch
    for name, (record.wire, record.Sim), each in (('76', R76, 40/16), ('79', R79, 1)):     # each = RQ 1 本を受ける入力の数。PD 1 本は 541 と 16 進表示の 2 本
        record.set_form(); Sim = watch(record.Sim); ma = lambda k: (not k[0])*2*ICC + (k[1]*each + k[2]*2)*SN
        for word, old, broken in ((0xFFFF, 0xFFFF, 0), (0xFFFF, 0, 0), (0xA55A, 0x1234, 0), (0x0000, 0xFFFF, 1)):
            s = Sim(7, lambda a: old); s.load(record.LA, word); s.switch(write=True); s.seg, s.sig, s.t0 = Counter(), (1, 0, 0, False), s.t
            if broken:                                       # 記録の 2 個とも書けない（読むと FFFFh のまま）
                for m in s.rec: m.step = lambda t, adr, dq, we, oe, ce, st=m.step: st(t, adr, dq, 1, oe, ce)
            record.write(s); assert (record.H.lamp(s), s.word(record.LA)) == ((1, old) if broken else (0, word)); s.seg[s.sig] += s.t - s.t0; assert not any(k[0] and k[3] for k in s.seg)     # 記録の内部の書込みは、許可が L の間に終わる
            t = lambda f: sum(x for k, x in s.seg.items() if f(k))/1e6; most = max((k for k, x in s.seg.items() if x > 1000), key=ma)     # 1 µs より短い重なり（切替の瞬間）は除く
            print(f'{name} 個、{word:04X}h（元の中身 {old:04X}h）{"、記録が書けない" if broken else ""}: 記録の許可が L の間 {t(lambda k: not k[0]):.1f} ms、そのうち記録が H を出す間 {t(lambda k: k[1]):.1f} ms、記憶も同時に H を出す間 {t(lambda k: k[1] and k[2]):.1f} ms、'
                  f'記録の EEPROM と TTL の H の分の最大 {ma(most):.1f} mA' + (f'。異常で止まったあと {ma(s.sig):.1f} mA が続く（許可 {"HL"[not s.sig[0]]}、記録の H {s.sig[1]} 本、記憶の H {s.sig[2]} 本）' if broken else ''))

if __name__ == '__main__': spans() if '区間' in sys.argv else main()
