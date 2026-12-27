"""二者 DR 第 1 回（2026-12-26 17:28〜17:37）の答えに沿った 2 つの表。机上・資料の最大の値の計算で、実測ではない。README 8.14 節。
使い方: python3 -B dr1_rows.py [抵抗 | 閉じる | 灯]
  既定 = 問い 1・2: ローダ（J12・J13）と J10 を別の列にし、74x688 を型番未定と CD74HCT688E の 2 通りで並べる
  抵抗 = 問い 6 の測定に使う、直列抵抗の候補ごとの電流。二重故障でぶつかり続けるときの、記憶とローダの IC それぞれの足 1 本と IC 1 個の計。形は 52 個＋個別の停止 2〜4 個、待機中・押し直し・書込み中（約 10 分、4 並列）
  閉じる = 印が出たら個別の停止も閉じる配線の試し。足した 74x32 の空き 1 回路で SHUT = LOCK_n OR ERR を作り、LOCK_n の代わりに配る（約 3 分、4 並列。未採用）
  灯 = 問い 4 の手順の「書込み中の灯を見る」に使う、1 語で灯（LOCK）が点いている時間（約 1 分。記憶の側は模型のふるまい）"""
import contextlib, io, sys
from collections import Counter
from multiprocessing import Pool


def guarded(name):
    """書く瞬間にも番地を比べる 72・81 個の形と、灯の 74HC14・P0 の門まで足した 73・82 個の形（回路の担当の guard.py、2026-12-27）。71・79 個の行を数えた後に呼ぶ（読み込むと配線の表を差し替えるため）"""
    import importlib.util as U, os, loader_record as L
    spec = U.spec_from_file_location('guard_addr', os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '2026-12-24_loader_mark16', 'guard.py')); G = U.module_from_spec(spec); spec.loader.exec_module(G)
    was = {'72': '71', '73': '71', '81': '79', '82': '79'}[name]; G.V.init(was, 2); base = G.V.K.wire() if was == '79' else G.H.wire(*G.H.FORMS['71 写し＋初期化'])
    return L.form(G.wire(name, G.V.swap(was, base, 1)))


def rows():
    import loader_forms, loader_record as L, pd_receivers as D
    with contextlib.redirect_stdout(io.StringIO()): forms = loader_forms.main()
    fault, less, up = L.FAULT, D.SN - D.CD, D.up
    sram = lambda name, cmp=0: [(forms[name] + fault - cmp*d) for d in (0, less)]
    ee = [L.form(L.hold_copy.wire(*L.hold_copy.FORMS[k])) for k in ('65', '71 写し＋初期化')] + [L.form(L.R76[0]()), L.form(L.R79[0]())]
    at = lambda f, keep=0: [max(L.states(f, k, keep=keep).values()) + fault for k in (D.SN, D.CD)]
    full = next(x for n, x, *_ in D.forms() if '58〜60' in n) - D.one('74x32'); least = [full, full - next(q for n, *_, q in D.forms() if '58〜60' in n)*less]     # 個別の停止 3 個
    back, last = '同、ローダにも読み返しの比較を残す', '、さらに受付の見張り（手順 24 個）'
    more = []
    print('| 記憶の案と形 | ローダの IC | ローダ、688 は型番未定 | ローダ、688 を CD74HCT688E とする前提 |\n|---|---:|---:|---:|')
    for name, n, x in (('SRAM、最小', '45', sram('SRAM の案')), ('SRAM、条件入り', '56', sram('（別集計）SRAM の案' + last)),
                       ('同、ローダにも読み返しの比較を残す、最小', '47', sram(back, 16)), ('同、条件入り', '58', sram('（別集計）' + back + last, 16)),
                       ('EEPROM、最小（復旧記録を除く。残る 6〜8 個は見積もり）', '61〜63', least), ('EEPROM、条件入り（復旧記録を除く）', '71', at(ee[1])),
                       ('同、復旧記録も EEPROM', '76', at(ee[2])), ('同、記録を読み返す間の電流を減らす', '79', at(ee[3], 1))):
        print(f'| {name} | {n} | ' + ' | '.join(f'{up(v)}（{500 - up(v):+d}）' for v in x) + ' |')
    for name, n, keep in (('EEPROM、条件入り（復旧記録を除く）に、書く瞬間の番地の番', '72', 0), ('同、記録を読み返す間の電流を減らす形に、番地の番', '81', 1), ('72 個に、灯を延ばす 74HC14 と P0 の門', '73', 0), ('81 個に、同じ 2 つ', '82', 1)): x = at(guarded(n), keep); print(f'| {name} | {n} | ' + ' | '.join(f'{up(v)}（{500 - up(v):+d}）' for v in x) + ' |'); more.append(f'{n} 個 {x[0]:.2f}')
    print('番地の番と灯で増える分（小数まで）: ' + f'71 個 {at(ee[1])[0]:.2f}、79 個 {at(ee[3], 1)[0]:.2f} → ' + '、'.join(more) + ' mA')
    lamp = D.one('74x14'); print(f'灯を延ばす 74HC14 を 1 個（問い A、{lamp:.2f} mA）足すと: ' + '、'.join(f'{n} {"・".join(f"{up(v + lamp)}（{v + lamp:.1f}）" for v in x)}' for n, x in (('SRAM 条件入り', sram('（別集計）SRAM の案' + last)), ('同、読み返しの比較を残す', sram('（別集計）' + back + last, 16)))))
    a, b = at(ee[1]); print(f'EEPROM、条件入りの 71 個に、復旧記録の SRAM（動作 45 mA と置く）がローダの側で同時に流れるなら {up(a + 45)}・{up(b + 45)} mA')


