"""電源電流の再集計（D157 で未確定のまま残った分）。計算だけで、実測ではない。
使い方: リポジトリ直下で  python -B work-in-progress/2026-12-22_slot_budget/power_recount.py
slot_budget.py の AMPS（スロットごとの今の値と仮の枠）に、スロットの外の負荷を足し、
降圧器・配線・接点・保持の 4 つに当てる。保護の最終段は型番が未定なので、電流 X を振って余りを出す。
配線と保持の式は 2026-12-22_order の power.py・rail_loss.py・test_buck.py と同じもの（数値が一致することを下で確かめる）。"""
import json, math, re, runpy, sys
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
    'J11 の先の操作・表示基板': (370, 380, 'L'),          # 2026-12-22_panel/DESIGN.md 2 章。中身は 7 章（未照合は U1 の 20 mA と他社品の資料）
    'J12・J13（ローダ・操作部）': (500, 500, 'R'),         # 2026-12-22_order/power.md 1 章の仮の値。ローダの型番は未決。全部 LS の上限は 7 章
}
# シミュレーションに渡すための仮の割り当て mA（見積もりではなく「ここまでなら使ってよい」という上限の置き方。未承認）
ALLOC = {
    '動的な消費': 110,                                    # 2 章の上限 105 mA を切り上げ。左右は 2 章の比で分ける
    '保護の最終段・保持・照合': 100,                      # 4 章で残る 108 mA（pmem が仮の枠いっぱいのとき）の内側
    '左の表示の追加': 120,                                # 2026-12-22_order/entry_load.py が検算で左に足していた分。根拠は未確認
}
# スロットの外の中身。ICC の最大 mA と出典（TI の資料の PDF の頁。2026-12-23 に頁を目で見た。True = 見た、False = 見ていない）
# 実型番が TI でないもの（HD74LS…、MC74F…、74F…）は、同じ番号の TI の資料を当てた値で、そのメーカーの資料は未照合
SCAN = {  # 2026-12-22_panel の nixie_scan。HC・HCT の U8・U9・U12・U15 は静的な電流が µA 台なので入れない
    'U1 74F139PC': (20, 'Fairchild 74F139 の資料の写し p.3（Codex が 2026-12-23 に目視。こちらは未見）', False), 'U2 SN74LS170N': (40, 'SDLS065 p.7', True),
    'U3 HD74LS670N': (50, 'SDLS193 p.5（panel/DESIGN.md）', False), 'U4 74LS273N': (27, 'SDLS090 p.5', True),
    'U5 HD74LS175P': (18, 'SDLS068A p.5', True), 'U6 74F151': (21, 'SDFS023A p.4（SN74F151B）', True),
    'U7 SN74LS251N': (12, 'SDLS085 p.5（panel/DESIGN.md）', False), 'U10 SN74LS155AN': (10, 'SDLS057 p.6（panel/DESIGN.md）', False),
    'U11 MC74F240N': (75, 'SDFS061A p.3（出力 L）', True), 'U13 74F175': (34, 'SDFS058B p.3', True),
    'U14 SN74ALS157AN': (11, 'SDAS081C p.4', True)}
SCAN_REST = 25 + 22                                      # nixie_141 の SN74141N 25 mA と LED 約 22 mA（panel/DESIGN.md 2 章）
# ローダの候補（docs/design/LOADER.md 1 章の番号と個数）を全部 LS で組んだときの上限。型番は未決なので、設計の値ではない
LOADER_LS = {  # 番号: (個数, ICC の最大 mA, 出典)
    '14': (1, 21, 'SDLS049C p.5 ICCL'), '93': (1, 15, 'SDLS940A p.9'), '156': (1, 10, 'SDLS057 p.7'),
    '153': (1, 10, 'SDLS055A p.5 ICCL'), '221': (1, 27, 'SDLS213B p.8 トリガ中'), '273': (2, 27, 'SDLS090 p.5'),
    '193': (2, 34, 'SDLS074 p.8'), '245': (2, 95, 'SDLS146B p.5 出力 Hi-Z'), '00': (1, 4.4, 'SDLS025D p.6 ICCL'),
    '10': (1, 3.3, 'SDLS035 p.4 ICCL')}
