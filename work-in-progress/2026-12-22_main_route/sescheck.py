"""Specctra の DSN と Freerouting の SES から、ネットごとの未接続を数える（KiCad を使わない粗い照合）。"""
import re, sys, math, collections
def sexp(s):
    toks = re.findall(r'"[^"]*"|\(|\)|[^\s()]+', s); st = [[]]
    for t in toks:
        if t == '(': st.append([])
        elif t == ')': x = st.pop(); st[-1].append(x)
        else: st[-1].append(t.strip('"'))
    return st[0][0]
def find(node, key):
    return [c for c in node if isinstance(c, list) and c and c[0] == key]
def run(dsn_path, ses_path):
    D = sexp(open(dsn_path, encoding='utf-8').read()); S = sexp(open(ses_path, encoding='utf-8').read())
    lib = find(D, 'library')[0]; images = {}
    for im in find(lib, 'image'):
        pins = {}
        for p in find(im, 'pin'):
            rest = [x for x in p[2:] if not isinstance(x, list)]
            pid, px, py = rest[0], float(rest[1]), float(rest[2]); pins[pid] = (px, py)
        images[im[1]] = pins
    pos = {}
    for comp in find(find(D, 'placement')[0], 'component'):
        for pl in find(comp, 'place'):
            ref, x, y, side, rot = pl[1], float(pl[2]), float(pl[3]), pl[4], float(pl[5])
            a = math.radians(rot)
            for pid, (px, py) in images[comp[1]].items():
                if side == 'back': px = -px
                pos[f'{ref}-{pid}'] = (x + px * math.cos(a) - py * math.sin(a), y + px * math.sin(a) + py * math.cos(a))
    nets = {}
    for n in find(find(D, 'network')[0], 'net'):
        ps = find(n, 'pins'); nets[n[1]] = ps[0][1:] if ps else []
    no = find(find(S, 'routes')[0], 'network_out')[0]
    res = {}; tot_open = 0; detail = []
    for n in find(no, 'net'):
        name = n[1]; pins = nets.get(name, [])
        par = {}
        def f(a):
            par.setdefault(a, a)
            while par[a] != a: par[a] = par[par[a]]; a = par[a]
            return a
        def u(a, b): par[f(a)] = f(b)
        segs = []; vias = []
        for i, w in enumerate(find(n, 'wire')):
            p = find(w, 'path')[0]; layer = p[1]; wd = float(p[2]) / 10; c = [float(v) / 10 for v in p[3:]]
            pts = list(zip(c[0::2], c[1::2]))
            for k in range(len(pts) - 1):
                segs.append((f'w{i}', layer, pts[k], pts[k + 1], wd))
        for j, v in enumerate(find(n, 'via')):
            vias.append((f'v{j}', float(v[2]) / 10, float(v[3]) / 10))
        def dps(p, a, b):
            ax, ay = a; bx, by = b; px, py = p; dx, dy = bx - ax, by - ay; L = dx * dx + dy * dy
            t = 0 if L == 0 else max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / L))
            return math.hypot(px - ax - t * dx, py - ay - t * dy)
        for sid, layer, a, b, wd in segs:
            for pn in pins:
                if pn in pos and (dps(pos[pn], a, b) <= 900): u(sid, pn)
            for vid, vx, vy in vias:
                if dps((vx, vy), a, b) <= 350: u(sid, vid)
        for i in range(len(segs)):
            for j in range(i + 1, len(segs)):
                s1, s2 = segs[i], segs[j]
                if s1[1] != s2[1] or f(s1[0]) == f(s2[0]): continue
                tol = (s1[4] + s2[4]) / 2
                if min(dps(s1[2], s2[2], s2[3]), dps(s1[3], s2[2], s2[3]), dps(s2[2], s1[2], s1[3]), dps(s2[3], s1[2], s1[3])) <= tol:
                    u(s1[0], s2[0])
        groups = {f(p) for p in pins}
        res[name] = len(groups) - 1 if pins else 0
    routed_names = set(res)
    for name, pins in nets.items():
        if name not in routed_names and len(pins) > 1: res[name] = len(pins) - 1
    opens = {k: v for k, v in res.items() if v > 0}
    nconn = sum(max(0, len(p) - 1) for p in nets.values())
    nv = sum(len(find(n, 'via')) for n in find(no, 'net'))
    print(f'{dsn_path}: ネット {len(nets)}、接続 {nconn}、未接続 {sum(opens.values())}（{len(opens)} ネット）、ビア {nv}')
    for k, v in sorted(opens.items(), key=lambda x: -x[1])[:15]: print('   ', k, v)
for s in sys.argv[1:]:
    run(f'{s}.dsn', f'{s}.ses')