SPLIT = {'2 個': '2', '3 個': '3', '4 個': '4'}; FOUR = (('MOE1_n', 'MOE_n'), ('UOE_n',), ('WOE_n',), ('MOE2_n',))     # 2 個・3 個の分け方は stop_each.py のもの
WAYS = {'56 本 680 Ω': (680, 0), '56 本 1 kΩ': (1000, 0), '56 本＋16 本、どちらも 620 Ω': (620, 620), '16 本 680 Ω': (0, 680), '16 本 1 kΩ': (0, 1000)}     # (出力ごと, J12 の手前) Ω。どれも −5 %
WHEN = {'待機中': None, '待機中に重なり、印の後に押し直す': 0, '書込み中（始めから 30・60 ms）': (30, 60)}


def job(j):
    import pd_two as T, stop_each as S
    class Who(T.Bus):                                       # PD ごとに、出している IC の名前と値を残す
        def line(s, i): return tuple(sorted((w, x) for w, x in s.drv.get(f'PD{i}', {}).items() if x is not None and w != 'fault'))
    way, group, when, ms, (word, old, la) = j; S.WAYS['4'] = FOUR; S.set_form(way); s = Who(7, lambda a: old); s.load(la, word); s.switch(write=True); go = lambda x: s.go(x*1_000_000)
    if ms: s.set_keys({T.WI}); go(ms)
    s.seg.clear(); s.t0 = s.t
    for n in T.TWO if group is None else (T.TWO[0], *(f'S_{x}' for x in S.WAYS[way][group])): s.fault(n, 0)
    if ms == 0: go(20); assert s.v['ERR'] == 1; s.seg.clear(); s.t0 = s.t; s.set_keys({T.WI})
    go(200); s.mark(True); assert s.v['ERR'] == 1
    return j, {g: t for g, t in s.seg.items() if t >= 1_000_000}


def flow(sig, r1, r2):
    """出力は理想（L 0 V、H 5.25 V）。IC ごとの、足 1 本の最大と、流れ出す計・流れ込む計（mA）"""
    pin, out, into = Counter(), Counter(), Counter()
    for i, line in enumerate(sig):
        d = dict(line); mem = d.pop('mem', None)
        if not d: continue
        g1, g2 = 1/(.95*r1) if r1 else 1e6, 0 if mem is None else 1/(.95*r2) if r2 else 1e6
        v = 5250*(sum(d.values())*g1 + (mem or 0)*g2)/(len(d)*g1 + g2)
        for w, x, g in [(w, x, g1) for w, x in d.items()] + ([('記憶 ' + '下上'[i > 7], mem, g2)] if mem is not None else []):
            a = (5250*x - v)*g; pin[w] = max(pin[w], abs(a)); (out if a > 0 else into)[w] += abs(a)
    return pin, out, into


