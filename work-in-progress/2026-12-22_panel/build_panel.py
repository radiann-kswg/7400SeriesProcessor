"""操作部・ニキシー走査・16 進表示の card.json と足りない pinspec を作る。引数: 複製したリポジトリの根、pinouts.json"""
import json, sys, pathlib
root = pathlib.Path(sys.argv[1]); pin = {(e['part'], e['variant']): e for e in json.load(open(sys.argv[2], encoding='utf8'))}
def spec(part, variant):
    e = pin[part, variant]; ps = {}
    for t in e['pins'].split():
        n, name, d = t.split(':'); p = {'name': name.lstrip('/'), 'dir': d}
        if name.startswith('/'): p['attr'] = ['active_low']
        ps[n] = p
    out = {'part': part, 'package_pins': len(ps), 'source': {'doc_id': e['document'], 'page': e['pages'], 'checked': e['checked'],
           'method': 'Collection の pinouts.json から写した。' + variant + ' の照合。実際に使う型番は別途照合する', 'confidence': e['confidence'], 'url': e['url']}, 'pins': ps}
    (root/'hw/pinspec'/f'{part}.json').write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding='utf8')
for a in (('74x170','SN74LS170N'), ('74x670','CD74HC670E'), ('74x251','SN74HC251N'), ('74x17','SN7417N'), ('74x175','TC74HC175AP')): spec(*a)
(root/'hw/pinspec/LTV-851.json').write_text(json.dumps({'part': 'LTV-851', 'package_pins': 4, 'source': {'doc_id': 'LITE-ON LTV-851, BNS-OD-C131/A4, Rev. C (21st June)', 'page': '2 頁（無印 DIP-4 の端子図）、5 頁（絶対最大定格）、6 頁（電気・光学特性）', 'checked': '2026-12-22',
    'method': 'メーカー資料を目視。無印のインク印字・レーザー印字の両図で 1=A、2=K、3=E、4=C を確認。高圧回路の動作と絶縁は未検証。', 'confidence': 98, 'url': 'https://datasheet.octopart.com/LTV-851-Lite-On-datasheet-137081480.pdf'},
    'pins': {'1': {'name': 'A', 'dir': 'passive'}, '2': {'name': 'K', 'dir': 'passive'}, '3': {'name': 'E', 'dir': 'passive'}, '4': {'name': 'C', 'dir': 'passive'}}}, ensure_ascii=False, indent=2), encoding='utf8')

def ic(ref, part, dev, role, nets, why='この基板では使わない'):
    nets = nets.split(); d = dict(ref=ref, part=part, device=dev, role=role, pins={str(i): n for i, n in enumerate(nets, 1)})
    nc = {p: why for p, n in d['pins'].items() if n == 'NC'}
    if nc: d['nc'] = nc
    return d
def two(kind, ref, val, role, a, b): return dict(ref=ref, kind=kind, value=val, role=role, pins={'1': a, '2': b})
def rn(ref, val, role, nets): return dict(ref=ref, kind='RN', value=val, role=role, pins={str(i): n for i, n in enumerate(nets.split(), 1)})
def caps(n, start=1): return [two('C', f'C{i}', '0.1u', f'U{i-start+1} の電源', 'VCC', 'GND') for i in range(start, start+n)]
def save(name, **k):
    d = dict(card=name, title=k['title'], roles=k.get('roles', []), status='draft', notes=k['notes'], nets=k['nets'], connector=k['j1'],
             extra_connectors=k['ext'], components=k['comps'])
    if k.get('through'): d['pass_through'] = k['through']
    p = root/'hw/cards'/name; p.mkdir(exist_ok=True)
    (p/'card.json').write_text(json.dumps(d, ensure_ascii=False, indent=2)+'\n', encoding='utf8')

save('op_panel', title='操作部（自動・手動、STEP、RESET、速度）',
  notes=['D96・D42。J1 は本体 J13 と同番。IC なし。', 'SW1 は保持式で、閉じると自動。SW2・SW3 は押している間だけ VCC。', 'J2 は速度つまみ（1 kΩ、B カーブ）。右へ回し切った側の端子が 3 番。'],
  nets={'MAN': '開で手動（clk の R7 が H にする）、GND で自動', 'STEP_SW': '押下で VCC。clk の R で放電', 'RESET_SW': '押下で VCC。pmem の D26 と合流するので GND を出さない',
        'FREQ': '速度つまみの摺動端', 'FREQ_HI': 'つまみの上側', 'FREQ_LO': 'つまみの下側'},
  j1={'ref': 'J1', 'note': '本体 J13 へ 10 極', 'port': 'panel'},
  ext=[{'ref': 'J2', 'note': '速度つまみ。1 が左回し側、2 が摺動端、3 が右回し側', 'signals': ['FREQ_LO', 'FREQ', 'FREQ_HI']}],
  comps=[two('SW','SW1','AUTO/MANUAL 保持式','閉で自動','MAN','GND'), two('SW','SW2','STEP 押しボタン','押下で 1 位相','VCC','STEP_SW'),
         two('SW','SW3','RESET 押しボタン','押下で初期化','VCC','RESET_SW'), two('R','R1','1k','つまみの上限','VCC','FREQ_HI'), two('R','R2','1k','つまみの下限','FREQ_LO','GND'), two('C','C1','0.1u','速度電圧の雑音よけ','FREQ','GND')])

