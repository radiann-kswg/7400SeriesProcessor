"""端ごとの符号（8 か所から 2 個、22 の端で全部違う）を選び、差し違えに要る傾きの最小を大きくする。使い方: search.py 秒 種 出力.json"""
import itertools, random, sys, json, time
from run import run
from shell_geom import N, M, FORBID
T = float(sys.argv[1]); random.seed(int(sys.argv[2])); out = sys.argv[3]
ends = [(c, e) for c in N for e in "LR"]
pool = list(itertools.combinations(range(2*M), 2))
ok = lambda e, p: not FORBID.get(e, set()) & set(p)
def score(r):
    v = sorted(x[0] for x in r.values())
    return (round(v[0], 2), round(sum(min(x, 15) for x in v[:20]), 1))
cur = {tuple(k.split(":")): tuple(v) for k, v in json.load(open("code.json")).items()}
bad = [e for e in ends if not ok(e, cur[e])]
for e in bad:
    free = [p for p in pool if p not in cur.values() and ok(e, p)]; cur[e] = random.choice(free)
r = run(cur, 0); s = score(r); t0 = time.time(); n = 0; print("初め", s, flush=True)
while time.time() - t0 < T:
    new = dict(cur); w = min(r.items(), key=lambda k: k[1][0])[0]
    e = random.choice([(c, x) for c in w for x in "LR"]) if random.random() < .75 else random.choice(ends)
    p = random.choice(pool); o = [k for k in ends if new[k] == p]; ch = {e[0]}
    if o: new[o[0]] = new[e]; ch.add(o[0][0])
    new[e] = p
    if not all(ok(k, new[k]) for k in ends): continue
    r2 = {**r, **run(new, 0, ch)}; s2 = score(r2); n += 1
    if s2 >= s: cur, r, s = new, r2, s2
print("試行", n, "最小の傾き", s)
json.dump({f"{c}:{e}": v for (c, e), v in cur.items()}, open(out, "w"))
for k, v in sorted(r.items(), key=lambda t: t[1][0])[:6]: print("  ", k, v)