CMOS245 = 2*.06 + 16*2.9 + 16*1.5                        # LBUF を SN74HCT245N ＋ SN74AHCT245N にしたときの 2 個の最大 mA。解放中に両側 16 本へ TTL の電圧が来るとみなす（ΔICC。SCLS020H p.5、SCLS233S p.5）
HEX_VIEW = 106                                           # 前の数え方の中の値（2026-12-23 21:10 の版の 106 mA のまま止めてある。いまの値は下の LOADER_NOW）。 hex_view2 の基板の電源電流の上限 mA（同時には起きない最大どうしの和。U6 41.0＋セグメント 7 本 39.6＋RN1 14.7＋RN2 3.7＋R3 1.2＋CMOS と発振 2.1＋J2 の引下げ 3.4。hex_view2/DESIGN.md 7 章と check_drive.py、main 124f04b、審査待ち。2026-12-23 21:10 までは 41 + 8*4 = 73 と数えていた）
HEX_SIM = (152, 113)                                     # 同 7 章。同時に起きる組: 点灯中の読出し（PD 16 本が TTL の H）、実行中（消灯、LA も TTL の H）
# ローダのいまの値 mA。回路の担当がいまの配線の IC 37 個で数え直した（2026-12-23_loader/check_power.py と README「電流と電圧」、main d3b60f5、2026-12-23 23:33、審査待ち）。
# 記憶の案が決まっていないので 2 つに分ける。(ローダの基板, ＋16 進表示〈上限 107 mA と入力の増分〉, ＋表示の故障 59 mA)。上の LOADER_LS・HEX_VIEW は前の数え方（機能設計案の候補の IC 13 個）で、check_lbuf.py と check_power.py が読むので残す
LOADER_NOW = {
    '共通部だけ（U1〜U20、SRAM のまま）': {'単純な和': (158, 334, 393), '状態ごとの最大（停止）': (135, 288, 347)},
    '共通部＋書込みの手順（EEPROM の案、U21〜U37）': {'単純な和': (262, 438, 497), '状態ごとの最大（停止）': (234, 387, 446)},
}
# 回路の担当の見積もり（2026-12-23_loader/README.md「EEPROM の案に条件を入れた場合の数」「記憶を SRAM のままにする場合のローダ」、main fea8c40、2026-12-24）。
# 配線して数えた値ではない。審査待ち。(ローダの基板の下, 上) mA、単純な和。判定（bad）には入れない
LOADER_EST = {
    'SRAM の案（IC 43〜45 個）': (203.656 + .544, 250.268 + .544),   # check_power.py sram の丸める前の値に、手順の IC 7 → 11 個（2026-12-25_sram_seq、main 5d2190c）の静止 0.320 と動く分 0.224 を足した。TTL の H を受ける入力は RUN の 1 本のまま。pmem から戻る線 3 本は CMOS と置いた
    # 下の 3 行の増分は、loader_forms.py が回路の担当の配線の写し（2026-12-24_loader_mark16/mark16.py）から数えた値。同 README の 58.9 mA より 5.8 mA 大きいのは、U37 が新しく受ける PD9・PD10 の 2 本（2.9 mA ずつ）
    'EEPROM の案＋印の条件（IC 44 個）': (261.653 + 64.738,)*2,   # 印を語から作り 2 つとも 16 bit で比べる 7 個
    'EEPROM の案＋印の条件と完了の記録（IC 48 個）': (261.653 + 65.282,)*2,  # さらに IC ごと・組ごとの完了の記録 4 個（同 README 3 章）
    'EEPROM の案＋同、合わない側の確かめと待機中の見張り（IC 52 個）': (261.653 + 65.791,)*2,  # さらに 4 章の N12・N13 と、2026-12-24_loader_idle の watchx（U38・U39）
    'EEPROM の案＋所有者 2026-12-24 の条件と見張りを全部（IC 58〜60 個）': (261.653 + 65.791 + 11.6 + 8*(.08 + .086),)*2,  # さらに番地の写しが U18 の出力を受ける 4 本 11.6＋残る 6〜8 個の静止と動く分（8 個、出力 8 本ずつと置いた）。この 6〜8 個は配線していない
}
IDLE_STOP = {'stopx': 0.12, 'watchx': 0.25}               # EEPROM の案で、待機中の書込みの許可を止める形の増分 mA（2026-12-24_loader_idle/README.md 4 章。RUNX から取る形）
PD_CLASH = {n: 16*5250/(.95*r) for n, r in (('680 Ω', 680), ('1 kΩ', 1000))}  # 同 README「直列抵抗の値」（main 05c2688）。PD の直列抵抗（±5 %）ごとの、16 本がぶつかり続ける故障の上乗せ mA。値は未採用で、判定の条件しだいで変わる
HEX_DICC = 24*2.9                                        # hex_view2 の保持の段（HCT574・HCT273）に TTL の H が来て増える分。PD 16 本＋LA 8 本 × 2.9 mA（SCLS177H p.5、SCLS068H p.5。2026-12-23 に頁を目視。hex_view2/DESIGN.md 6 章）
HEX_FAULT = 59                                           # 同 6 章。U15 の出力が固まり、2 組の 574 が逆の値を出し続けたときの 16 本の合計の上限 mA（直列 1.5 kΩ）。故障のときだけ
LD_LED = 16*(5.25 - 1.6)/1.235                           # LD の黄 LED 16 灯。1.3 kΩ −5 %・VF 1.6 V（2026-12-23_loader/README.md。pmem の番地の LED と同じ付け方）
CMOS_BOTH = (.08 + .02) + (2*.08 + 8*2.9)                # 採用の組（所有者 2026-12-23 16:01・16:33）。LBUF は片方向の SN74HCT541N ＋ SN74AHCT541N で静止の電流だけ、LD の 273 は HCT 級で入力 8 本に TTL の電圧（check_lbuf.py と同じ数え方）
RUN_SW = 5.25/.2565                                      # RUN_SW の出力に流れ続ける分（LOADER.md 4.3 節の 20.5 mA）
PROTECT = [0, 36, 50, 100, 144, 200]                     # 保護の最終段・保持・照合（案 A、pmem と同じ板）の電流 X mA
HOLD_AUX = 45                                            # 保持の対象に入れる pmem 以外の分 mA（order/retention_check.md）
BUCK_A, BUCK_V, EFF, PS1_W = 6.0, 5.141, 0.88, 3.75      # PTN78020W の 25 ℃ 自然空冷の上限、設定例、仮の効率、絶縁電源の入力（order/buck.md）
PS1_CASE_A = (0.216*12, 0.859*12)                        # 昇圧の入力の案 A（THM 6-1212、未採用・審査待ち）の絶縁電源の入力 W。ふだん 216 mA、制限まで行く故障 859 mA（12 V）。回路の担当の計算（2026-12-24 10:36、main 1c0f03a の 2026-12-23_boost_stop/check_stop.py 4 章。限界は 312 mA で 3.74 W、表の 3.75 W との差は 0.01 W。その前は 215・210・208・196 mA。効率 89% は代表値で、こちらでは資料を見ていない）
# 配線（mΩ・mV）。power.py と同じ: 線 21 mΩ/m × 0.35 m ＋接点 2 個、右の板銅は core 0.910 A で J10 まで 6.0 mV、
# J12・J13 と保護の分は J10 と同じ幹線 7.51 mΩ に流すとみなす（大きめ）。左の板銅は 1.530 A で 15.1 mV
CORE10_MV, CORE10_A, TRUNK, LEFTCU_MV, LEFTCU_A = 4.3 + 1.7, 0.910, 5.68 + 1.83, 15.1, 1.530
# スロット別の銅箔（8 章）。cu_matrix.py が母板 T5d の写しから作った、電源の極ごとの伝達抵抗の表（mΩ）
CU = json.loads((HERE/'copper_matrix.json').read_text('utf-8'))
SLOT = {m['mate']: m['ref'] for m in json.loads((ROOT/'hw/system.json').read_text('utf-8'))['motherboard']}
L2_DCR = 20                                              # J10 の手前のコイルの直流抵抗の上限 mΩ（2026-12-23_power_entry3 の L2 の条件。未採用の案）
PWR_LOADS = {'L': [.555, .280, .229, .086, .110, .124, .146], 'R': [.202, .067, .236, .405, 0, 0]}   # 2026-12-22_main_route/pwr.ps1 の負荷 A
PWR_MV = {'L': (8.0, 4.1), 'R': (5.9, 1.7)}              # 同 README の結果（VCC・GND の最大 mV）。表がこれを再現することを確かめる
# 降圧器 PTN78020W の代表曲線（TI SLTS228C。出力 5 V・25 ℃。2026-12-23 に頁を拡大して目で読んだ値。誤差は ±0.1 W・±1 mVpp・±2 ℃ほど）
# 出力 A: (損失 W, リップル mVpp, 自然空冷で使える周囲温度の上限 ℃)。温度の曲線は 100 × 100 mm・両面・銅 70 µm の板にはんだ付けしたとき
PTN = {15: {2: (1.45, 20.5, 85), 3: (1.9, 22, 78), 4: (2.4, 24, 69), 5: (3.0, 26.5, 59), 6: (3.7, 29, 48)},     # p.7 図 7〜9（入力 15 V）
       7: {2: (0.6, 14, 85), 3: (0.95, 15.5, 85), 4: (1.4, 17.5, 83), 5: (2.0, 19.5, 73), 6: (2.7, 21, 62)}}   # p.6 図 2・3・5（入力 7 V）
