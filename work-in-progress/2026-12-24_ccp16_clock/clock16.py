"""7400sCCP16 の q0〜q3・取り込みの縁・手動 STEP・RESET を作る回路（16-A52〜A55）。論理だけで、遅れ・電圧・実測は含まない。遅れをばらつかせた計算は race16.py。
使い方: リポジトリの直下で  py -3 -B work-in-progress/2026-12-24_ccp16_clock/clock16.py　標準ライブラリのみ。外れたら assert で止まる。"""
import sys
from collections import Counter, deque
from pathlib import Path
HERE = Path(__file__).resolve().parent; sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parent/'2026-12-23_ccp16_requirements'))
import ctl16

# 1 行がゲート 1 個。書き方は ctl16.py と同じ（00・10・30 は NAND、32 は OR、157 は「選ぶ線 L のときの値 H のときの値」）。_n は L で有効
# 区切りの時計 CK は止めない。位相を進めるのは、q3 で GO がそろったとき（wait_n）と、q2 で止まる条件が無いとき（hold_n）だけ
SEQ = '''
q3_n = 32 Q1 Q2           ; q2_n = 00 Q2 Q1_n         ; q2k = 00 q2_n             ; wait_n = 32 q3_n GO       ; hold_n = 10 STOP q2k RS_n
HOLD = 00 wait_n hold_n   ; D1 = 157 HOLD Q2_n Q1     ; D2 = 157 HOLD Q1 Q2       ; last_n = 32 q3_n GO_n     ; CAP_n = 32 q3_n CF
T0k = 00 T0_n             ; h_n = 32 HALT_n T0k       ; go = 30 RS_n RF_n FAST_n RQ_n h_n                     ; RQCK = 132 STEP_n TICK_n
rq = 10 HALT_n CF_n RF_n  ; RQC_n = 00 rq             ; CK_n = 00 CK
a_n = 10 SY_n CF_n GO_n   ; b_n = 32 HALT_n T0_n      ; w_n = 32 q3_n a_n         ; HTD_n = 32 w_n b_n
'''
# CAP_n は q3 に入ると L になり、CF が立つ所（最後の q3 の真ん中）で 1 回だけ立ち上がる。待っている間は L のままで、縁は出ない。GO は入れない。GO が落ちるのと q3 に入るのが同じ縁に重なると、ひげになる（race16.py で見つけた）
# HTD_n に CF も入れるのは、q3 → q0 で GO が先に落ちる分のひげを止めるため
# 保持 8 個。CK の立上り: Q1 ← D1、Q2 ← D2、SY ← go、GO ← SY、RS ← RESET のスイッチ。CK の立下り: CF_n ← last_n。CF_n の立上り: RF ← RS。RQCK の立上り: RQ ← 1（RQC_n が L なら 0）
FF = 'Q1 Q2 SY GO RS CF RF RQ'.split()
STATE = {(0, 0): 'q3', (1, 0): 'q0', (1, 1): 'q1', (0, 1): 'q2'}                          # 1 回に 1 bit だけ変わる順。q1・q2 の窓は Q2 そのもの
ROWS = [(o, t, a.split()) for o, t, a in __import__('re').findall(r'(\w+) = (\d+) ([\w ]+?)\s*(?:;|$)', SEQ, 8)]

# 板の外へ配る線。保持の出力 Q1・Q2 は、直には板の外へ出さない（長い線のはね返りで保持が変わらないように）。上の回路の中では使わない線なので、固着は 2026-12-24_ccp16_drive/watch16.py で数える
# 74x244 の 8 本 = SCK ×4（計算の下位・上位・制御・自分の板）、CAPb_n、Q2b、RST_n ×2（制御・自分の板）。q2_n はゲートの出力なので、そのまま出す
SEND = [('SCK', 'buf', ['q3_n']), ('CAPb_n', 'buf', ['CAP_n']), ('Q2b', 'buf', ['Q2']), ('RST_n', 'buf', ['RF_n']), ('Q1b_n', '00', ['Q1'])]