A = ' '
save('nixie_scan', title='ニキシー表示の走査（OUT 0〜5）', roles=['DISPBUF'],
  notes=['D4・D18・D19・D35・D48・D113・D114。D117。高圧はこの基板に入れない。J3 は陰極選択 nixie_141 の J1 と同番、J4 は陽極切替 nixie_anode の J1 と同番。',
         'D113: OUT 0〜3 が 2 桁ずつの BCD、OUT 4 が小数点、OUT 5 が桁の点灯許可（1 で点灯）。どちらも電源投入で 0。',
         'D114 の最初の点灯試験では、J3 の 1〜4 番を ND712Mk00 の J10 の 1〜4 番へ、J4 の 1〜7 番を J9 へ、J4 の 9 番を J10 の 5 番へ、J4 の 10 番を J8 の GND へ、1 本ずつつなぐ。このとき nixie_141 はつながない。'],
  nets={'IR8..11': 'ポート番号', 'OSTB_n': '出力ストローブ', 'A0..7': '書き込む値', 'NIXW_n': 'OUT 0〜3 で L', 'CTL_n': 'OUT 4〜7 で L', 'DP_CK': 'OUT 4 の終わりの立上り', 'EN_CK': 'OUT 5 の終わりの立上り',
        'EN0..7': '桁の点灯', 'DP0..7': '桁の小数点', 'BCD0..3': '走査中の桁の値', 'LO0..3': '下の桁の語（170、プルアップ）', 'HI0..3': '上の桁の語（670）', 'T0..2': '1 桁を 8 等分した刻み', 'S0..2': '走査中の桁。S0 が 1 で上の桁', 'LAST': '刻み 7 の判定', 'BLANK': '桁を替える前後に消灯',
        'DIG_OFF': 'H で全桁消灯', 'DIG0..7_n': '選んだ桁だけ L', 'DIG0..7': '選んだ桁だけ H', 'AN1..8': 'フォトカプラの LED へ', 'DP_SEL': '走査中の桁の小数点', 'DP_LED': '小数点のフォトカプラへ',
        'OSC': '走査の原発振', 'OSC_RC': '発振の充放電', 'POR_RC': '電源投入の遅れ', 'POR': '電源投入中は H', 'POR_n': '電源投入中は L',
        'R0..7': '通過のみ', 'EXTC5..7': '通過のみ', 'INRD_n': '通過のみ'},
  j1={'ref': 'J1', 'note': '拡張ポート入力側 60 極', 'port': 'expansion'},
  through=[f'R{i}' for i in range(8)]+['EXTC5','EXTC6','EXTC7','INRD_n'],
  ext=[{'ref': 'J2', 'note': '次段へ 60 極', 'port': 'expansion'}, {'ref': 'J3', 'note': 'nixie_141 の J1 と同番。1〜4 番は ND712Mk00 の J10 とも同番', 'signals': ['BCD0','BCD1','BCD2','BCD3','GND','VCC']},
       {'ref': 'J4', 'note': 'nixie_anode の J1 と同番。1〜7 番は ND712Mk00 の J9 とも同番', 'signals': [f'AN{i}' for i in range(1,9)]+['DP_LED','GND']}],
  comps=[
   ic('U1','74x139','74F139PC','ポートの選択','OSTB_n IR10 IR11 NIXW_n CTL_n NC NC GND NC NC EN_CK DP_CK IR9 IR8 CTL_n VCC','OUT 6〜15 は使わない'),
   ic('U2','74x170','SN74LS170N','下の桁 4 語（1・3・5・7 桁目）。出力は常に許可','A1 A2 A3 S2 S1 LO3 LO2 GND LO1 LO0 GND NIXW_n IR9 IR8 A0 VCC'),
   ic('U3','74x670','HD74LS670N','上の桁 4 語（2・4・6・8 桁目）。出力は常に許可','A5 A6 A7 S2 S1 HI3 HI2 GND HI1 HI0 GND NIXW_n IR9 IR8 A4 VCC'),
   ic('U4','74x273','74LS273N','桁の点灯許可（OUT 5）','POR_n EN0 A0 A1 EN1 EN2 A2 A3 EN3 GND EN_CK EN4 A4 A5 EN5 EN6 A6 A7 EN7 VCC'),
   ic('U5','74x175','HD74LS175P','小数点の下 4 桁（OUT 4）','POR_n DP0 NC A0 A1 NC DP1 GND DP_CK DP2 NC A2 A3 NC DP3 VCC','反転出力は使わない'),
   ic('U6','74x151','74F151','走査中の桁を点けるか','EN3 EN2 EN1 EN0 NC DIG_OFF BLANK GND S2 S1 S0 EN7 EN6 EN5 EN4 VCC','反転出力だけを使う'),
   ic('U7','74x251','SN74LS251N','走査中の桁の小数点','DP3 DP2 DP1 DP0 DP_SEL NC GND GND S2 S1 S0 DP7 DP6 DP5 DP4 VCC','正の出力だけを使う'),
   ic('U8','74x393','SN74HC393N','刻みと桁の計数','OSC GND T0 T1 T2 NC GND NC S2 S1 S0 GND T2 VCC','3 bit ずつ使う'),
   ic('U9','74x11','SN74HC11N','消灯の刻み','T0 T1 GND GND GND NC GND NC GND GND GND LAST T2 VCC','使わないゲート。入力は GND'),
   ic('U10','74x155','SN74LS155AN','桁の復号（3 → 8）','S2 DIG_OFF S1 DIG7_n DIG6_n DIG5_n DIG4_n GND DIG0_n DIG1_n DIG2_n DIG3_n S0 DIG_OFF S2 VCC'),
   ic('U11','74x240','MC74F240N','フォトカプラの駆動','GND DIG0_n DIG7 DIG1_n DIG6 DIG2_n DIG5 DIG3_n DIG4 GND DIG4_n DIG3 DIG5_n DIG2 DIG6_n DIG1 DIG7_n DIG0 GND VCC'),
   ic('U12','74x14','SN74HC14N','発振、電源投入の消去','OSC_RC OSC GND NC POR_RC POR GND POR_n POR NC GND NC GND VCC','使わないゲート。入力は GND'),
   ic('U13','74x175','74F175','小数点の上 4 桁（OUT 4）','POR_n DP4 NC A4 A5 NC DP5 GND DP_CK DP6 NC A6 A7 NC DP7 VCC','反転出力は使わない'),
   ic('U14','74x157','SN74ALS157AN','下の桁と上の桁を S0 で選ぶ','S0 LO0 HI0 BCD0 LO1 HI1 BCD1 GND BCD2 HI2 LO2 BCD3 HI3 LO3 GND VCC'),
   ic('U15','74x74','SN74HCT74N','桁の切替をまたぐ消灯。OSC の立上りで保持','VCC LAST OSC POR_n BLANK NC GND NC NC VCC GND GND VCC VCC','反転出力と 2 回路目を使わない'),
   ]+caps(14)+[two('C','C18','0.1u','U15 の電源','VCC','GND'), two('CP','C15','47u','給電入口','VCC','GND'), two('C','C16','10n','発振','OSC_RC','GND'), two('C','C17','1u','電源投入の遅れ','POR_RC','GND'),
   two('R','R1','18k','発振','OSC','OSC_RC'), two('R','R2','100k','電源投入の遅れ','VCC','POR_RC'), two('DIODE','D1','1N4148','電源断で C17 を放電','VCC','POR_RC'),
   two('R','R3','1k','小数点の LED 電流','DP_SEL','DP_LED'), two('R','R4','10k','ケーブルが外れたとき H','VCC','OSTB_n'), rn('RN1','2.2k x8','170 のプルアップと 670 の線の既定値','VCC LO0 LO1 LO2 LO3 HI0 HI1 HI2 HI3')]
   +[two('R',f'R{11+i}','120','桁の LED 電流',f'DIG{i}',f'AN{i+1}') for i in range(8)])

