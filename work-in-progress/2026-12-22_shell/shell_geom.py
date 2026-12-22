"""囲い（母板側の輪 ring とカード側の筒 skirt）の寸法と符号。座標はカード J1.1 が原点、x は奇数列、y は手前が正、mm。"""
P = 2.54
N = dict(alu8=40, mul=24, ram=28, acc=22, bsel=36, rsel=40, pc=26, clk=22, ctrl=40, pmem=76, reg8_574=20)
CARD_GAP = 11.05      # 板の間隔（Codex の公称値）
SOCK_H = 8.51         # ソケットの高さ
PIN_OUT = 8.38        # カードの下に出るピンの先まで（樹脂を含む）
SKIRT = 10.5          # 筒の深さ（カードの下面から）
RING_H = 8.5          # 輪の高さ（母板の上面から）
GAP, WALL = 0.5, 1.2
SOCK = (1.27, 1.27, -3.81)          # 端からの張出し, 手前 y, 奥 y
RIB_W, SLOT_W = 1.6, 2.6
END = 1.97                          # 筒の両端の内側（端の端子から）。ソケットの樹脂は端の端子から最大 1.67 出る。screwed.py と tilt.c で使う
M = 4                               # 端から何列に突起を置くか（片側）
SI = (SOCK[0]+GAP, SOCK[1]+GAP, SOCK[2]-GAP)            # 筒の内側
SO = (SI[0]+WALL, SI[1]+WALL, SI[2]-WALL)               # 筒の外側
RI = (SO[0]+GAP, SO[1]+GAP, SO[2]-GAP)                  # 輪の内側
RO = (RI[1]+WALL, RI[2]-WALL)                           # 輪の外側（手前 y, 奥 y）
H1X, H2X, HY = -8.89, 6.35, -1.27                       # 支柱（右は最後の列から）
LEAD = SKIRT - PIN_OUT                                  # 筒の縁がピンの先より出る量
def L(c): return P*(N[c]//2-1)
def ribs(c, code):
    """code[(c,'L')] = 端から見た位置の組。0..M-1 が右手側、M..2M-1 が左手側（端を背にして内側を見た向き）。
    左端: 内向きは +x、右手は手前(+y)。右端: 内向きは -x、右手は奥(-y)。戻り値は [(x, 'F'|'B')]。"""
    out = []
    for e in "LR":
        for k in code[(c, e)]:
            right = k < M; d = P*(k % M)
            if e == "L": out.append((d, "F" if right else "B"))
            else: out.append((L(c)-d, "B" if right else "F"))
    return out
EX_L, EX_R = 13.4, 10.85                                # 輪と座の端（左は J1.1 から、右は最後の列から）
LEAD = RING_H + SKIRT - (PIN_OUT + SOCK_H)               # 2.11。輪の上面で止まったときに、ピンが入口まで残す量
NOTCH = dict(reg8_574=(-2.8, 4.8))                      # io の C4 を避けて、輪の奥の壁を欠く範囲（x）
FORBID = {("reg8_574", "L"): {4, 5, 6}}                 # 欠いた所には突起を置けない（奥の 1〜3 列）
