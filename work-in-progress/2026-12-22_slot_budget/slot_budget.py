"""スロットの枠（未採用の案）を今の card.json・hw/elec・基板の外形と照合する。標準ライブラリのみ。
使い方: リポジトリの直下で  py -3 -B work-in-progress/2026-12-22_slot_budget/slot_budget.py
枠そのもの（LIMIT・DRIVE・DELAY・AMPS）はこのファイルの表が正本。終了コード 0 = 全部が枠に収まる。"""
import csv, json, re, sys
from collections import defaultdict
from pathlib import Path

ROOT = next(p for p in [Path.cwd(), *Path(__file__).resolve().parents] if (p/'hw/system.json').exists())
CARDS = ['alu8','mul','ram','acc','bsel','rsel','ctrl','pc','clk','pmem','io']
FIRST = ['acc','alu8','ram','rsel','mul']          # 先行 6 枚のうち母板に挿す 5 枚（reg8_574 は io の J3）
VMAX = 5.25

# 出力側が保証する電流 (カード, L mA, H µA)。今の出力 IC の規格値以下にそろえた案
DRIVE = {
 'A': ('acc',12,400), 'B': ('bsel',20,1000), 'CN_n': ('ctrl',20,1000), 'M': ('ctrl',20,1000),
 'IN': ('ctrl',20,1000), 'SEL_MUL': ('ctrl',20,1000), 'WR_n': ('ctrl',8,400), 'ACK': ('ctrl',8,400),
 'PCK': ('ctrl',8,400), 'PC_EN': ('ctrl',8,400), 'PC_LD_n': ('ctrl',8,400), 'INRD_n': ('ctrl',8,400),
 'OSTB_n': ('ctrl',8,400), 'COUT_n': ('alu8',8,400), 'F': ('alu8',8,400), 'P': ('mul',12,None),
 'DO': ('ram',8,400), 'R': ('rsel',8,400), 'ZERO_n': ('rsel',8,400), 'IR': ('pmem',24,3000),
 'PC': ('pc',4,400), 'RST_n': ('clk',4,400), 'RUN': ('clk',4,400), 'T0_n': ('clk',4,400),
 'T2_n': ('clk',4,400), 'T3_n': ('clk',4,400)}
# 出力が 2 か所ある線。DRIVE のカードと同じ保証を、ここのカードにも求める（R は IN の間だけ io が駆動）
ALSO = {'R': ['io']}
# 解放中の出力の漏れ (µA)。hw/elec の IOZ_abs_uA を使い、そこに無い型番だけここに書く（io DESIGN 5 章、SDAS142C p.3）
LEAK = {'SN74ALS244CN': 20}
# 入力側が加えてよい電流 (L mA, H µA)。線の範囲ごと。自分の表示・帰還の分も含む
LIMIT = {
 'A0-3': {'alu8':(6.0,150),'mul':(2.0,80),'ram':(1.6,40),'acc':(0.2,20),'io':(0.4,40)},
 'A4-7': {'alu8':(6.0,150),'mul':(2.0,80),'ram':(1.6,40),'acc':(0.2,20),'io':(0.4,40)},
 'B0-7': {'alu8':(6.0,150),'mul':(2.0,80),'bsel':(0.2,20)},
 'IR0-3': {'ram':(3.2,80),'bsel':(0.6,40),'pc':(0.6,20),'pmem':(0.2,20)},
 'IR4-7': {'bsel':(0.6,40),'pc':(0.6,20),'pmem':(0.2,20)},
 'IR8-11': {'alu8':(16.0,400),'ctrl':(0.6,60),'pmem':(0.2,20),'io':(1.6,80)},
 'IR12-15': {'bsel':(1.6,60),'ctrl':(1.2,40),'pmem':(0.2,20)},
 'CN_n': {'alu8':(12.0,300)}, 'M': {'alu8':(4.0,100),'ctrl':(0.4,40)},
 'IN': {'rsel':(1.6,80),'ctrl':(0.4,40)}, 'SEL_MUL': {'rsel':(1.6,80),'ctrl':(0.4,40)},
 'WR_n': {'ram':(3.2,80),'ctrl':(0.4,40)}, 'ACK': {'acc':(1.6,40),'ctrl':(0.4,40)},
 'PCK': {'pc':(1.6,40)}, 'PC_EN': {'pc':(1.6,40),'ctrl':(0.4,40)}, 'PC_LD_n': {'pc':(1.6,40)},
 'INRD_n': {'io':(1.6,40)}, 'OSTB_n': {'io':(1.6,40)}, 'COUT_n': {'ctrl':(1.6,40)},
 'F0-7': {'rsel':(1.6,40)}, 'P0-7': {'mul':(2.8,0),'rsel':(1.6,40)}, 'DO0-7': {'bsel':(1.6,40)},
 'R0-7': {'acc':(0.4,40),'rsel':(3.0,100),'io':(0.4,40)}, 'ZERO_n': {'ctrl':(1.6,40)},
 'PC0-7': {'pmem':(0.01,10)},
 'RST_n': {'ctrl':(1.2,120),'clk':(2.6,100),'pc':(0.01,10),'pmem':(0.01,10)},
 'RUN': {'ctrl':(0.4,40),'clk':(0.4,20),'pmem':(0.01,10)},
 'T0_n': {'ctrl':(0.4,40),'pmem':(0.01,10)}, 'T2_n': {'ctrl':(0.4,40)}, 'T3_n': {'ctrl':(2.0,80),'clk':(0.4,20)}}
