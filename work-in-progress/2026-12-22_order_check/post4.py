"""板 2 枚を支柱でつなぐとき、全部のねじが同時に通るかを見る。python post4.py [回数]

io の H5〜H8 と reg8_574 の H1〜H4（38.10 × 22.99 mm）が対象。2 枚とも第 1 回の基板なので、後の版の穴では取り戻せない。
1. 最悪: 穴の位置のずれ（各板・各軸 ±0.075）の端の組み合わせ 256 通りで、上の板を縦・横・回転に動かしたときに残る、いちばん大きい中心のずれ。
2. 支柱 1 本ごとに使える量から、両端のねじの芯のずれと、支柱の傾きに残る量を出す。
3. 測って選ぶとき: 芯のずれの合格の線と測りの誤差を引いて、傾きに残る量を出す。
4. 座: 穴を広げたとき、ねじの頭と支柱の端面が板に当たる幅の最小を出す。
5. 散らした計算: 一様に散らし、4 本とも通る割合を数える。
寸法は mm。ねじの外径 2.98、穴の仕上がり −0.08。傾きは、板の外側の面どうし（11.0 + 1.6 × 2）で見る（多めの側）。
"""
import itertools
import sys

import numpy as np
from scipy.optimize import linprog

XY = np.array([(0, 0), (38.10, 0), (0, 22.99), (38.10, 22.99)]) - (19.05, 11.495)
POS, SCREW, LO = .075, 2.98, .08
THIN = 2.87                             # ねじの外径の細い側（M3 6g）。座の計算だけに使う
SPAN = 11.0 + 1.6 * 2
OFF = .12                               # 両端のねじの芯のずれの上限（測りの誤差を含む暫定値）
K = np.linspace(0, 2 * np.pi, 64, endpoint=False)
U = np.stack([np.cos(K), np.sin(K)], 1)


def play(a, b):
    return (a - LO - SCREW) / 2 + (b - LO - SCREW) / 2


def best(v, xy=XY):
    """v（各穴の中心のずれ）を、板の縦・横・回転で小さくしたときの、いちばん大きいずれ。円は外接 64 角形なので最大 0.12 % 小さく出る。"""
    n = len(xy)
    A = np.concatenate([np.column_stack([U, U @ np.array([-y, x]), -np.ones(len(U))]) for x, y in xy])
    b = np.concatenate([-(U @ v[i]) for i in range(n)])
    q = linprog([0, 0, 0, 1], A_ub=A, b_ub=b, bounds=[(None, None)] * 4, method="highs")
    return q.fun


def disc(rng, r, n):
    a, m = rng.uniform(0, 2 * np.pi, n), r * np.sqrt(rng.random(n))
    return np.stack([m * np.cos(a), m * np.sin(a)], 1)


if __name__ == "__main__":
    s2 = 2 ** .5
    c = np.array(list(itertools.product((-1, 1), repeat=2))) * 2 * POS
    four = max(best(np.array(t)) for t in itertools.product(c, repeat=4))
    two = max(best(np.array(t), XY[2:]) for t in itertools.product(c, repeat=2))
    print(f"穴の位置だけの最悪: 動かさない {2*POS*s2:.4f}、動かして合わせた 4 本 {four:.4f}、奥の 2 本だけ {two:.4f}")
    assert four <= 2 * POS * s2 + 1e-6 and best(np.tile([.1, .05], (4, 1))) < 1e-6      # そろったずれは打ち消せる
    print("上の板 | 下の板 | 使える量 | 4 本: 芯と傾きに残る | 芯 0.12 のあと傾きに残る | 許せる傾き")
    for a, b in ((3.2, 3.2), (3.4, 3.4), (3.4, 3.6), (3.4, 3.8)):
        left = play(a, b) - 2 * POS * s2
        print(f"{a} | {b} | {play(a,b):.3f} | {left:+.4f} | {left-OFF:+.4f} | {np.degrees(np.arctan(max(0,left-OFF)/SPAN)):.2f}°")
    print("測る道具の誤差 | 合格の線 | 結果の誤差 | 3.4/3.4 で傾きに残る | 3.4/3.6 で傾きに残る")
    for e, line in ((.02, .07), (.004, .07), (.004, .11)):
        err = 2 * e / np.cos(np.pi / 6)
        t = [play(3.4, b) - 2 * POS * s2 - line - err for b in (3.4, 3.6)]
        print(f"±{e} | {line} | {err:.3f} | " + " | ".join(f"{v:+.3f}（{np.degrees(np.arctan(max(0, v)/SPAN)):.2f}°）" for v in t))
    print("穴 | ねじの中心から穴の縁までの最大 | 頭（直径 5.3 と仮定）の当たる幅 | 六角（二面幅 5.5）の当たる幅")
    for d in (3.2, 3.4, 3.6, 3.8):
        far = (d + LO) / 2 + (d + LO - THIN) / 2
        print(f"{d} | {far:.3f} | {5.3/2-far:.3f} | {5.5/2-far:.3f}")
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 2000
    print(f"散らした計算（{n} 回）: 4 本とも通る割合。芯のずれは半径 0.12、傾きは上限までの円の中に一様")
    for lim in (0, .25, .5, 1.0):
        rng = np.random.default_rng(1)
        r = np.array([best(rng.uniform(-POS, POS, (4, 2)) + rng.uniform(-POS, POS, (4, 2)) + disc(rng, OFF, 4)
                           + disc(rng, SPAN * np.tan(np.radians(lim)), 4)) for _ in range(n)])
        print(f"傾き {lim}° まで | " + " | ".join(f"{a}/{b}: {(r <= play(a, b)).mean()*100:.1f}%" for a, b in ((3.2, 3.2), (3.4, 3.4), (3.4, 3.6))) + f" | 最大 {r.max():.3f}")
