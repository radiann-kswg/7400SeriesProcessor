import json, sys
from run import run
d = json.load(open(sys.argv[1])); code = {tuple(k.split(":")): tuple(v) for k, v in d.items()}
r = {}
for f in (1, 2):                                        # 1: 0°・180° の前後 3°、2: それ以外
    for k, v in run(code, f).items(): r[k] = min(r.get(k, v), v)
w = sorted(r.items(), key=lambda t: t[1][0])
print(len(r), "対。最小の傾き", w[0][1][0]); [print("  ", k, v) for k, v in w[:8]]
for lo in (5, 8, 10, 12, 13): print(lo, "度未満:", sum(v[0] < lo for v in r.values()))