THETA, T_INSIDE = 16.6, 109.2                            # 図 8・9 の 3〜6 A の 4 点を直線に当てた傾き K/W と切片 ℃（資料の値ではなく、曲線からの見積もり）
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


def nodes(case):
    """シミュレーションの 3 つの節点に流す電流 A。case: 'now' 今の値、'frame' 仮の枠、'alloc' 仮の枠＋仮の割り当て。
    left = 左の母板と J11 の先、right = 右の母板のうち J10 以外（ローダ・操作部を含む）、j10 = pmem と保持の対象。"""
    col = 0 if case == 'now' else 1
    a = ALLOC if case == 'alloc' else dict.fromkeys(ALLOC, 0)
    dl, dr = dynamic(LEFT, 4e5), dynamic(RIGHT, 4e5)
    left = sum(AMPS[c][col] for c in LEFT) + OUTSIDE['J11 の先の操作・表示基板'][col] + a['左の表示の追加'] + a['動的な消費']*dl/(dl + dr)
    right = sum(AMPS[c][col] for c in RIGHT if c != 'pmem') + OUTSIDE['J12・J13（ローダ・操作部）'][col] + a['動的な消費']*dr/(dl + dr)
    j10 = AMPS['pmem'][col] + HOLD_AUX + a['保護の最終段・保持・照合']
    return {'left': left/1000, 'right': right/1000, 'j10': j10/1000}


def slot_amps(case, ld='J12'):
    """A。コネクタごとの電流。case は nodes() と同じ。J12・J13 の分は ld の 1 つに片寄せする。"""
    col = 0 if case == 'now' else 1
    a = ALLOC if case == 'alloc' else dict.fromkeys(ALLOC, 0)
    i = {SLOT[c]: AMPS[c][col] for c in LEFT + RIGHT}
    dl, dr = dynamic(LEFT, 4e5), dynamic(RIGHT, 4e5)
    for cs, d in ((LEFT, dl), (RIGHT, dr)):                  # 動的な消費は、板の中ではカードの静的な電流の比で分ける
        tot = sum(AMPS[c][col] for c in cs)
        for c in cs: i[SLOT[c]] += a['動的な消費']*d/(dl + dr)*AMPS[c][col]/tot
    i['J11'] += OUTSIDE['J11 の先の操作・表示基板'][col] + a['左の表示の追加']
    i['J10'] += HOLD_AUX + a['保護の最終段・保持・照合']
    i.update({'J12': 0, 'J13': 0}); i[ld] = OUTSIDE['J12・J13（ローダ・操作部）'][col]
    return {k: v/1000 for k, v in i.items()}


