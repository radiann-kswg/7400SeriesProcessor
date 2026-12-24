"""許可の線（WOE_n・MOE_n・LOE_n・UOE_n）の L 固着に、LBUF_n の L 固着を重ねた場合（故障 2 つの探り。種 7）。

    python -B probe_pair.py        （このフォルダで。約 1 分半）

書いていない 200 ms の PD のぶつかりと、そのあとの 1 語を見る。「実行中」は、READ の位置で実行を始めてから固着を入れる
（2026-12-24 15 時半に直した。前の版は WRITE の位置のまま RUN のスイッチを入れていて、実行が始まっていなかった）。check_loader.py の模型をそのまま使い、合否は付けない（終了コードは常に 0）。
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_loader import Sim, OLD, WI

def tally(s):
    """PD のぶつかり: 合計がいちばん長い線の ms、続いた長さの最長 ms、合計 1 ms 以上の PD の本数。続いているぶつかりも数える。"""
    tot, dur = dict(s.clash), dict(s.fight)
    for n, t in s.bump.items(): tot[n] = tot.get(n, 0) + s.t - t; dur[n] = max(dur.get(n, 0), s.t - t)
    pd = {n: v for n, v in tot.items() if n.startswith("PD")}
    return max([0, *pd.values()]) / 1e6, max([0, *(v for n, v in dur.items() if n.startswith("PD"))]) / 1e6, sum(v >= 1_000_000 for v in pd.values())

def clear(s):
    s.fight.clear(); s.clash.clear()
    for n in s.bump: s.bump[n] = s.t

for first in ("WOE_n", "MOE_n", "LOE_n", "UOE_n", None):
    for second in (None, "LBUF_n"):
        if first is None and second is None: continue
        for mode in ("書込みの位置", "実行中"):
            s = Sim(7, lambda a: OLD); s.load(0x35, 0xA55A); s.switch(write=mode != "実行中")   # 実行は READ の位置でしか始まらない
            if mode == "実行中": s.switch(run=1); assert s.v["RUN_SW"] and s.run, "実行が始まっていない"
            for n in (first, second):
                if n: s.fault(n, 0)
            s.go(20_000_000); clear(s)
            s.go(200_000_000); idle = tally(s)
            out = f"{first or '-'}=0 と {second or '-'}=0、{mode}: 何もしない 200 ms で PD のぶつかり 合計の最長 {idle[0]:.1f} ms・続いた最長 {idle[1]:.1f} ms・1 ms 以上 {idle[2]} 本、ERR {s.v['ERR']}"
            if mode == "書込みの位置":
                clear(s); la, ld = s.num("LA", 8), s.num("LD", 16)
                s.set_keys({WI}); s.go(165_000_000); s.set_keys(set()); s.go(20_000_000); w = tally(s)
                want = {a: OLD for a in range(256)}; want[0] = 0xF800 | la; want[la] = ld
                got = {a: s.word(a) for a in range(256)}
                k = "正しく書けた" if got == want else "何も書かない" if all(v == OLD for v in got.values()) else ("語は書けた" if got[la] == ld else "語が違う") + ("、00 は HLT" if got[0] >> 11 == 31 else "、00 が HLT でない")
                out += f" ｜ 1 語: {k}、ERR {s.v['ERR']}、LOCK {s.v['LOCK']}、ぶつかり 合計の最長 {w[0]:.1f} ms・続いた最長 {w[1]:.1f} ms・1 ms 以上 {w[2]} 本"
            print(out, flush=True)
