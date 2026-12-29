"""ローダの番地の上位 4 bit の計数（U18、SN74LS193N）が出す LC4〜7 を受ける入力の増分と、U18 を HCT 級と置いたときの感度（机上・資料の最大の値の足し算。実測ではない。型番を替える案ではなく、未採用。README 8.16 節）。

設計側（Codex）の 2026-12-29 16:07 の試算（設計枝 e3dd16a の estimate.py。101〜116 個の形）に合わせた比べ方。ここでは main にある 82 個の形と 101 個の形だけを数える。
  U18 を HCT 級と置く分: SN74LS193N の 34 mA を、静止 0.16 mA ＋ 6.8 単位 × 1.8 mA（設計側が TI CD74HCT193 の DC 表から置いた大きい側の値。枠の担当は頁を見ていない置き値）に置き換える
  LC4〜7 を受ける入力の増分: U18 が CMOS の H を出すなら、TTL の H を受ける増分（HCT 2.9 mA、AHCT 1.5 mA）は要らなくなる
使い方: python3 -B u18_sense.py 82|101     （1 回に 1 つ）"""
import contextlib, io, sys

import hold_forms as H

L, D = H.L, H.D
P = L.P
HCT193 = .160 + 1.8*(4*.4 + 3*1.45 + .85)                      # mA。設計側の置き方（全入力が TTL の H を受けるとした大きい側）


def wiring(which):
    import resume as X
    if which == '82': return X.G.wire('82', X.V.swap('79', X.V.K.wire(), 1)), .0
    import closed
    got, old = [], X.R.SET
    def keep(base, more): got.append(more); return old(base, more)
    X.R.SET = keep
    with contextlib.redirect_stdout(io.StringIO()): closed.init()
    X.R.SET = old
    return got[-1], .35                                        # 電池の側の置き方


def main(which):
    more, bat = wiring(which); n, hits, *_ = L.count(L.mark16_base, more)
    ics = {c['ref']: c for c in L.mark16.sim_loader.CARD['components'] if 'part' in c}
    assert ics['U18']['device'] == 'SN74LS193N' and sorted(x for x in P.TTL_H if x.startswith('LC')) == ['LC4', 'LC5', 'LC6', 'LC7']
    lc = [(ref, d) for net, ref, d in hits if net.startswith('LC')]; drop = sum(d for _, d in lc); ls = P.ICC_LS['SN74LS193N'][0]
    top = max(L.states(L.form(more), D.SN, keep=1).values()) + L.FAULT + bat
    assert abs(top - {'82': 480.275, '101': 482.791}[which]) < .001, top
    print(f'{which} 個の形: いま {top:.2f} mA。LC4〜7 を受ける入力 {len(lc)} 本（{"、".join(sorted({r for r, _ in lc}))}）の増分 {drop:.1f} mA、U18 の SN74LS193N {ls} mA')
    print(f'  U18 を HCT 級と置き、受ける側の増分は残す: {top - ls + HCT193:.2f} mA（−{ls - HCT193:.1f}）')
    print(f'  受ける側の増分も除く: {top - ls + HCT193 - drop:.2f} mA（−{ls - HCT193 + drop:.1f}）')


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else '82')