def copper(amps):
    """mV。コネクタごとの (VCC 側, GND 側) の銅箔の降下。極ごとに足し、コネクタの中で一番悪い極を取る。"""
    out = {}
    for b in (CU['L'], CU['R']):
        cur = [amps[s] for s in b['slots']]
        for s in b['slots']:
            out[s] = tuple(max(sum(r*c for r, c in zip(row, cur)) for k, row in b[net].items() if k.split('.')[0] == s)
                           for net in ('VCC', 'GND'))
    return out


def ptn(a, vin=15):
    """出力 a [A] での (損失 W, リップル mVpp, 周囲温度の上限 ℃)。読み取った点の間は直線でつなぐ。"""
    t = PTN[vin]; lo = min(max(int(a), 2), 5)
    return tuple(t[lo][k] + (t[lo + 1][k] - t[lo][k])*(a - lo) for k in range(3))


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

    for side, (v, g) in PWR_MV.items():                              # 伝達抵抗の表が、母板の配線試作の結果を再現すること
        d = copper(dict(dict.fromkeys(CU['L']['slots'] + CU['R']['slots'], 0), **dict(zip(CU[side]['slots'], PWR_LOADS[side]))))
        assert abs(max(x[0] for x in d.values()) - v) < .06 and abs(max(x[1] for x in d.values()) - g) < .06, (side, d)
    for case in ('now', 'frame', 'alloc'): assert abs(sum(slot_amps(case).values()) - sum(nodes(case).values())) < 1e-9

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
    assert PS1_CASE_A[0] <= PS1_W                        # ふだんは上の表（3.75 W）の内側
    wf = w - PS1_W + PS1_CASE_A[1]
    print(f'絶縁電源を案 A（THM 6-1212、未採用）にしたとき: ふだんの入力は {PS1_CASE_A[0]:.2f} W で、表の {PS1_W} W より小さい。'
          f'制限まで行く故障では {PS1_CASE_A[1]:.1f} W になり、X = {x} mA の行の 12 V 側は {wf/12:.2f} / {wf/10.8:.2f} / {wf/9.38:.2f} A。')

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

    print('\n## 6. シミュレーションに渡す電流（A。power_sim.py が使う）')
    print('| 場合 | 左 | 右（J10 以外） | J10 | 計 |\n|---|---:|---:|---:|---:|')
    for case, n in (('now', '今の値'), ('frame', '仮の枠'), ('alloc', '仮の枠＋仮の割り当て')):
        d = nodes(case); print(f'| {n} | {d["left"]:.3f} | {d["right"]:.3f} | {d["j10"]:.3f} | {sum(d.values()):.3f} |')
        if sum(d.values()) > BUCK_A: bad.append(f'降圧器 {n}')
    print('仮の割り当て: ' + '、'.join(f'{k} {v} mA' for k, v in ALLOC.items()) + f'、保持回路 {HOLD_AUX} mA（どの場合にも入れる）')

    print('\n## 7. スロットの外の中身（資料の値）')
    scan = sum(v[0] for v in SCAN.values()); seen = sum(v[0] for v in SCAN.values() if v[2])
    print('| nixie_scan の IC | ICC の最大 mA | 出典 | 頁を見た |\n|---|---:|---|---|')
    for k, (ma, src, ok) in SCAN.items(): print(f'| {k} | {ma} | {src} | {"はい" if ok else "いいえ"} |')
    j11 = scan + SCAN_REST
    print(f'IC の合計 {scan} mA（うち今回頁を見た分 {seen} mA）。nixie_141 と LED の {SCAN_REST} mA を足して {j11} mA。'
          f'1 章の {OUTSIDE["J11 の先の操作・表示基板"][0]} mA に対する余り {OUTSIDE["J11 の先の操作・表示基板"][0] - j11} mA')
    assert j11 <= OUTSIDE['J11 の先の操作・表示基板'][0]
    print('\n| ローダの候補（全部 LS） | 個数 | 1 個の最大 mA | 小計 mA | 出典 |\n|---|---:|---:|---:|---|')
    for k, (n, ma, src) in LOADER_LS.items(): print(f'| 74LS{k} | {n} | {ma} | {n*ma:g} | {src} |')
    ls = sum(n*ma for n, ma, _ in LOADER_LS.values()); cmos = ls - 2*LOADER_LS['245'][1] + CMOS245
    cap = OUTSIDE['J12・J13（ローダ・操作部）'][1]
    print(f'IC の小計 {ls:.1f} mA（174 は HC の案なので 0 とみなす。LOADER.md 4.1 節）。hex_view2 の {HEX_VIEW} mA、'
          f'LD の LED 16 灯 {LD_LED:.1f} mA、RUN_SW の出力 {RUN_SW:.1f} mA を足す。')
    print('| 組み方 | 最大 mA | 仮の値 500 mA |\n|---|---:|---|')
    both = ls - 2*LOADER_LS['245'][1] - 2*LOADER_LS['273'][1] + CMOS_BOTH
    for name, base in (('全部 LS', ls), ('LBUF の 245 を SN74HCT245N ＋ SN74AHCT245N', cmos),
                       ('採用: LBUF を SN74HCT541N ＋ SN74AHCT541N、273 も HCT・AHCT（所有者 2026-12-23 16:01・16:33）', both)):
        t = base + HEX_VIEW + LD_LED + RUN_SW
        print(f'| {name} | {t:.0f} | {"入る" if t <= cap else "超える"} |')
    assert max(cmos, both) + HEX_VIEW + LD_LED + RUN_SW <= cap
    top = both + HEX_VIEW + LD_LED + RUN_SW
    print(f'16 進表示の保持の段（HCT）に TTL の H が来る分 {HEX_DICC:.1f} mA（PD 16 本 {16*2.9:.1f}、LA 8 本 {8*2.9:.1f}）を採用の組に足すと {top + HEX_DICC:.0f} mA、'
          f'仮の値 {cap} mA までの残り {cap - top - HEX_DICC:.0f} mA。故障 1 つ（2 組の 574 が逆の値を出し続ける）でさらに {HEX_FAULT} mA 以下、計 {top + HEX_DICC + HEX_FAULT:.0f} mA。')
    assert top + HEX_DICC + HEX_FAULT <= cap
    sim = top - HEX_VIEW + max(HEX_SIM)
    print(f'{top + HEX_DICC:.0f} mA は、点灯中の最大と、消灯中にしか来ない LA の分を同時に数えた大きめの値。同時に起きる組（点灯中の読出し {HEX_SIM[0]} mA、実行中 {HEX_SIM[1]} mA）で数えると {sim:.0f} mA、故障の分を足して {sim + HEX_FAULT:.0f} mA。')
    print('最大値の単純和で、動的な消費は含まない。273 も HCT 級にした場合と受け渡しの検査は 2026-12-23_loader/check_lbuf.py。')
    print('ここまでは前の数え方（機能設計案の候補の IC 13 個）。いまの配線の IC 37 個で数えた値（2026-12-23_loader/check_power.py）は次の表で、こちらを使う。')
    print(f'| 組み合わせ | 数え方 | ローダの基板 | ＋16 進表示 | ＋表示の故障 | 仮の値 {cap} mA の残り |\n|---|---|---:|---:|---:|---:|')
    for name, hows in LOADER_NOW.items():
        for how, (b, h, f) in hows.items():
            print(f'| {name} | {how} | {b} | {h} | {f} | {cap - f} |')
            if f > cap and how.startswith('状態'): bad.append(f'ローダが仮の値を超える {name} {how}')   # 比べるのは状態ごとの最大（所有者決定 2026-12-25 17:30）。単純な和は参考
    hexadd = 107 + HEX_DICC                               # 16 進表示の上限（hex_view2/DESIGN.md 7 章、check_power.py と同じ 107）と入力の増分。前の数え方の HEX_VIEW（106）は変えない
    est = [(f'{n}{"" if lo == hi else "・" + w}', x + hexadd) for n, (lo, hi) in LOADER_EST.items() for w, x in (('下', lo), ('上', hi)) if w == '下' or lo != hi]
    est.append(('EEPROM の案（いまの配線の 37 個）', 261.653 + hexadd))
    up = lambda x: math.ceil(x - 1e-9)                    # 上限なので、足してから切り上げる（設計側の照合 2026-12-24 14:22）
    print(f'\n見積もりの値（回路の担当、2026-12-24。配線していない。判定には入れない）。単純な和なので参考。比べるのは状態ごとの最大で、loader_forms.py の表。故障は 1 つと数える（表示の故障 {HEX_FAULT} mA か、PD がぶつかり続ける故障（16 本が 1 本ずつ。二重故障は pd_two.py） {"・".join(f"{r} で {x:.1f} mA" for r, x in PD_CLASH.items())}）')
    print(f'| 見積もり | ＋16 進表示 | ＋表示の故障 | 仮の値 {cap} mA の残り |' + ''.join(f' ＋PD のぶつかり（{r}） | 仮の値 {cap} mA の残り |' for r in PD_CLASH) + '\n|---|---:|---:|---:|' + '---:|---:|'*len(PD_CLASH))
    for n, h in est: print(f'| {n} | {up(h)} | {up(h + HEX_FAULT)} | {cap - up(h + HEX_FAULT):+d} |' + ''.join(f' {up(h + x)} | {cap - up(h + x):+d} |' for x in PD_CLASH.values()))
    # 記憶の 2 案を 1 枚で並べる（二者 DR の材料）。pmem の側に置く保護の最終段の仮の割り当ては、EEPROM の案では足す IC が 0 個（2026-12-23_pmem_sdp/README.md の表）なので 0 と置く
    share, d = ALLOC['保護の最終段・保持・照合'], dict(est)
    print(f'\n記憶の 2 案を並べた表（mA。ローダ＋16 進表示。単純な和で、参考）\n| 記憶の案 | 故障なし | ＋表示の故障 | 仮の値 {cap} mA の残り | pmem の側の保護（仮の割り当て） | 両方の計（故障なし・＋表示の故障） |\n|---|---:|---:|---:|---:|---:|')
    sram = [h for n, h in est if n.startswith('SRAM')]
    for n, hs, x in (('SRAM の案（IC 43〜45 個）', sram, share), ('EEPROM の案、いまの配線（37 個）', [h for k, h in est if 'いまの配線' in k], 0),
                     ('同、印の条件（44 個）', [h for k, h in est if '44 個' in k], 0), ('同、印の条件と完了の記録（48 個）', [h for k, h in est if '48 個' in k], 0), ('同、合わない側の確かめと待機中の見張りも（52 個）', [h for k, h in est if '52 個' in k], 0),
                     ('同、条件と見張りを全部（復旧記録を除く小計 58〜60 個）', [h for k, h in est if '58〜60' in k], 0)):
        r = lambda f, plus=0: '〜'.join(dict.fromkeys(f'{up(h + f) + plus}' for h in hs))
        print(f'| {n} | {r(0)} | {r(HEX_FAULT)} | {"〜".join(dict.fromkeys(f"{cap - up(h + HEX_FAULT):+d}" for h in hs))} | {x} | {r(0, x)}・{r(HEX_FAULT, x)} |')
    print('EEPROM の案に待機中に止める形を足すと（52 個と 58〜60 個の行には watchx が入っている）、' + '、'.join(f'{k} で＋{x} mA' for k, x in IDLE_STOP.items()) + '。EEPROM の案で一時的な故障を止める回路と、復旧記録（D107・D109）を pmem の側に置く分は決まっておらず、表に入っていない。')
    print('EEPROM の案の残りは「足りる」という判定ではない。4060 の発振の段ほかと、PD がぶつかり続ける故障の電流が表に入っていないので、設計側の照合（2026-12-24 03:58）でも合格と扱わない。仮の値は維持。')

    print('\n## 8. スロット別の銅箔の降下（mV。母板 T5d の写し、5 V は左右とも J21 で受ける。VCC 側＋GND 側）')
    cases = (('now', '今'), ('frame', '仮の枠'), ('alloc', '仮の枠＋仮の割り当て'))
    res = {c: {ld: (slot_amps(c, ld), copper(slot_amps(c, ld))) for ld in ('J12', 'J13')} for c, _ in cases}
    card = {v: k for k, v in SLOT.items()}
    print('| コネクタ | ' + ' | '.join(f'{n} mA | mV' for _, n in cases) + ' |\n|---|' + '---:|'*6)
    for j in CU['L']['slots'] + CU['R']['slots']:
        ld = j if j in ('J12', 'J13') else 'J12'
        print(f'| {j} {card[j]} | ' + ' | '.join(f'{res[c][ld][0][j]*1e3:.0f} | {sum(res[c][ld][1][j]):.1f}' for c, _ in cases) + ' |')
    print('J12・J13 の行は、ローダ・操作部の分をそのコネクタ 1 つに片寄せしたとき。ほかの行は J12 に片寄せしたとき。')
    # J10 の手前のコイル L2 の後ろに残る降圧器のリップル: 電解 2 個の並列の直列抵抗 ÷ コイルのインピーダンス（悪い側: 440 kHz、−30 %、1 個 50 mΩ）
    left_pp = 55*(50/2*1e-3)/(6.2832*440e3*10e-6*.7)
    valley = 5130*(1 - power.TOL)                                    # 設定 5.130 V、誤差 −1.6 % のときの平均 mV（3 章と同じ置き方）
    print(f'\n設定 5.130 V・誤差 ±1.6 %・リップル 55 mVpp での谷の余り（mV）。コイル L2 の後ろに残るリップルは計算で {left_pp:.2f} mVpp。')
    print('| 場合 | J10 の銅箔（J12 / J13 に片寄せ） | 前の近似 | L2 の 20 mΩ の分 | J10 の余り: コイル無し | J10 の余り: コイル有り | コイル有りでリップルも全部数えると | 左の一番悪いコネクタ | 左の最遠（接点 10 / 20 mΩ） | 前の近似 | 左の余り（4.75 V まで） |')
    print('|---|---|---:|---:|---:|---:|---:|---|---|---|---:|')
    worst = {}
    for c, n in cases:
        amps = res[c]['J12'][0]; col = 0 if c == 'now' else 1
        l, r = sum(amps[s] for s in CU['L']['slots']), sum(amps[s] for s in CU['R']['slots'])
        j10 = [sum(res[c][ld][1]['J10']) for ld in ('J12', 'J13')]
        coil = L2_DCR*amps['J10']
        lw = max(CU['L']['slots'], key=lambda s: sum(res[c]['J12'][1][s]))
        lcu = sum(res[c]['J12'][1][lw])
        far = [l*(21*.35 + 2*k) + lcu for k in (10, 20)]
        rcore = sum(AMPS[x][col] for x in RIGHT)/1000
        m0, m1, m2 = valley - 27.5 - max(j10) - 5000, valley - left_pp/2 - max(j10) - coil - 5000, valley - 27.5 - max(j10) - coil - 5000
        mf = valley - 27.5 - far[1] - 4750
        worst[c] = (max(j10), max(j10) + coil, far[1])
        print(f'| {n} | {j10[0]:.2f} / {j10[1]:.2f} | {drops(l, r, 10, rcore)[0]:.2f} | {coil:.2f} | {m0:+.2f} | {m1:+.2f} | {m2:+.2f} | '
              f'{lw} {lcu:.1f} | {far[0]:.1f} / {far[1]:.1f} | {drops(l, r, 10, rcore)[1]:.1f} / {drops(l, r, 20, rcore)[1]:.1f} | {mf:+.1f} |')
        if min(m0, m1) < 0: bad.append(f'J10 の谷 {n}')
        if mf < 0: bad.append(f'左の最遠の谷 {n}')
    nv, ng = (sum(k.startswith('J10.') for k in CU['R'][x]) for x in ('VCC', 'GND'))
    ij = res['alloc']['J12'][0]['J10']
    print(f'入れていないもの: J10 の接点。電源の極は VCC {nv} 本・GND {ng} 本で、仮に 1 本 20 mΩ なら {ij*1e3:.0f} mA で {ij*20/nv + ij*20/ng:.1f} mV（型番は未定）。')
    print('\n設定電圧の幅（mV）。下 = max(5000 + J10 の降下, 4750 + 左の最遠) から、上 = 5250 から決まる設定の差。')
    print('| 場合 | リップル mVpp | コイル無し（J10 は銅箔だけ、リップルは J10 にも数える） | コイル有り（J10 は銅箔＋20 mΩ、J10 のリップルは上の計算値） |\n|---|---:|---:|---:|')
    for c, n in cases:
        cu, withcoil, far = worst[c]
        for pp in (30, 55):
            hi = (5250 - pp/2)/(1 + power.TOL)
            w0 = hi - max(5000 + cu + pp/2, 4750 + far + pp/2)/(1 - power.TOL)
            w1 = hi - max(5000 + withcoil + left_pp*pp/55/2, 4750 + far + pp/2)/(1 - power.TOL)
            print(f'| {n} | {pp} | {w0:+.1f} | {w1:+.1f} |')
            if min(w0, w1) < 0: bad.append(f'設定電圧の幅 {n} {pp} mVpp')

    print('\n## 9. 降圧器 PTN78020W の温度とリップル（資料の代表曲線から。試料の実測ではない）')
    print('| 場合 | 5 V の負荷 A | 損失 W（入力 15 V / 7 V の曲線） | 仮の効率 88 % の損失 W | 周囲温度の上限 ℃（15 V / 7 V） | 上昇の見積もり K | 周囲 40 / 50 ℃ で許せる熱抵抗 K/W | リップル mVpp（15 V / 7 V） |')
    print('|---|---:|---|---:|---|---:|---|---|')
    rows = [(n, sum(nodes(c).values())) for c, n in cases] + [('仮の枠＋動的の上限＋保護 200 mA（3 章の一番下）', sum(sides(1, 200, 4e5))), ('定格', BUCK_A)]
    for n, a in rows:
        (p15, r15, t15), (p7, r7, t7) = ptn(a), ptn(a, 7)
        e88 = BUCK_V*a*(1/EFF - 1)
        print(f'| {n} | {a:.3f} | {p15:.2f} / {p7:.2f} | {e88:.2f} | {t15:.0f} / {t7:.0f} | {THETA*p15:.0f} | '
              f'{(T_INSIDE - 40)/p15:.1f} / {(T_INSIDE - 50)/p15:.1f} | {r15:.1f} / {r7:.1f} |')
        if n != '定格':
            if p15 > e88: bad.append(f'降圧器の損失が仮の効率の見積もりを超える {n}')
            if r15 > 55: bad.append(f'リップルが仮定の 55 mVpp を超える {n}')
            if t15 < 50: bad.append(f'降圧器の周囲温度の上限が 50 ℃を下回る {n}')
    print(f'熱抵抗の見積もり {THETA} K/W と中の温度の上限の見積もり {T_INSIDE} ℃は、図 8・9 の 4 点（3〜6 A）を直線に当てたもの。'
          '12 V の入力は 15 V と 7 V の曲線の間にあるので、悪い側として 15 V の曲線で判定する。')

    print('\n## 10. J10 の銅箔の降下の内訳と、手を入れたときの比較（仮の枠＋仮の割り当て。mV）')
    R = CU['R']; rs = R['slots']
    def j10(amps):
        """(一番悪い極の VCC の内訳, 同 GND の内訳, 極の平均の VCC＋GND)。内訳は右の母板のコネクタの順。"""
        cur = [amps[k] for k in rs]; out = []; mean = 0
        for net in ('VCC', 'GND'):
            rows = [[r*c for r, c in zip(row, cur)] for k, row in R[net].items() if k.split('.')[0] == 'J10']
            out.append(max(rows, key=sum)); mean += sum(map(sum, rows))/len(rows)
        return out[0], out[1], mean
    base = slot_amps('alloc', 'J13'); v, g, mean = j10(base)
    print('| | ' + ' | '.join(rs) + ' | 計 |\n|---|' + '---:|'*(len(rs) + 1))
    print('| 電流 mA | ' + ' | '.join(f'{base[k]*1000:.0f}' for k in rs) + f' | {sum(base[k] for k in rs)*1000:.0f} |')
    for n, row in (('VCC 側（J10.72）', v), ('GND 側', g)): print(f'| {n} | ' + ' | '.join(f'{x:.2f}' for x in row) + f' | {sum(row):.2f} |')
    assert abs(sum(v) + sum(g) - sum(copper(base)['J10'])) < 1e-9
    splits = [(n.split('（')[0], h['単純な和'][1]) for n, h in LOADER_NOW.items()]   # 7 章のいまの値（16 進表示と入力の増分を含む単純な和）
    alone = [x if k == 'J10' else 0 for k, x in zip(rs, v)]
    hands = [('今の評価（J12・J13 の 500 mA を J13 に片寄せ）', *j10(base)),
             *((f'ローダ（{n}）{x} mA を J12、残り {cap - x} mA を J13', *j10(dict(base, J12=x/1000, J13=(cap - x)/1000))) for n, x in splits),
             ('500 mA を J12 に片寄せ', *j10(slot_amps('alloc', 'J12'))),
             ('J10 の VCC を別の幹線にして、ほかのコネクタと共通の分が無くなったとき（下限の目安。幹線の形は未定）', alone, g, None)]
    print('\n| 手 | 一番悪い極 mV | 極の平均 mV | 谷の余り mV（一番悪い極、コイル無し） |\n|---|---:|---:|---:|')
    for n, hv, hg, hm in hands:
        d = sum(hv) + sum(hg); mg = valley - 27.5 - d - 5000
        print(f'| {n} | {d:.2f} | {"—" if hm is None else f"{hm:.2f}"} | {mg:+.2f} |')
        if mg < 0: bad.append(f'J10 の谷 {n}')
    print(f'\n見積もりの値を J13 に片寄せしたとき（ほかは仮の枠＋仮の割り当てのまま。判定には入れない）\n| J13 の電流 mA | 5 V の合計 A | 降圧器 6 A の % | J10 の一番悪い極 mV | 谷の余り mV（コイル無し） | 降圧器の損失 W |\n|---|---:|---:|---:|---:|---:|')
    for n, x in [('仮の値', cap)] + [(f'{n}＋{w}', up(h + f)) for n, h in est for w, f in (('表示の故障', HEX_FAULT), *((f'PD のぶつかり（{r}）', x) for r, x in PD_CLASH.items())) if h + f > cap]:
        amps = dict(base, J13=x/1000); d = sum(copper(amps)['J10']); t = sum(amps.values())
        print(f'| {x}（{n}） | {t:.2f} | {t/6*100:.0f} | {d:.2f} | {valley - 27.5 - d - 5000:+.2f} | {ptn(t)[0]:.2f} |')
    print(f'極の平均は、カードの中で J10 の VCC 2 極（1・72 番）と GND 18 極がつながっているときにカードが見る値の目安（接点の抵抗が銅箔の差より大きく、電流が等分に近いとき）。'
          f'設定電圧を 1 mV 上げると谷の余りは {1 - power.TOL:.3f} mV 増える（幅は 8 章）。銅箔を 70 µm にすると面の抵抗は半分で、層間の分は変わらない（解き直していない）。')

    print('\n## 11. 保護の最終段・保持・照合（案 A、pmem と同じ板）の電流の当てはめ（型番は未定。mA）')
    icc = lambda d: json.loads((ROOT/f'hw/elec/{d}.json').read_text('utf-8'))['icc_mA']
    n_ic = (38, 40)                                        # 2026-12-23_pmem_sdp/README.md（main 83aa3f9）の表の「SRAM と同じ板」
    st = max(icc(d)['static_max'] for d in ('SN74HCT74', 'SN74HCT32', 'SN74HCT157', 'CD74HCT132', 'CD74HCT11'))
    dicc, sram = icc('SN74HCT157')['delta_max'], icc('AS6C6264')['max']
    als = 3*icc('SN74ALS374A')['outputs_disabled']['max'] + 3*icc('SN74ALS521')['max']
    lim = (ALLOC['保護の最終段・保持・照合'], hold - AMPS['pmem'][1] - HOLD_AUX)
    print(f'IC は {n_ic[0]}〜{n_ic[1]} 個（最終段 10〜11、8 bit の保持 3 と比較 3、受ける側の XOR 6 と切替 6、復旧記録 10、見張り 0〜1）。')
    print(f'- ALS で組むと、8 bit の保持 3 個（SN74ALS374A {icc("SN74ALS374A")["outputs_disabled"]["max"]} mA）と比較 3 個（SN74ALS521 {icc("SN74ALS521")["max"]} mA）だけで {als} mA。'
          f'仮の割り当て {lim[0]} mA を超えるので、TTL 入力の CMOS が前提になる。')
    print(f'- HCT 級なら静止時は {n_ic[1]} 個 × {st} mA = {n_ic[1]*st:.1f} mA 以下（照合済みの 5 型番の最大。ほかの型番も同じ級と置いた）。'
          f'TTL の H が来る入力 1 本ごとに {dicc} mA、復旧記録の SRAM が動いている間は {sram} mA（AS6C6264 と同じ型と置いた）が足される。')
    print(f'| TTL の H が来る入力 | 本数 | SRAM 待機 mA | SRAM 動作 mA |\n|---|---:|---:|---:|')
    for n, k in (('無し（ローダが HCT・AHCT で番地と語を出している書込みの間）', 0), ('番地 8 本＋語 16 本を 1 回ずつ受ける', 24),
                 ('同じ線を保持と比較の両方で受ける', 48)):
        x = n_ic[1]*st + k*dicc
        print(f'| {n} | {k} | {x:.1f} | {x + sram:.1f} |')
    for name, l in zip(('仮の割り当て', '保持（D134）で残る分'), lim):
        print(f'{name} {l:.0f} mA に入る本数: SRAM 待機 {int((l - n_ic[1]*st)//dicc)} 本、SRAM 動作 {int((l - n_ic[1]*st - sram)//dicc)} 本。')
    print(f'保持の残りは保持回路 {HOLD_AUX} mA（復旧記録用の SRAM。Codex 2026-12-24 15:51）を引いた後なので、比べるのは「SRAM 待機」の本数。')
    assert n_ic[1]*st + sram <= min(lim)                  # 書込みの間（TTL の H の入力なし）は、SRAM が動いていても入る

    print(f'\n外れ {len(bad)} 件'); [print('-', b) for b in bad]
    return bool(bad)


if __name__ == '__main__': sys.exit(main())