def comb(s, e, fix={}):
    """保持の中身 s と、外の線 e（RST・HALT・FAST・STEP・TICK・AUTO・STOP・T。TICK は遅い刻みの発振で、AUTO のときだけ動く）から、ゲートの出力を全部決める"""
    v = dict(zip(FF, s)); v.update({k: fix[k] for k in fix if k in v}); v |= {k + '_n': 1 - v[k] for k in FF}
    v.update(HALT_n=1 - e['HALT'], FAST_n=1 - e['FAST'], STEP_n=1 - e['STEP'], TICK_n=1 - (e['TICK'] & e['AUTO']), STOP=e['STOP'], T0_n=1 - int(e['T'] and STATE[v['Q1'], v['Q2']] != 'q0'), CK=0)
    v.update({k: fix[k] for k in fix if k in v})
    for o, t, a in ROWS:
        x = [v[i] for i in a]; v[o] = fix[o] if o in fix else (x[2] if x[0] else x[1]) if t == '157' else int(any(x)) if t == '32' else 1 - all(x)
    return v
def order():
    done = set(FF) | {k + '_n' for k in FF} | set('HALT_n FAST_n STEP_n TICK_n STOP T0_n CK'.split()); left = list(ROWS); ROWS.clear()
    while left:
        ok = [r for r in left if set(r[2]) <= done]; assert ok, left
        for r in ok: done.add(r[0]); left.remove(r); ROWS.append(r)
order()
clr = lambda s, e, fix={}: s if comb(s, e, fix)['RQC_n'] else s[:7] + (0,)               # RQ の非同期の解除
def rise(s, e, fix={}):
    """CK の立上り"""
    if 'CK' in fix: return s
    v = comb(s, e, fix); n = (v['D1'], v['D2'], v['go'], v['SY'], e['RST'], v['CF'], v['RF'], v['RQ']); return clr(n, e, fix)
def fall(s, e, fix={}):
    """CK の立下り。CF_n が立ち上がったら（q0 の真ん中）、RF も動く"""
    if 'CK' in fix or 'CK_n' in fix: return s
    v = comb(s, e, fix); cf = 1 - v['last_n']; rf = v['RS'] if v['CF'] and not cf else v['RF']; return clr((v['Q1'], v['Q2'], v['SY'], v['GO'], v['RS'], cf, rf, v['RQ']), e, fix)
def press(s, e, fix={}):
    """RQCK の立上り（STEP を押す、または遅い刻みが 1 回来る）"""
    return clr(s[:7] + (1,), e, fix) if comb(s, e, fix)['RQC_n'] and not {'STEP_n', 'RQCK'} & fix.keys() and fix.get('TICK_n', 1) else s
q = lambda s: STATE[s[0], s[1]]
ENV = dict(RST=0, HALT=0, FAST=0, STEP=0, TICK=0, AUTO=0, STOP=0, T=0)

