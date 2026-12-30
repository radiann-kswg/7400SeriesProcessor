"""7400sCCP16 の io の換装案（74x414・74x416 を使う形）を、ポートの口から見た動きと、IC の数・電流で比べる。
python io_alt.py    外れがあれば AssertionError。論理は一次資料の論理図の読み。配線・実測・採用は含まない。
ポートの番号は未決。ここでは、いまの io を p＝8、優先順位つきの口を q＝C（8 の番号割りで交換カードが使わない所）に置いた。"""
import itertools, random, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'2026-12-23_ccp16_requirements'))
import isa16                                                    # 16 の命令のモデル。書き換えない

class P414:
    """74x414（Intel 8214 と同じ端子）。要求は /R0〜/R7（bit で 0＝要求あり）。/ELR＝L、ETLG＝INTE＝H に固定した形。"""
    def __init__(s, lv=0, sgs=0, int_n=1, off=0, held=0xFF): s.lv, s.sgs, s.int_n, s.off, s.held, s.r = lv, sgs, int_n, off, held, 0xFF; s.settle()
    def settle(s):
        if not s.int_n: s.off = 1                               # /INT が L の間、受付を閉じる FF を立て続ける
        if not s.off: s.held = s.r                              # 閉じていない間、要求の保持は素通し
    def top(s): return next((i for i in range(7, -1, -1) if not s.held >> i & 1), None)
    def a_n(s): return 7 if s.top() is None else 7 & ~s.top()     # 要求なしは H・H・H（番号 0 と同じ）
    def req(s, r): s.r = r; s.settle()
    def clk_up(s):                                              # /CLK の立上り
        t = s.top(); s.int_n = 0 if t is not None and (t > s.lv or s.sgs) and not s.off else 1; s.settle()
    def ecs(s, nib): s.lv, s.sgs, s.off = 7 & ~nib, nib >> 3 & 1, 0; s.settle()   # /B2〜/B0 は反転した番号、/SGS＝H で比較を外す

def p416(cs_n, dien_n, di, db):
    """74x416（Intel 8216）。返り値は（DB へ出す値、DO へ出す値）。None は放している。"""
    return (None, None) if cs_n else (di, None) if not dien_n else (None, db)
def p244(cs_n, dien_n, di, db):
    """代わりの 74x244 1 個。半分は /DIEN で開けて DI→DB、もう半分は開けたままで DB→DO。"""
    return (di if not dien_n else None), db

class Board:
    """換装の形。口 0 が p で 8 と同じ（244 でスイッチ、574 で出力）。口 1 が q で優先順位つき。/CS＝L、/DIEN＝/CLK＝読出しの合図、/ECS＝書込みの合図。"""
    def __init__(s, buf=p416, **k): s.u, s.buf, s.sw, s.q = P414(**k), buf, 0, 0
    def cycle(s, kind, port, bus=None, mid=None):
        """1 位相。kind は IN か OUT、bus は OUT で rsel が出す値。mid は位相の途中で変わる要求。返り値は CPU が取り込む下位 8 bit。"""
        rd0, rd1 = kind == 'IN' and port == 0, kind == 'IN' and port == 1; drv = []
        if mid is not None: s.u.req(mid)
        if kind == 'OUT': drv.append(('rsel', bus, 255))
        if rd0: drv.append(('244', s.sw, 255))
        db, do = s.buf(0, not rd1, (s.u.int_n << 3) | s.u.a_n(), (bus or 0) & 15)
        if db is not None: drv.append(('416', db, 15))
        assert sum(m & 15 > 0 for *_, m in drv) <= 1, (kind, port, drv)                        # 値を出すものは 1 つだけ（16-A36）
        r = 255                                                                                # 出す所の無い線はプルアップで 1
        for _, val, m in drv: r = r & ~m | val & m
        if kind == 'OUT' and port == 0: s.q = r                                                # q3 の真ん中の縁
        if kind == 'OUT' and port == 1: s.u.ecs(do)                                            # 同じ縁。DO は q3 の終わりまで変わらない
        if rd1: s.u.clk_up()                                                                   # q3 の終わり。値は取り込んだ後
        return r

def want(r, lv, sgs):
    on = [i for i in range(8) if not r >> i & 1 and (sgs or i > lv)]; allon = [i for i in range(8) if not r >> i & 1]
    return max(allon) if on else None                                                          # 選ばれるのは全要求の最大。受付レベルを越えたときだけ印が出る
def arm(b, lv, sgs): b.cycle('IN', 1); b.cycle('IN', 1); b.cycle('OUT', 1, (sgs << 3) | (7 & ~lv))
def look(b, **k): v = b.cycle('IN', 1, **k); return None if v >> 3 & 1 else 7 & ~v

