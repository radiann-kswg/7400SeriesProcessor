import itertools, random, subprocess, sys, json, math
from shell_geom import *
def feed(code, names=None):
    names = names or list(N)
    s = " ".join(map(str, (LEAD, END, *SI[1:], *SO, *RI, *RO, RIB_W, SLOT_W, H1X, H2X))) + f"\n{len(names)}\n"
    for c in names:
        r = ribs(c, code) if code else []
        s += f"{c} {N[c]} {len(r)} {NOTCH.get(c, (99, 99))[0]} {NOTCH.get(c, (99, 99))[1]} " + " ".join(f"{x:.2f} {1 if f=='F' else -1}" for x, f in r) + "\n"
    return s
def run(code, fine=1, only=None):
    m = sum(1 << list(N).index(c) for c in only) if only else 0xffffffff      # only: この札が関わる対だけ計算
    o = subprocess.run(["/tmp/tilt", str(fine), str(m)], input=feed(code), capture_output=True, text=True).stdout
    return {tuple(l.split()[:2]): [float(z) for z in l.split()[2:]] for l in o.splitlines()}
if __name__ == "__main__":
    for nm, code in (("鍵なし（輪と筒だけ）", None),):
        for fine in (0, 1):
            r = run(code, fine)
            w = sorted(r.items(), key=lambda t: t[1][0])
            print(nm, "fine", fine, "最小", w[0], " 0度の対:", [k for k, v in w if v[0] == 0])
            print("   5度未満", sum(v[0] < 5 for v in r.values()), "10度未満", sum(v[0] < 10 for v in r.values()), "全", len(r))