def resist():
    one = 5250/(.95*680); pin, out, into = flow([(('U19', 1), ('mem', 0))]*8, 680, 0); assert abs(pin['U19'] - one) < .01 and abs(into['記憶 下'] - 8*one) < .1 and not into['U19']
    import pd_two as T, stop_each as S
    jobs = [(way, g, when, ms, w) for way, n in (('2', 2), ('3', 3), ('4', 4)) for g in (None, *range(n)) for when, at in WHEN.items() for ms in (at if isinstance(at, tuple) else (at,)) for w in T.WORDS]
    with Pool(4) as pool: got = pool.map(job, jobs, chunksize=2)
    is_mem = lambda w: w.startswith('記憶'); direct = lambda sigs: max((sum(len({x for w, x in line if w != 'mem'}) == 2 for line in g) for g in sigs), default=0)
    def row(sigs, r):
        if not r[0] and direct(sigs): return f'値が出せない（ローダの IC どうしが抵抗なしで向き合う線 {direct(sigs)} 本） | | | | |'
        f = [flow(g, *r) for g in sigs]; top = lambda k, mem: max((x for t in f for w, x in t[k].items() if is_mem(w) == mem), default=0)
        return ' | '.join((f'{top(0, True):.2f}', f'{top(2, True):.1f}', f'{top(1, True):.1f}', f'{top(0, False):.2f}', f'{max(top(1, False), top(2, False)):.1f}')) + ' |'
    head = ' 記憶の足 1 本 | 記憶の IC 1 個、流れ込む（L） | 同、流れ出す（H） | ローダの出力 1 本 | ローダの IC 1 個 |'
    print('mA。どれも別々の語での最大。累計 1 ms 以上の組だけ\n\n| 個別の停止 | 印の後の押し直し | 抵抗 |' + head + '\n|---|---|---|' + '---:|'*5)
    for name, way in SPLIT.items():
        for push in (False, True):
            for r in WAYS: print(f"| {name} | {'含める' if push else '除く（手順を守る）'} | {r} | " + row([g for j, gs in got if j[0] == way and (push or j[3] != 0) for g in gs], WAYS[r]))
    print('\n内訳（56 本 680 Ω。終わりの列は、抵抗を J12 の手前の 16 本だけにしたとき）\n| 個別の停止 | 全部 L になる IC | 重なる時 | 続いた長さ ms（一番長い組） | ローダの 5 V／記憶の 5 V から |' + head + ' ローダの IC どうしが抵抗なしで向き合う線 |\n|---|---|---|' + '---:|'*8)
    for name, way in SPLIT.items():
        for g in dict.fromkeys(j[1] for j, _ in got if j[0] == way):
            for when in WHEN:
                sel = [gs for j, gs in got if j[:3] == (way, g, when)]; hit = {k: t for gs in sel for k, t in gs.items() if any(len({x for _, x in line}) == 2 for line in k)}
                each = [T.amps([(sum(x for w, x in line if w != 'mem'), sum(1 - x for w, x in line if w != 'mem'), dict(line).get('mem')) for line in k], 680, 0) for k in hit]; tot = '／'.join(f'{max((a[i] for a in each), default=0):.1f}' for i in (0, 1))
                print(f"| {name} | {'U25' if g is None else f'足した 74x32 の {g + 1} 個め（' + '・'.join(FOUR[g] if way == '4' else S.WAYS[way][g]) + '）'} | {when} | " + (f'{max(hit.values())/1e6:.0f} | {tot} | ' + row(list(hit), (680, 0)) + f' {direct(list(hit))} |' if hit else 'ぶつからない | | | | | | | |'))
    print('\nSRAM の案（U19・U20 と記憶が 1 本ずつ）: ' + '、'.join(f'{r} Ω で足 1 本 {5250/(.95*r):.2f}・IC 1 個 {8*5250/(.95*r):.1f}' for r in (680, 1000)))