def behave():
    n = 0
    for buf in (p416, p244):
        for r, lv, sgs in itertools.product(range(256), range(8), (0, 1)):
            b = Board(buf); b.u.req(0xFF); arm(b, lv, sgs); b.u.req(r); w = want(r, lv, sgs)
            assert look(b) is None and look(b) == w, (r, lv, sgs)                              # 1 回目で見本を取り、2 回目で読む
            assert look(b) is None and look(b) is None                                         # 書き直すまで、同じ要求は二度出ない
            arm(b, lv, sgs); assert look(b) is None and look(b) == w; n += 1
    print(f'要求 256 通り × 受付レベル 8 × 比較の有無 2 を、416 と代わりの 244 で {n:,} 組。答えは全部一致し、値を出すものはどの位相でも 1 つだけ')
    n = 0
    for r, r2 in itertools.product(range(255), range(256)):                                    # 印が出た後に要求が変わっても、読む番号は変わらない
        b = Board(); arm(b, 0, 1); b.u.req(r); look(b); assert look(b, mid=r2) == want(r, 0, 1); n += 1
    print(f'見本を取った後に要求が変わる {n:,} 組でも、番号は見本のときのまま')
    n = 0
    for lv, sgs, i, off, held in itertools.product(range(8), (0, 1), (0, 1), (0, 1), range(256)):  # 電源を入れた直後の、どの状態からでも
        b = Board(lv=lv, sgs=sgs, int_n=i, off=off, held=held); b.u.req(0b11011111); arm(b, 3, 0); assert look(b) is None and look(b) == 5; n += 1
    print(f'電源を入れた直後の内部の状態 {n:,} 通りの全部で、「IN・IN・OUT」の後は同じ動き')
    rnd = random.Random(414)
    for _ in range(20000):                                                                     # 口 p は 8 の io と同じ。q の値にも触らない
        b = Board(); b.u.req(rnd.randrange(256)); arm(b, 2, 0); keep = (b.u.lv, b.u.sgs, b.u.off, b.u.int_n); b.sw, v = rnd.randrange(256), rnd.randrange(256)
        assert b.cycle('IN', 0) == b.sw; b.cycle('OUT', 0, v); assert b.q == v and (b.u.lv, b.u.sgs, b.u.off, b.u.int_n) == keep
    print('口 p の IN・OUT 2 万組は、いまの io と同じ値。q の状態は変わらない')

class Ports(dict):
    """isa16 の CPU から見たポート。8 が p、C が q。"""
    def __init__(s, b): s.b = b
    def get(s, n, d=0): return s.b.cycle('IN', {8: 0, 12: 1}[n])
    def __setitem__(s, n, v): s.b.cycle('OUT', {8: 0, 12: 1}[n], v)
POLL = """IN R1,C ; IN R1,C ; MOV R2,#15 ; OUT R2,C
LOOP: ; IN R1,C ; TST R1,#8 ; JNZ LOOP
NOT R1,R1 ; AND R1,#7 ; OUT R2,C ; OUT R1,8 ; HLT"""
def program():
    code = isa16.asm(POLL)[0]; n = set()
    for r in range(255):                                                                       # 要求が 1 本以上ある 255 通り
        b = Board(); c = isa16.CPU(code); c.ports = Ports(b); b.u.req(r); c.run(); assert b.q == want(r, 0, 1), r; n.add(c.n)
    print(f'16 の命令のモデルで {len(code)} 語のプログラムを走らせ、要求 255 通りの全部で、いちばん上の番号が出力の口に出た（{min(n)}〜{max(n)} 位相）')

# ---- IC の数と電流（mA、資料の最大）。いまの io は 8 の DESIGN 5.2 節の内わけ 146（IC・点灯・引上げ）
IO8 = 146; ICC = {'138（F）': 20, '138（ALS）': 10, '244': 27, '414': 130, '416': 130}; PULL = 5.25/(4.7*.95)
def table():
    dec = ICC['138（F）'] + ICC['138（ALS）']
    rows = {'0 いまの形（標準）': (4, IO8, '8 bit の入力と出力'),
            '1 標準に 414・416 を足す': (6, IO8 + 260 + 4*PULL, '0 の全部 ＋ 優先順位つきの入力 8 本'),
            '2 414・416 だけの別カード': (4, dec + 260 + 4*PULL, '優先順位つきの入力 8 本だけ'),
            '3 244 を 416 ×2 に替える': (5, IO8 - ICC['244'] + 260, '0 と同じ')}
    print('\n形 | IC | 電流の最大 mA | 働き'); [print(f'{k} | {n} | {i:.0f} | {w}') for k, (n, i, w) in rows.items()]
    print(f'16 の 5 V の見積もり 5,326〜5,846 mA に対し、形 1 で増える {rows["1 標準に 414・416 を足す"][1] - IO8:.0f} mA は {(rows["1 標準に 414・416 を足す"][1]-IO8)/5846*100:.1f}〜{(rows["1 標準に 414・416 を足す"][1]-IO8)/5326*100:.1f} %')
    # 結果の線 1 本の枠。drive16.py の合計 7.0 mA・380 uA のうち、入出力の分は 0.4・40。rsel の保証は 8 mA・400 uA
    L, H = 7.0 - .4, 380 - 40; leak = 100 + 20 + 1                                             # 416 の DB、放した 244、574 の入力
    up = lambda k: ((5.25 - .4)/(k*.95), (4.75 - 2.4)/(k*1.05)*1000)                           # 引上げが L で足す電流、H で助ける電流
    print(f'結果の線の H 側: プルアップ無しは {H + leak} uA で、保証の 400 uA を超える'); assert H + leak > 400
    l, h = up(10); l_all = L + .25 + .02 + .001 + l; h_all = H + max(0, leak - h); print(f'10 kΩ をカードに置くと、L {l_all:.2f} mA（≤ 8）・H {h_all:.0f} uA（≤ 400）'); assert l_all <= 8 and h_all <= 400
    for n, w, th in (('414', 130, 100), ('416', 130, 75)): print(f'{n} の発熱: 最大 {w*5.25/1000:.2f} W、周りより最大 {w*5.25/1000*th:.0f} ℃ 高い（熱抵抗 {th} K/W）')
if __name__ == '__main__': behave(); program(); table()