# RST_n の比較案。clk U5 を ACT74、ctrl U13 を LS74 に組で替えるとき (今の試算, 枠)。Codex の slot_review.md（5e1d1fc）
RST_SWAP = {'clk':((1.802,22),(1.90,100)),'ctrl':((1.6,120),(1.60,120)),'pc':((0.001,1),(0.01,10)),'pmem':((0.002,2),(0.01,10))}
# 遅れ (名前, 担当, 今の値 ns, 枠 ns, 根拠)。100 kHz の段
DELAY = [
 ('CK4→PCK・ACK', 'clk＋ctrl', 52.8, 200, 'pmem DESIGN 5 章 18+29+5.8'),
 ('PCK→IR', 'pc＋pmem', 168.4, 1000, 'pmem DESIGN 5 章'),
 ('IR→DO', 'ram', 190, 1000, 'ram DESIGN 6 章（見積もり）'),
 ('IR・DO→B', 'bsel', 11, 200, 'bsel DESIGN 6 章'),
 ('A・B→P', 'mul', 191, 1000, 'mul DESIGN 6 章（保証外の試算）'),
 ('A・B・CN_n→F・COUT_n', 'alu8', 34, 1000, 'alu8 DESIGN 6 章'),
 ('F・P→R', 'rsel', 12, 200, 'rsel DESIGN 6 章'),
 ('R→ZERO_n→取り込み', 'rsel＋ctrl', 35, 200, 'io DESIGN 5 章 20+15')]
# IN の始まり: CK4↑ から RSEL が R を放すまで。T0 = 2500 ns の中で終える（今 276.7 ns、pmem DESIGN 5 章）
IN_RELEASE = (276.7 - 52.8 - 168.4, 500)
# 電源電流の最大 (今の試算 mA, 枠 mA)。SYSTEM 6.3 節
AMPS = {'alu8':(555,600),'mul':(280,300),'ram':(229,250),'acc':(86,100),'bsel':(110,130),'rsel':(124,150),
        'ctrl':(202,230),'pc':(66.36,100),'clk':(277.22,300),'pmem':(364,400),'io':(146,200)}

def elec(device):
    d, names = device.upper(), {p.stem.upper(): p for p in (ROOT/'hw/elec').glob('*.json')}
    if d.startswith(('SN74284','SN74285')): return json.loads(names['SN74284_SN74285'].read_text('utf-8'))
    best = [n for n in names if d.startswith(n)]
    return json.loads(names[max(best, key=len)].read_text('utf-8')) if best else None

def split(net):
    m = re.fullmatch(r'([A-Z]+?)(\d+)', net)
    return (m[1], int(m[2])) if m else (net, None)

def limit(net, card):
    base, bit = split(net)
    for k, v in LIMIT.items():
        m = re.fullmatch(r'([A-Z]+)(\d+)-(\d+)', k)
        if (m and m[1] == base and bit is not None and int(m[2]) <= bit <= int(m[3])) or k == net:
            return v.get(card)
    return None