def shut_form(way):
    """個別の停止を、LOCK_n でなく SHUT = LOCK_n OR ERR で閉じる形にする。IC は増えない。stop_each.py の block と同じ空きに置いたので、このままでは同時に入らない。"""
    import stop_each as S; S.WAYS['4'] = FOUR; plain = S.wire(way)
    def more(part):
        new = plain(part); last = new[-1][3]; assert last['p12'] == last['p13'] == 'GND' and 'p11' not in last
        for *_, pins in new:
            for k, n in list(pins.items()):
                if n == 'LOCK_n': pins[k] = 'SHUT'
        last |= dict(p12='LOCK_n', p13='ERR', p11='SHUT'); return new
    return S.SET(S.BASE, more)


def shut(j):
    import pd_two as T, stop_each as S
    if j[0] == 'good': _, way, seed, (word, old, la) = j; shut_form(way); s = S.Who(seed, lambda a: old); s.load(la, word); s.switch(write=True); return j[:2], T.mark16.I.word(s), s.v['ERR']
    S.set_form = shut_form; return j[:4], max((t for k, t in job(j)[1].items() if any(len({x for _, x in line}) == 2 for line in k)), default=0)/1e6


def close():
    import pd_two as T
    good = [('good', way, seed, w) for way in '234' for seed in (7, 12) for w in T.WORDS]; bad = [(way, None, when, ms, w) for way in '234' for when, at in WHEN.items() for ms in (at if isinstance(at, tuple) else (at,)) for w in T.WORDS]
    with Pool(4) as pool: ok = pool.map(shut, good, chunksize=2); got = pool.map(shut, bad, chunksize=2)
    assert all(r[1:] == ('正しく書けた', 0) for r in ok); print(f'故障なし {len(ok)} 回: 全部書けて印は出ない')
    for k in dict.fromkeys(r[0] for r in got): print(f'個別の停止 {k[0]} 個、U25 の全出力 L、{k[2]}{f"（{k[3]} ms）" if k[3] else ""}: 1 ms 以上続くぶつかりの最長 {max(x for j, x in got if j == k):.1f} ms')


def lamps():
    from pd_two import FORM, mark16; import loader_record as L
    def width(s, write):
        s.watch, s.log = {'LOCK'}, []; write(s); (a, _, x), (b, _, y) = s.log; assert (x, y) == (1, 0); return (b - a)/1e6
    mark16.set_form(FORM); say = lambda name, w: print(f'{name}: {min(w):.1f}〜{max(w):.1f} ms（{len(w)} 語）'); w = []
    for seed in (7, 12, 13): s = mark16.Sim(seed, lambda a: 0x1234); s.load(0x35, 0xA55A); s.switch(write=True); w.append(width(s, mark16.I.word))
    say('EEPROM の案、52 個の形', w); L.record.wire, L.record.Sim = L.R79; L.record.set_form(); w = []
    for seed in (7, 12, 13): s = L.record.Sim(seed, lambda a: 0x1234); s.load(L.record.LA, 0xA55A); s.switch(write=True); w.append(width(s, L.record.write))
    say('EEPROM の案、復旧記録を持つ 79 個の形', w)
    sys.path.insert(0, '../2026-12-25_sram_seq'); import accept_pin as P; A, ms = P.A, P.MS
    for form, name in (('watch', '手順 13 個'), ('take+rd+qc', '手順 24 個')):
        w, cut = [], []
        for seed in range(1, 21):
            b = A.bench(form, seed)
            for _ in range(3): b.width['LOCK'] = []; assert A.word(b) == A.GOOD; _, x = b.width['LOCK']; w.append(x/1e6)
            b = A.bench(form, seed); b.key(); b.go(5*ms); P.cut(b, 'T1', 9, 1); b.go(60*ms); was = b.writes, b.ups; b.width['LOCK'] = []; b.key(); b.go(60*ms); _, x = b.width['LOCK']
            assert was == (1, 1) and (b.writes, b.ups, A.alarm(b)) == (1, 2, 0); cut.append(x/1e6)         # 書かずに番地が進み、印も出ない
        say(f'SRAM の案、{name}', w); say('　T1 の 9 番だけが外れた後の、書かずに番地が進む語', cut)


if __name__ == '__main__': resist() if '抵抗' in sys.argv else close() if '閉じる' in sys.argv else lamps() if '灯' in sys.argv else rows()
