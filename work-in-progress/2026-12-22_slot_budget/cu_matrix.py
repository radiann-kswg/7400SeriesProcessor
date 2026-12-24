"""母板の銅箔の「伝達抵抗の表」を作る（端末で 1 回だけ走らせる。py -3.14 と scipy、または torch）。
使い方: py -3.14 cu_matrix.py <cu_solve.py> <npz のフォルダー> <出力 json> L=<左の板の SHA-256 の頭> R=<右の…>
npz は 2026-12-22_main_route/cu_dump.py が母板の写しから書いた L_VCC.npz・L_GND.npz・R_VCC.npz・R_GND.npz（格子 0.2 mm）。
模型は cu_solve.py のもの（銅 35 µm、0.491 mΩ/□、層の間は 1 か所 0.9 mΩ）をそのまま使い、分解も 1 回だけ借りる。
表の行 = コネクタの電源の極 1 本、列 = 流す側のコネクタ。値はコネクタ j の電源の極に 1 A を等分に流したとき、その極に出る電圧（mΩ）。
<cu_solve.py> の代わりに gpu と書くと、同じ模型を cu_gpu.py（GPU の共役勾配）で解く。0.1 mm・0.05 mm の格子はこちら。
5 V は左右とも J21 で受ける。極ごとに持つので、何枚かに同時に流したときの降下は足し算で出る（コネクタの値は一番悪い極を取る）。"""
import json, runpy, sys
import numpy as np

solve, src, out = sys.argv[1:4]
ENT = {'VCC': 'J21.1,J21.3', 'GND': 'J21.2,J21.4'}
SLOTS = {'L': ['J1', 'J2', 'J3', 'J4', 'J5', 'J6', 'J11'], 'R': ['J7', 'J8', 'J9', 'J10', 'J12', 'J13']}
res = {'grid_mm': round(float(np.load(f'{src}/L_VCC.npz')['G']), 3), 'entrance': ENT, 'unit': 'mOhm', 'board_sha256': dict(a.split('=') for a in sys.argv[4:])}
for side, slots in SLOTS.items():
    res[side] = {'slots': slots}
    for net in ENT:
        if solve == 'gpu':
            import cu_gpu; g = cu_gpu.load(f'{src}/{side}_{net}.npz', ENT[net])
        else:
            sys.argv = [solve, f'{src}/{side}_{net}.npz', ENT[net]]; g = runpy.run_path(solve)
        lu, pos, refs, keep, n = (g[k] for k in ('lu', 'pos', 'refs', 'keep', 'n'))
        pads = {s: [i for i in refs[s] if keep[n + i]] for s in slots}
        assert all(pads.values()), f'{side} {net}: 格子の上で入口につながらないコネクタがある'
        b = np.zeros((len(g['free']), len(slots)))
        for q, s in enumerate(slots):
            b[pos[[n + i for i in pads[s]]], q] = 1/len(pads[s])
        x = lu.solve(b)
        rows = [(g['names'][i], x[pos[n + i]]*1e3) for s in slots for i in pads[s]]
        res[side][net] = {k: [round(float(v), 4) for v in row] for k, row in rows}
        print(f'{side} {net}: 極 {len(rows)} 本、自分に流したときの一番悪い極 '
              + '、'.join(f'{s} {max(r[q] for k, r in rows if k.split(".")[0] == s):.2f}' for q, s in enumerate(slots)))
# 極 1 本を 1 行に書く（差分を読めるように）
d = json.dumps
head = [f' {d(k)}: {d(v, ensure_ascii=False)}' for k, v in res.items() if k not in SLOTS]
body = [f' {d(s)}: {{\n  "slots": {d(res[s]["slots"])},\n' + ',\n'.join(
    f'  {d(net)}: {{\n' + ',\n'.join(f'   {d(k)}: {d(v)}' for k, v in res[s][net].items()) + '\n  }' for net in ENT) + '\n }' for s in SLOTS]
open(out, 'w', encoding='utf-8', newline='\n').write('{\n' + ',\n'.join(head + body) + '\n}\n')
