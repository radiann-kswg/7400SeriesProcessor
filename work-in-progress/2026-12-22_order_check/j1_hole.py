"""J1 の穴の径ごとに、角ピンのヘッダが入るかを見る。python j1_hole.py [回数]

1. 1 本ずつの最悪: 仕上がりの最小の穴に、いちばん太い角ピンを、穴の位置のずれが縦横同時に出た形で入れる。
2. 2 列 × N 本を 1 つのヘッダとして: 穴の位置・径、ピンの太さ・並びを散らし、ヘッダを縦・横・回転に動かして全部入るかを数える。
角ピンの角は立っているものとする（面取りがあれば余りは増える）。単位は mm。
"""
import sys

import numpy as np
from scipy.optimize import linprog

HOLES = (1.00, 1.10, 1.20, 1.25, 1.30, 1.35)
LO, HI, POS = 0.08, 0.13, 0.075         # 仕上がり −0.08／+0.13、穴の位置 ±0.075（各軸）
PIN = 0.64
LAND = 1.70


def table():
    print("穴 | 最小の仕上がり | 0.64±0.05 の余り | 並びに残る量（各軸） | 許せる太さの上限 | 環の幅 | 環の最悪 | 片側の遊びの最大")
    for d in HOLES:
        r = (d - LO) / 2
        left = r - (PIN + .05) / 2 ** .5 - POS * 2 ** .5
        amax = 2 ** .5 * (r - POS * 2 ** .5)
        ring = (LAND - d) / 2
        worst = ring - HI / 2 - POS * 2 ** .5
        R, a = (d + HI) / 2, PIN - .05
        play = (R * R - a * a / 4) ** .5 - a / 2
        print(f"{d:.2f} | {d-LO:.2f} | {left:+.4f} | {left / 2 ** .5:+.4f} | {amax:.4f} | {ring:.3f} | {worst:+.3f} | {play:.3f}")


def slack(hx, hy, r, a):
    """ヘッダを (tx, ty, 回転) だけ動かしたとき、全部のピンの四隅が穴に残す余りの最小を、最大にする。"""
    n = len(hx[0])
    x0, y0 = hx[0], hy[0]               # 設計位置
    dx, dy = hx[1], hy[1]               # 穴 − ピン の位置の差
    k = np.arange(16) * np.pi / 8       # 円を、余りが小さく出る内接 32 角形で見る
    k = np.concatenate([k, k + np.pi / 16])
    A, b = [], []
    for sx in (-1, 1):
        for sy in (-1, 1):
            c, s = np.cos(k)[:, None], np.sin(k)[:, None]
            # (t + ω×p + 角 − d)・u + m ≤ r
            A.append(np.stack([np.broadcast_to(c, (32, n)), np.broadcast_to(s, (32, n)), -c * y0 + s * x0, np.ones((32, n))], -1).reshape(-1, 4))
            b.append((r * np.cos(np.pi / 32) - (sx * a / 2 - dx) * c - (sy * a / 2 - dy) * s).reshape(-1))
    q = linprog([0, 0, 0, -1], A_ub=np.concatenate(A), b_ub=np.concatenate(b), bounds=[(None, None)] * 4, method="highs")
    return -q.fun


def many(d, n, pin_tol, pitch_tol, trials, rng, normal):
    """trials 回のうち、全部のピンが入った割合と、余りの最小。"""
    x = np.repeat(np.arange(n) * 2.54, 2)
    x = x - x.mean()
    y = np.tile([-1.27, 1.27], n)
    out = []
    for _ in range(trials):
        def u(t, size=None):
            return np.clip(rng.normal(0, t / 3, size), -t, t) if normal else rng.uniform(-t, t, size)
        e = [u(POS, 2 * n) + u(pitch_tol, 2 * n) for _ in "xy"]
        fin = d + (np.clip(rng.normal(.025, .035), -LO, HI) if normal else rng.uniform(-LO, HI))    # 1 枚の穴は同じ径とみる
        r = np.full(2 * n, fin / 2)
        a = PIN + u(pin_tol)
        out.append(slack((x, e[0]), (y, e[1]), r, a))
    out = np.array(out)
    return (out >= 0).mean(), out.min()


if __name__ == "__main__":
    table()
    # 検算: ずれの無い 1 本は、手計算の余りと一致する
    z = np.zeros(2)
    got = slack((np.array([-1.27, 1.27]), z), (z, z), np.full(2, .56), .69)
    assert abs(got - (.56 - .69 / 2 ** .5)) < .004, got
    trials = int(sys.argv[1]) if len(sys.argv) > 1 else 300
    print(f"\n2 列 × N 本を散らした結果（各 {trials} 回、ピン ±0.05）。入った割合（余りの最小）")
    print("散らし方 | N | 並び | " + " | ".join(f"{d:.2f}" for d in HOLES))
    for normal in (False, True):
        for n in (10, 20):
            for pt in (.05, .10):
                rng = np.random.default_rng(1)
                res = [many(d, n, .05, pt, trials, rng, normal) for d in HOLES]
                print(("正規 3σ" if normal else "一様"), n, f"±{pt:.2f}", " | ".join(f"{p*100:.1f}% ({q:+.3f})" for p, q in res), sep=" | ")
