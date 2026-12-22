"""kicad_pcb の小さな読み取り（標準ライブラリだけ）。"""
import re, math
TOK = re.compile(r'"((?:[^"\\]|\\.)*)"|([()])|([^\s()"]+)')

def parse(text):
    stack, cur = [], []
    for m in TOK.finditer(text):
        s, p, a = m.groups()
        if p == "(":
            stack.append(cur); cur = []
        elif p == ")":
            n = cur; cur = stack.pop(); cur.append(n)
        else:
            cur.append(s if s is not None else a)
    return cur[0]

def kids(n, name): return [x for x in n if isinstance(x, list) and x and x[0] == name]
def kid(n, name):
    k = kids(n, name); return k[0] if k else None

def rot(x, y, deg):
    a = math.radians(deg); c, s = math.cos(a), math.sin(a)
    return x * c + y * s, -x * s + y * c

def footprints(root):
    out = []
    for f in kids(root, "footprint"):
        at = [float(v) for v in kid(f, "at")[1:4] if not isinstance(v, list)]
        ang = at[2] if len(at) > 2 else 0.0
        ref = val = ""
        for p in kids(f, "property"):
            if p[1] == "Reference": ref = p[2]
            if p[1] == "Value": val = p[2]
        pads = []
        for p in kids(f, "pad"):
            pa = [float(v) for v in kid(p, "at")[1:]]
            dx, dy = rot(pa[0], pa[1], ang)
            net = kid(p, "net"); dr = kid(p, "drill")
            d = [v for v in dr[1:] if not isinstance(v, list)] if dr else []
            sz = kid(p, "size")
            pads.append(dict(num=p[1], type=p[2], shape=p[3], x=at[0] + dx, y=at[1] + dy,
                             net=(net[-1] if net else ""), drill=float(d[0]) if d and d[0] != "oval" else (float(d[1]) if d else 0),
                             w=float(sz[1]), h=float(sz[2])))
        cy = []
        for tag in ("fp_line", "fp_rect", "fp_poly", "fp_circle"):
            for g in kids(f, tag):
                ly = kid(g, "layer")
                if not ly or not ly[1].endswith("CrtYd"): continue
                if tag == "fp_poly":
                    pts = [(float(q[1]), float(q[2])) for q in kids(kid(g, "pts"), "xy")]
                elif tag == "fp_circle":
                    c, e = kid(g, "center"), kid(g, "end"); r = math.hypot(float(e[1]) - float(c[1]), float(e[2]) - float(c[2]))
                    pts = [(float(c[1]) - r, float(c[2]) - r), (float(c[1]) + r, float(c[2]) + r)]
                else:
                    s, e = kid(g, "start"), kid(g, "end"); pts = [(float(s[1]), float(s[2])), (float(e[1]), float(e[2]))]
                for x, y in pts:
                    dx, dy = rot(x, y, ang); cy.append((at[0] + dx, at[1] + dy))
        out.append(dict(ref=ref, val=val, lib=f[1], layer=kid(f, "layer")[1], x=at[0], y=at[1], ang=ang, pads=pads, crtyd=cy))
    return out

def edges(root):
    pts = []
    for tag in ("gr_line", "gr_rect", "gr_poly"):
        for g in kids(root, tag):
            if kid(g, "layer")[1] != "Edge.Cuts": continue
            if tag == "gr_poly": pts += [(float(q[1]), float(q[2])) for q in kids(kid(g, "pts"), "xy")]
            else:
                for k in ("start", "end"): pts.append((float(kid(g, k)[1]), float(kid(g, k)[2])))
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return min(xs), min(ys), max(xs), max(ys)

def load(path): return parse(open(path, encoding="utf-8").read())