def loads():
    load, drive, miss = defaultdict(lambda: defaultdict(lambda: [0.0,0.0])), defaultdict(dict), []
    ports = json.loads((ROOT/'hw/system.json').read_text('utf-8'))['ports']
    for c in CARDS:
        j = json.loads((ROOT/f'hw/cards/{c}/card.json').read_text('utf-8'))
        conn = j['connector']
        sig = set((ports[conn['port']] if 'port' in conn else conn)['signals']) - {'VCC','GND','NC'}
        for p in j['components']:
            pins = p.get('pins') or {}
            if p.get('kind') in ('R','RN'):
                m = re.search(r'([\d.]+)\s*(k|M)?', re.sub(r'^\d+x\s*', '', p['value']))
                r = float(m[1])*{'k':1e3,'M':1e6,None:1}[m[2]]
                if 'VCC' in pins.values():
                    for n in set(pins.values()) & sig: load[n][c][0] += VMAX/(r*0.95)*1e3
                continue
            if 'part' not in p: continue
            f = ROOT/f"hw/pinspec/{p['part']}.json"
            e = elec(p.get('device',''))
            if not e or not f.exists(): miss.append((c,p['ref'],p.get('device'))); continue
            ps = json.loads(f.read_text('utf-8'))['pins']
            il = {n:(abs(g.get('IIL_mA') or 0), g.get('IIH_uA') or 0) for g in e.get('inputs') or [] if isinstance(g,dict) for n in g['pins']}
            for num, net in pins.items():
                if net not in sig: continue
                s = ps.get(num) or {}
                if s.get('dir') == 'input':
                    if s['name'] not in il: miss.append((c,p['ref'],s['name'])); continue
                    load[net][c][0] += il[s['name']][0]; load[net][c][1] += il[s['name']][1]
                elif s.get('dir') not in (None,'ground','power','nc') and isinstance(e.get('output'),dict):
                    drive[net][c] = (p['device'], e['output'].get('IOL_mA') or 0, abs(e['output'].get('IOH_mA') or 0)*1e3)
    return load, drive, miss

def leak(device):
    e = elec(device) or {}
    return (e.get('output') or {}).get('IOZ_abs_uA') or LEAK.get(device)

def cases(net, load, drive, first, also):
    """駆動するカードごとに (カード, {カード: (L, H)})。ほかの出力は解放中の漏れとして足す"""
    for d in [first, *also]:
        got = {c: tuple(v) for c, v in load[net].items()}
        for o in [first, *also]:
            if o != d and o in drive[net]:
                k = leak(drive[net][o][0])
                if k is None: raise SystemExit(f'{net}: {drive[net][o][0]} の漏れの値が無い')
                l, h = got.get(o, (0.0, 0.0)); got[o] = (l + k/1e3, h + k)
        yield d, got

def outline(card):
    t = (ROOT/f'hw/cards/{card}/pcb/{card}.kicad_pcb').read_text('utf-8')
    xs, ys = [], []
    for b in re.split(r'\n\t(?=\()', t):
        if b.startswith(('(gr_line','(gr_arc','(gr_rect')) and '"Edge.Cuts"' in b:
            for x, y in re.findall(r'\((?:start|mid|end) ([-\d.]+) ([-\d.]+)\)', b): xs.append(float(x)); ys.append(float(y))
    return max(xs)-min(xs), max(ys)-min(ys)