save('nixie_anode', title='ニキシー管 8 桁の陽極切替と管の接続', roles=['NIXIE'],
  notes=['D4・D18・D114・D117。数字の陰極は独立カード nixie_141（SN74141N）が選び、この基板は「どの管を光らせるか」と小数点、管 8 本の接続を受け持つ。回路の骨組みは ND712Mk00 と同じ。',
         '高圧（約 180 V）を扱う。HV・TA・EM・K・DPK の線は低圧の線（AN・DP_LED・GND）から 2.5 mm 以上離し、基板の上に絶縁のカバーを付ける（R5）。距離とカバーは基板化のときに審査する。',
         'J11〜J18 は IN-12B の管端子番号。1 は陽極、2 は 0、3〜11 は 9〜1、12 は小数点。旧 ND712 の直列コネクタとは異なる。PL31A-P の足番号・向き・取付寸法は現物照合まで保留。',
         '陽極の抵抗 R11〜R18 と小数点の抵抗 R19 の値は点灯試験で決める。初期値は 180 V・15 kΩ で 2.5 mA の実測例から。',
         'フォトカプラの LED の電流制限は nixie_scan 側（120 Ω と 1 kΩ）にある。この基板に 5 V は来ない。'],
  nets={'DP_LED': '小数点のフォトカプラの LED', 'AN1..8': '桁のフォトカプラの LED', 'K0..9': '数字の陰極（全桁共通）。消灯中は約 60 V まで上がる',
        'HV': '高圧入力（約 180 V）', 'HV_MID': '放電抵抗の中点', 'EM1..8': 'フォトカプラの出力', 'TA1..8': '管の陽極', 'DPK': '小数点の陰極（全桁共通）', 'DPK_R': '小数点の抵抗の先'},
  j1={'ref': 'J1', 'note': 'nixie_scan の J4 と同番', 'signals': [f'AN{i}' for i in range(1,9)]+['DP_LED','GND']},
  ext=[{'ref': 'J2', 'note': 'nixie_141 の J2 と同番。数字 1〜9、0 の順', 'signals': [f'K{d}' for d in (1,2,3,4,5,6,7,8,9,0)]},
       {'ref': 'J4', 'note': '高圧の入力。中央は空き（JST XH 3 極）', 'signals': ['HV','NC','GND'], 'nc': {'2': '高圧と GND を離すための空き'}}]
      +[{'ref': f'J{10+k}', 'note': f'{k} 桁目 IN-12B（一体型ソケット候補）', 'signals': [f'TA{k}','K0']+[f'K{d}' for d in range(9,0,-1)]+['DPK']} for k in range(1,9)],
  comps=[ic(f'U{k}','LTV-851','LTV-851',f'{k} 桁目の陽極を入れる',f'AN{k} GND EM{k} HV') for k in range(1,9)]
   +[ic('U9','LTV-851','LTV-851','小数点の陰極を引く','DP_LED GND GND DPK_R'),
     two('R','R1','470k','高圧の放電（上）','HV','HV_MID'), two('R','R2','470k','高圧の放電（下）','HV_MID','GND'), two('R','R19','10k','小数点の電流','DPK','DPK_R')]
   +[two('R',f'R{10+k}','15k',f'{k} 桁目の陽極の電流',f'EM{k}',f'TA{k}') for k in range(1,9)])

