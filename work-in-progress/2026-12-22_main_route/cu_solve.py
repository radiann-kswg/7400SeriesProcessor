"""DC resistance of one net's copper, 2-layer grid model (py -3.14, scipy).
usage: cu_solve.py dump.npz ENTRANCE_PADS [REF=amps ...]
 ENTRANCE_PADS  comma list, e.g. J22.2 or J21.2,J21.4 (held at 0 V)
 1) resistance entrance -> each connector alone (all its pads tied together), and to its worst single pad
 2) with REF=amps: voltage at every connector when all loads flow at once (each load shared equally by its pads)
Model: 35 um copper 0.491 mOhm/sq, vias and through-hole pads 0.9 mOhm between the layers.
A cell counts as copper when its centre is copper, so necks near the cell size are uncertain."""
import sys
import numpy as np
import scipy.sparse as sp
import scipy.sparse.csgraph as csg
from scipy.sparse.linalg import splu

d = np.load(sys.argv[1])
C, V, names, cells = d["C"], d["V"], list(d["names"]), d["cells"]
ent = sys.argv[2].split(",")
loads = dict((a.split("=")[0], float(a.split("=")[1])) for a in sys.argv[3:])
GC = 1 / (1.72e-8 / 35e-6)
_, NY, NX = C.shape
idx = -np.ones(C.shape, np.int64)
idx[C] = np.arange(C.sum())
n = int(C.sum())
# every pad is one conductor: one extra node per pad joined to its cells
P = len(names)
I, J, W = [], [], []


def add(a, b, w):
    I.append(a); J.append(b); W.append(np.broadcast_to(w, a.shape).astype(float))


m = C[:, :, :-1] & C[:, :, 1:]; add(idx[:, :, :-1][m], idx[:, :, 1:][m], GC)
m = C[:, :-1] & C[:, 1:]; add(idx[:, :-1][m], idx[:, 1:][m], GC)
m = C[0] & C[1] & (V > 0); add(idx[0][m], idx[1][m], V[m])
k, li, r, c = cells.T
ok = C[li, r, c]
add(n + k[ok], idx[li[ok], r[ok], c[ok]], 1e5)
I, J, W = map(np.concatenate, (I, J, W))
N = n + P
A = sp.coo_matrix((np.r_[W, W], (np.r_[I, J], np.r_[J, I])), (N, N)).tocsr()
_, lab = csg.connected_components(A, False)
ep = [n + names.index(e) for e in ent]
keep = np.isin(lab, lab[ep])
keep[ep] = False
free = np.nonzero(keep)[0]
L = sp.diags(np.asarray(A.sum(1)).ravel()) - A
lu = splu(L[free][:, free].tocsc())
pos = -np.ones(N, np.int64); pos[free] = np.arange(len(free))
refs = {}
for i, nm in enumerate(names):
    refs.setdefault(nm.split(".")[0], []).append(i)
print(f"cells {n}, pads {P}, solved {len(free)}, entrance {ent}")
off = [names[i] for i in range(P) if not keep[n + i] and names[i] not in ent]
if off:
    print("  not reached on the grid:", " ".join(off))
for ref in sorted(refs, key=lambda s: int(s[1:])):
    ids = [i for i in refs[ref] if keep[n + i]]
    if not ids or ref == ent[0].split(".")[0]:
        continue
    B = np.zeros((len(free), len(ids)))
    for q, i in enumerate(ids):
        B[pos[n + i], q] = 1
    X = lu.solve(B)
    Z = X[pos[[n + i for i in ids]]]      # impedance matrix between the pads
    tied = 1 / np.linalg.solve(Z, np.ones(len(ids))).sum()
    w = int(np.argmax(np.diag(Z)))
    print(f"  {ref}: tied {tied*1e3:6.2f} mOhm ({len(ids)} pads), worst single pad {names[ids[w]]} {Z[w, w]*1e3:6.2f}")
if loads:
    b = np.zeros(len(free))
    for ref, a in loads.items():
        ids = [i for i in refs[ref] if keep[n + i]]
        for i in ids:
            b[pos[n + i]] += a / len(ids)
    x = lu.solve(b)
    print(f"  all loads {sum(loads.values()):.3f} A:", ", ".join(
        f"{ref} {max(x[pos[n+i]] for i in refs[ref] if keep[n+i])*1e3:.1f} mV" for ref in loads))