def main():
    load, drive, miss = loads(); bad = [f'データなし {m}' for m in miss]
    print('## 負荷と駆動（今の値 / 枠 / 出力側の保証。mA・µA）')
    seen = {}
    for net in sorted(load, key=lambda n:(split(n)[0], split(n)[1] or 0)):
        base = split(net)[0] if split(net)[0] in DRIVE else net
        if base not in DRIVE: continue                       # 操作部・ローダ・カード内の線は対象外
        dc, dl, dh = DRIVE[base]
        also = ALSO.get(base, [])
        extra = set(drive[net]) - {dc, *also}
        if extra and base != 'P': bad.append(f'{net}: 表に無い出力 {sorted(extra)}')
        sl = sh = nl = nh = 0
        for d, got in cases(net, load, drive, dc, also):
            dev = drive[net].get(d)
            if not dev or dev[1] < dl or (dh and dev[2] < dh): bad.append(f'{net}: {d} の出力 {dev} が保証 {dl}/{dh} に足りない')
            for c,(l,h) in got.items():
                lim = limit(net, c)
                if lim is None: bad.append(f'{net}: {c} の枠が無い'); continue
                if l > lim[0]+1e-6 or h > lim[1]+1e-6: bad.append(f'{net}: {d} が駆動するとき {c} {l:.3f}/{h:.0f} が枠 {lim} を超える')
            nl = max(nl, sum(l for l,_ in got.values())); nh = max(nh, sum(h for _,h in got.values()))
        dc = '・'.join([dc, *also])
        for c in CARDS:
            lim = limit(net, c)
            if lim: sl += lim[0]; sh += lim[1]
        if sl > dl+1e-6 or (dh and sh > dh): bad.append(f'{net}: 枠の合計 {sl:.2f}/{sh} が保証 {dl}/{dh} を超える')
        seen.setdefault((base, round(nl,3), round(nh), round(sl,2), sh, dc, dl, dh), []).append(net)
    for (b,nl,nh,sl,sh,dc,dl,dh), nets in seen.items():
        n = nets[0] if len(nets)==1 else f'{nets[0]}..{nets[-1]}'
        print(f'| `{n}` | {dc} | {nl:.3f} / {nh} | {sl:.2f} / {sh} | {dl} / {dh or "プルアップ"} | {dl-sl:.2f} |')
    a, b = ([sum(v[i][j] for v in RST_SWAP.values()) for j in (0,1)] for i in (0,1))
    print(f'RST_n の比較案（組で交換） 今の試算 {a[0]:.3f} / {a[1]}、枠 {b[0]:.2f} / {b[1]}、保証 4 / 400')
    if b[0] > 4 or b[1] > 400 or any(n[j] > m[j] for n, m in RST_SWAP.values() for j in (0,1)): bad.append('RST_n の比較案が枠を超える')
    print('\n## 遅れ（ns）')
    for r in DELAY:
        print('| %s | %s | %.1f | %d | %s |' % r)
        if r[2] > r[3]: bad.append(f'遅れ {r[0]}')
    path = lambda i, skip: sum(r[i] for r in DELAY if r[1] != skip)
    now, cap = max(path(2,'mul'),path(2,'alu8')), max(path(3,'mul'),path(3,'alu8'))
    print(f'最長の合計 今 {now:.1f} ns / 枠 {cap} ns / 使える時間 T0+T1 = 5000 ns（100 kHz）')
    if cap > 5000: bad.append('枠の遅れの合計が 5000 ns を超える')
    now, cap = (DELAY[0][i] + DELAY[1][i] + IN_RELEASE[i-2] for i in (2, 3))
    print(f'IN で RSEL が放すまで 今 {now:.1f} ns / 枠 {cap} ns / 使える時間 T0 = 2500 ns')
    if cap > 2500: bad.append('IN の枠が 2500 ns を超える')
    print('\n## 電源電流（mA）')
    for c,(a,b) in AMPS.items():
        print(f'| {c} | {a} | {b} |')
        if a > b: bad.append(f'電流 {c}')
    print('合計 今 %.0f / 枠 %.0f（io 込み）' % (sum(a for a,_ in AMPS.values()), sum(b for _,b in AMPS.values())))
    print('\n## 大きさ（mm）')
    rows = {r['card']: r for r in csv.DictReader((ROOT/'work-in-progress/2026-12-22_main_route/mech_j1_holes.csv').open(encoding='utf-8-sig')) if r['plan']=='plan2kai'}
    for c in CARDS[:10]:
        r = rows[c]; w, h = float(r['card_x2'])-float(r['card_x1']), float(r['card_y2'])-float(r['card_y1'])
        if (ROOT/f'hw/cards/{c}/pcb/{c}.kicad_pcb').exists():
            x, y = outline(c); s = f'{x:.1f} × {y:.1f}'
            if x > w+0.05 or y > h+0.05: bad.append(f'大きさ {c} {s} > {w}×{h}')
        else: s = '基板の正本なし'
        print(f'| {c} | {s} | {w:g} × {h:g} |')
    firstbad = [b for b in bad if any(re.search(rf'\b{c}\b', b) for c in FIRST)]
    print(f'\n枠から外れた件数 {len(bad)}、うち先行 5 枚に関係するもの {len(firstbad)}')
    for b in bad: print('-', b)
    return bool(bad)

if __name__ == '__main__': sys.exit(main())