# ---- 1. 全部の状態。保持 8 個の 256 通りの、どこから始めても。スイッチは時計の半分ごとに、どう動いてもよい
def all_states():
    print('## 1. 状態の全部の組み合わせ')
    # 見張り: cap = この位相で CAP_n が立ち上がった数、w = 窓が開いている区切りの数、ok = 1 回でも位相の頭を通ったか、sp = RF が H の間に SCK が来たか、d = 溜まっている STEP（1 まで）
    seen, todo = set(), deque(); edges = 0; most = Counter()
    for i in range(256):
        s = tuple(i >> k & 1 for k in range(8))
        for T in (0, 1):
            for X in (0, 1): todo.append((s, T, X, 0, 0, 0, 0, 0))
    seen.update(todo)
    while todo:
        s, T, X, cap, w, ok, sp, low = todo.popleft()                                    # T = この位相は T0 か、X = 止まる条件があるか、low = いま CK が H のあと（次は立下り）か
        for RST in (0, 1):
            for HALT, FAST in ((0, 0), (1, 0), (0, 1)):
                e = {**ENV, 'RST': RST, 'HALT': HALT, 'FAST': FAST, 'T': T, 'STOP': X}
                for s0 in {clr(s, e), press(clr(s, e), e)}:
                    nT, nX, c, nw, nok, nsp = [T], [X], cap, w, ok, sp; edges += 1
                    if low:                                                              # 立下り
                        s1 = fall(s0, e)
                        if s1[5] and not s0[5]: c += 1; assert q(s1) == 'q3' and s1[3]    # 取り込む縁は、進むと決まった q3 の真ん中だけ
                        if s0[6] and not s1[6]: assert not ok or sp; nsp = 0              # RESET が解ける前に、SP を積む縁が必ず 1 回ある
                        if s1[6] and not s0[6]: nsp = 0
                        if ok and s1[6] != s0[6]: assert q(s1) == 'q0'                    # RESET は、線に何も出ていない q0 でだけ変わる
                    else:                                                                # 立上り
                        s1 = rise(s0, e); a, b = q(s0), q(s1); v = comb(s0, e)
                        if a != b: assert (a, b) in (('q3', 'q0'), ('q0', 'q1'), ('q1', 'q2'), ('q2', 'q3')); assert sum(x != y for x, y in zip(s0[:2], s1[:2])) == 1
                        if a == 'q3' and b == 'q0':
                            assert not ok or cap == 1, (s0, cap); assert s0[3]; c, nok = 0, 1; nT = [1] if s0[6] else [0, 1]; nX = [0, 1]
                            if s0[6]: nsp = 1
                        if a == b == 'q3': assert not s0[3]
                        if a == b == 'q2': assert X and not s0[4]                         # q2 に留まるのは、止まる条件があって RESET が来ていないときだけ
                        nw = (w + (b == 'q2' and a == 'q1')) if b in ('q1', 'q2') else 0
                        if b == 'q1' and a == 'q0': nw = 1
                        if a == 'q2' and b == 'q3' and ok: assert w == 2; most[w] += 1
                        if s1[6]: nT = [1]
                        if v['HTD_n'] == 0: assert a == b == 'q3' and HALT and T, 'ローダに渡してよい合図は、T0 の q3 で待っているときだけ'
                    for t in nT:
                        for x in nX:
                            n = (s1, 1 if s1[6] else t, x, min(c, 2), min(nw, 3), nok, nsp, 1 - low)
                            if n not in seen: seen.add(n); todo.append(n)
    print(f'保持 256 通り × T0 か × 止まる条件か の全部から始め、RESET・停止・速い・STEP をどの半区切りで動かしても、届く状態は {len(seen):,} 通り、たどった縁は {edges:,} 本。')
    print('どこでも成り立つ: 位相は q0 → q1 → q2 → q3 の順で、一度に変わるのは 1 bit だけ。取り込む縁は 1 位相に 1 回で、進むと決まった q3 の真ん中だけ。書込みの窓は 2 区切り。')
    print('RESET は q0 の真ん中でだけ変わり、解ける前に SP を積む縁が必ずある。ローダに渡してよい合図は、停止で T0 の q3 に待っているときだけ')

# ---- 2. 使い方ごと
def play(cells, s, e, T=lambda k: k == 0, stop=lambda k: 0, act={}, fix={}):
    """cells 区切り動かす。act[i] = その区切りの前にスイッチを動かす関数の名前と値。返り値は (状態, 位相の頭の時刻, 取り込んだ時刻, 窓の開閉, 位相の番号)"""
    e = dict(e); k = 0; heads, caps, win, log = [], [], [], []
    for i in range(cells):
        for name, val in act.get(i, ()):
            if name == 'STEP': s = press(s, e, fix)
            else: e[name] = val
        if s[6]: k = 0
        e['T'], e['STOP'] = int(T(k)), int(stop(k)); s = clr(s, e, fix); v = comb(s, e, fix); a = v['q3_n']; n = rise(s, e, fix); w = comb(n, e, fix)
        if not a and w['q3_n']:
            heads.append(i); k = 0 if s[6] else k + 1; e['T'], e['STOP'] = int(T(k)), int(stop(k)); w = comb(n, e, fix)
        s = n; c0 = w['CAP_n']; n = fall(s, e, fix); w2 = comb(n, e, fix)
        if not c0 and w2['CAP_n']: caps.append(i)
        s = n
        if s[6]: k = 0
        win.append(w2['Q2']); log.append((q(s) if not fix else '', k, s[6], w2['HTD_n'] == 0 and not (q(s) == 'q3' and e['HALT'] and e['T'] and not (s[2] or s[3] or s[5]))))   # 最後の欄 = ローダに渡してよい合図が、待っていないのに出ているか
    return s, heads, caps, win, log