GLY = dict(enumerate('abcdef bc abdeg abcdg bcfg acdfg acdefg abc abcdefg abcdfg abcefg cdefg adef bcdeg adefg aefg'.split()))
dio = [(s, v) for s in 'abcdefg' for v in range(16) if s not in GLY[v]]
ld = json.loads((root/'hw/system.json').read_text(encoding='utf8'))['ports']['loader']['signals']
skip = {'LOE_n','PWE_n','LBUF_n','RUN_SW','NC'}
sig = ['NC' if s in skip else s for s in ld]
# 154 の Y0..Y15 の端子順。240 が反転するので、値 v のとき Y(15-v) が L
Y = {n: f'HX{15-n:X}_n' if n != 7 else 'NC' for n in range(16)}
save('hex_view', title='16 進 6 桁表示（番地 2 桁、データ 4 桁）',
  notes=['D101。ローダと本体をつなぐ 64 極リボンの途中に J1 を圧接する。本体・ローダの回路は変えない。',
         '番地は LA、データは PD。READ ではメモリの中身、WRITE ではローダの入力値が出る。RUN 中は消灯。',
         'DS1〜DS6 は陰極共通の 7 セグメント 1 桁。端子順は C-551 系の並びで、実部品で照合する。DS1 が番地の上の桁、DS6 がデータの一番下の桁。'],
  nets={'LA0..7': 'ローダの番地', 'PD0..15': 'プログラムメモリのデータ線', 'RUN': 'H で実行中。R で 5 V まで引き上げて HC で受ける', 'NB0..3_n': '選んだ桁の値を反転したもの', 'DS0..5_n': '選んだ桁だけ L',
        'S0..2': '走査中の桁', 'OSC': 'H の間だけ点灯', 'OSC_n': '立上りで次の桁へ', 'OSC_RC': '発振の充放電', 'OSC_D': 'L の間を短くする', 'CC0..5': '桁の陰極'}
       | {f'HX{v:X}_n': f'値 {v:X} のとき L' for v in range(16) if v != 8} | {f'S{s.upper()}': f'セグメント {s}。L で消灯' for s in 'abcdefg'}
       | {f'Q{s.upper()}': f'セグメント {s} の駆動' for s in 'abcdefg'} | {f'SEG_{s.upper()}': f'セグメント {s} の陽極' for s in 'abcdefg'},
  j1={'ref': 'J1', 'note': 'J12 と同番の 64 極。リボンの途中に圧接', 'signals': sig, 'nc': {str(i): 'この基板では使わない。線はリボンの中を通り抜ける' for i, s in enumerate(sig, 1) if s == 'NC'}},
  ext=[{'ref': f'DS{k}', 'note': f'7 セグメント。{"番地" if k<3 else "データ"} の桁', 'signals': ['SEG_E','SEG_D',f'CC{6-k}','SEG_C','NC','SEG_B','SEG_A',f'CC{6-k}','SEG_F','SEG_G'], 'nc': {'5': '小数点は使わない'}} for k in range(1,7)],
  comps=[
   ic('U1','74x240','MC74HCT240AN','番地の 2 桁','DS4_n LA0 NB3_n LA1 NB2_n LA2 NB1_n LA3 NB0_n GND LA4 NB3_n LA5 NB2_n LA6 NB1_n LA7 NB0_n DS5_n VCC'),
   ic('U2','74x240','MD74HCT240RE','データの下 2 桁','DS0_n PD0 NB3_n PD1 NB2_n PD2 NB1_n PD3 NB0_n GND PD4 NB3_n PD5 NB2_n PD6 NB1_n PD7 NB0_n DS1_n VCC'),
   ic('U3','74x240','MD74HCT240RE','データの上 2 桁','DS2_n PD8 NB3_n PD9 NB2_n PD10 NB1_n PD11 NB0_n GND PD12 NB3_n PD13 NB2_n PD14 NB1_n PD15 NB0_n DS3_n VCC'),
   ic('U4','74x154','CD74HC154EN','値の復号',' '.join([Y[n] for n in range(11)]+['GND']+[Y[n] for n in range(11,16)]+['GND','GND','NB3_n','NB2_n','NB1_n','NB0_n','VCC']),'8 は全部点くので消す線が要らない'),
   ic('U5','74x541','74HC541AP','セグメントの駆動','GND SA SB SC SD SE SF SG GND GND NC QG QF QE QD QC QB QA GND VCC','8 回路目は使わない。入力は GND'),
   ic('U6','74x17','CDB417E','桁の陰極を引く','DS0_n CC0 DS1_n CC1 DS2_n CC2 GND CC3 DS3_n CC4 DS4_n CC5 DS5_n VCC'),
   ic('U7','74x163','SN74HC163N','桁の計数','VCC OSC_n GND GND GND GND VCC GND VCC VCC NC S2 S1 S0 NC VCC','3 bit だけ使う'),
   ic('U8','74x138','SN74HC138N','桁の復号','S0 S1 S2 RUN GND OSC NC GND NC DS5_n DS4_n DS3_n DS2_n DS1_n DS0_n VCC','6・7 番目の区間は消灯'),
   ic('U9','74x14','74HC14AP','発振','OSC_RC OSC OSC OSC_n GND NC GND NC GND NC GND NC GND VCC','使わないゲート。入力は GND'),
   ]+caps(9)+[two('CP','C10','47u','給電入口','VCC','GND'), two('C','C11','10n','発振','OSC_RC','GND'), two('R','R1','100k','点灯の長さ','OSC','OSC_RC'), two('R','R2','6.8k','消灯の長さ','OSC','OSC_D'),
   two('DIODE','D35','1N4148','L の間だけ R2 を足す','OSC_D','OSC_RC'), two('R','R3','4.7k','RUN を 5 V まで引き上げる','VCC','RUN'),
   rn('RN1','10k x4','消灯中の入力を決める','VCC NB0_n NB1_n NB2_n NB3_n'), rn('RN2','10k x7','点灯側へ引き上げる','VCC SA SB SC SD SE SF SG')]
   +[two('R',f'R{11+i}','680','セグメントの電流',f'Q{s.upper()}',f'SEG_{s.upper()}') for i, s in enumerate('abcdefg')]
   +[two('DIODE',f'D{i}','1N4148',f'{v:X} で {s} を消す',f'HX{v:X}_n',f'S{s.upper()}') for i, (s, v) in enumerate(dio, 1)])