RESET_ = (0, 0, 0, 0, 1, 0, 1, 0)                                                        # 電源が入った直後。電源の見張りが、Q1・Q2・SY・GO・CF・RQ を 0、RS・RF を 1 にそろえる
def uses():
    print('\n## 2. 使い方ごと')
    s, h, c, w, _ = play(400, RESET_, {**ENV, 'FAST': 1}); assert set(b - a for a, b in zip(h, h[1:])) == {4} and len(h) == len(c)
    print(f'速い運転: 1 位相はいつも 4 区切り（{len(h)} 位相）')
    s, h, c, w, _ = play(60, RESET_, ENV); assert len(h) == 1; print('電源投入: スイッチに触らなくても、RESET のまま 1 位相だけ進んで SP を 8000 にし、T0 の q3 で待つ')
    base = s; lost = Counter()
    for gap in range(1, 13):                                                             # STEP を gap 区切りおきに 20 回
        _, h, c, _, _ = play(400, base, ENV, act={5 + gap*j: [('STEP', 1)] for j in range(20)}); assert len(h) == len(c) <= 20; lost[gap] = 20 - len(h)
    assert all(lost[g] == 0 for g in range(5, 13)); print('STEP: 5 区切り（12.5〜25 us）以上あけて 20 回押すと、ちょうど 20 位相。もっと速い押し方では減るだけで、押した数より多くは進まない（' + '、'.join(f'{g} 区切りおき {20 - n} 位相' for g, n in lost.items() if n) + '）')
    for at in range(16):                                                                 # 動いている途中で停止にする。5 位相ごとに T0 が来る
        s, h, c, _, log = play(200, base, {**ENV, 'FAST': 1}, T=lambda k: k % 5 == 0, act={60 + at: [('FAST', 0), ('HALT', 1)]}); assert log[-1][0] == 'q3' and log[-1][1] % 5 == 0 and not comb(s, {**ENV, 'HALT': 1, 'T': 1})['HTD_n']
        n = len(h); s, h, _, _, log = play(100, s, {**ENV, 'HALT': 1}, T=lambda k: k % 5 == 0, act={9: [('STEP', 1)], 20: [('HALT', 0)]}); assert not h
    print('停止: どの区切りで切り替えても、いまの命令を最後まで進めてから、次の命令の T0 の q3 で待つ。停止の間の STEP は捨てる')
    T5 = lambda k: k % 5 == 0; held = {**ENV, 'HALT': 1}
    for n in range(1, 13):                                                               # 手動で n 位相進めたところで停止にする（16-D20）
        _, h, _, _, log = play(300, base, ENV, T=T5, act={**{3 + 9*j: [('STEP', 1)] for j in range(n)}, 9*n + 7: [('HALT', 1)]}); assert len(h) - n == -n % 5 and log[-1][0] == 'q3' and log[-1][1] % 5 == 0
    print('停止: 手動 STEP で命令の途中にいても、残りの位相は自分で進み、T0 の q3 で待つ')
    s = play(200, base, {**ENV, 'FAST': 1}, T=T5, act={33: [('FAST', 0), ('HALT', 1)]})[0]   # 見張りの印は、HALT を 1、FAST を 0 にする（16-A58）
    s, h, _, _, log = play(300, s, held, T=T5, act={5: [('STEP', 1)], 20: [('RST', 1)], 60: [('RST', 0)], 90: [('STEP', 1)]}); assert all(x[1] % 5 == 0 for x in log) and all(21 <= x <= 65 for x in h)
    assert not play(100, s, held, T=T5, act={10: [('HALT', 0)]})[1] and len(play(100, s, held, T=T5, act={10: [('HALT', 0), ('FAST', 1)]})[1]) > 20
    print('見張りの印: 付いている間は、STEP でも RESET を押して放しても T0 から先へ進まない。解除すると、手動なら待ったまま、「速い」なら走り出す（16-D24）')
    worst = 0
    for mode in ({'FAST': 1}, {}, {'HALT': 1}):
        for at in range(24):
            for X in (0, 1):
                s, h, c, w, log = play(120, base, {**ENV, **mode}, T=lambda k: k % 5 == 0, stop=lambda k: X and k == 3, act={2: [('STEP', 1)], 40 + at: [('RST', 1)], 80: [('RST', 0)]})
                on = [i for i, x in enumerate(log) if x[2]]; worst = max(worst, on[0] - 40 - at + 1); assert any(on[0] < x <= on[-1] + 1 for x in h) and on[-1] - 80 <= 5
                assert X or {len(x) for x in ''.join(map(str, w)).strip('1').split('0') if x} == {2}   # 窓は、RESET が来ても必ず 2 区切り
    print(f'RESET: 速い・手動・停止・「止まる条件で q2 に留まっている」のどこからでも、押して {worst} 区切り以内に、書込みの窓を閉じた後で効く。放すと 5 区切り以内に T0 から始まる')

# ---- 3. 線の固着。1 か所ずつ 0 と 1 に固めて、正しい回路と比べる
def stuck():
    names = sorted({r[0] for r in ROWS} | set(FF) | {i for r in ROWS for i in r[2] }); kinds = {}; T = lambda k: k % 5 == 0
    SCENE = [(dict(FAST=1), {30: [('RST', 1)], 44: [('RST', 0)]}, 0), ({}, {3 + 8*j: [('STEP', 1)] for j in range(12)}, 0), (dict(FAST=1), {33: [('FAST', 0), ('HALT', 1)]}, 0), (dict(FAST=1), {50: [('RST', 1)], 70: [('RST', 0)]}, 6)]
    def run(fix):
        """場面ごとの (位相の頭, 取り込んだ時刻, 止まる条件の無い位相の窓の長さ, ローダへの合図)"""
        out = []
        for mode, act, x in SCENE:
            s, h, c, w, log = play(120, RESET_, {**ENV, **mode}, T=T, stop=lambda k: x and k == x, act=act, fix=fix); w = [int(b and not (x and k == x)) for b, (_, k, *_) in zip(w, log)]
            e = {**ENV, **mode, 'T': 1}; [e.update({n: v}) for a in act.values() for n, v in a if n != 'STEP']; out.append((h, c, [len(r) for r in ''.join(map(str, w)).split('0') if r], comb(s, e, fix)['HTD_n']))
        return out
    good = run({}); assert all(set(o[2][:-1]) == {2} for o in good)
    def kind(n, x):
        bad = run({n: x})
        if bad == good: return 'この 4 場面では変わらない'
        if any(l > 2 for o in bad for l in o[2]): return '窓が閉じない'
        if any(l < 2 for o in bad for l in o[2][:-1]): return '窓が 1 区切りになる'
        if any(sum(a < c <= b for c in o[1]) != 1 for o in bad for a, b in zip(o[0], o[0][1:])): return '取り込む縁が 1 回でない'
        return '進まない' if all(len(o[0]) <= 1 for o in bad[:1] + bad[2:]) else '進み方だけが変わる'
    for n in names:
        for x in (0, 1): kinds[n, x] = kind(n, x)
    n = Counter(kinds.values()); print(f'\n## 3. 線の固着 {len(kinds)} 通り（{len(names)} 本 × 0 と 1）\n' + '、'.join(f'{k} {v}' for k, v in n.most_common()))
    for k in n: print(f'  {k}: ' + '、'.join(f'{a}={x}' for (a, x), y in kinds.items() if y == k))
    early = lambda fix: any(o[3] for at in range(20) for o in play(120, RESET_, {**ENV, 'FAST': 1}, T=T, act={33 + at: [('FAST', 0), ('HALT', 1)]}, fix=fix)[4])
    assert not early({}); bad = [f'{a}={x}' for a, x in kinds if early({a: x})]
    print(f'このうち {len(bad)} 通りは、CPU が動いている間に「ローダに渡してよい」の合図を出す（停止スイッチを 20 通りの時点で入れて見た）: ' + '、'.join(bad))
    return kinds

# ---- 4. IC の数
def count():
    per = {**ctl16.PER, '157': 4}; n = Counter(t for _, t, _ in ROWS + SEND if t not in ('132', 'buf')); assert len({a[0] for _, t, a in ROWS if t == '157'}) == 1; g = {t: -(-v//per[t]) for t, v in n.items()}
    ic = {'ゲートと選択 ' + '・'.join(f'74x{t} {n[t]} 回路' for t in sorted(n)): sum(g.values()), '保持 8 個 74x74': 4, '区切りの時計 74x124': 1, 'STEP の押しボタンの受け・遅い刻み・RQCK 74x132': 1, '板へ配る線（SCK・CAP_n・Q2・リセット）74x244': 1, 'LED 74x05': 1}
    print(f'\n## 4. IC の数: {sum(ic.values())} 個（前の見込みは 8 個）\n' + '、'.join(f'{k} {v} 個' for k, v in ic.items())); return sum(ic.values())
if __name__ == '__main__':
    all_states(); uses(); stuck(); count()
