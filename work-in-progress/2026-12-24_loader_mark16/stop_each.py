"""個別の許可 5 本も LOCK_n で止める形を、74x32 の 2 個と 3 個への分け方で組んで動かす（机上の模型。審査前、採用していない）。

    python3 -B stop_each.py [2 | 3]     正常な操作、足した線の固着、U25 の全出力 L との重なり（形 1 つに4 コアで約 10 分）
    python3 -B stop_each.py block [2 | 3]   同じことを、許可の線のどれかが L の間は WI を受けない配線で

block は IC を足さない。NOTIDLE = NOR(ALLH, ALLH)（N13 の空き）、WIG_n = WI_n OR NOTIDLE（足した 74x32 の空き）を、U22 の 3 番（LOCK の時計）へ WI_n の代わりに入れる。

12/28 の集計で「個別の停止込み」を数えるための確かめ（所有者 2026-12-25 17:31）。もとの仮置きは設計側（Codex）の branch_off.py（157eb37）。
分け方は ../2026-12-22_slot_budget/pd_two.py 許可 の、電流が一番小さいもの。監視の IC（U39）は、足した OR の手前の線を見たまま。電流はここでは数えない。
"""
import sys
from multiprocessing import Pool
import mark16 as K
from pd_drivers import Who

BLOCK = "block" in sys.argv
BASE = "watchx+mark16+rec+x"
TO = {"WOE_n": (("U19", 1), ("U20", 1)), "MOE1_n": (("U33", 1),), "MOE2_n": (("N1", 1),), "MOE_n": (("U34", 1),), "UOE_n": (("U31", 19), ("U32", 19))}
WAYS = {"2": (("MOE1_n", "UOE_n"), ("WOE_n", "MOE2_n", "MOE_n")), "3": (("MOE1_n", "MOE_n"), ("UOE_n",), ("WOE_n", "MOE2_n"))}
GATES = ((1, 2, 3), (4, 5, 6), (9, 10, 8), (12, 13, 11))


def wire(way):
    def more(part):
        assert part["U22"]["pins"]["6"] == "LOCK_n"; new = []
        for i, group in enumerate(WAYS[way]):
            pins = {f"p{p}": "GND" for a, b, _ in GATES for p in (a, b)}
            for line, (a, b, y) in zip(group, GATES):
                pins |= {f"p{a}": line, f"p{b}": "LOCK_n", f"p{y}": f"S_{line}"}
                for ref, k in TO[line]: assert part[ref]["pins"][str(k)] == line; part[ref]["pins"][str(k)] = f"S_{line}"
            new.append((f"S{i + 1}", "74x32", 14, pins))
        if BLOCK:
            n13, last, u22 = part["N13"]["pins"], new[-1][3], part["U22"]["pins"]
            assert (n13["8"], n13["9"], n13["10"], last["p12"], last["p13"], u22["3"]) == ("GND", "GND", "NC", "GND", "GND", "WI_n")
            n13 |= {"8": "ALLH", "9": "ALLH", "10": "NOTIDLE"}; last |= dict(p12="WI_n", p13="NOTIDLE", p11="WIG_n"); u22["3"] = "WIG_n"
        return new
    return more


def set_form(way): return SET(BASE, wire(way))


def idle(job):
    """待機中に共通の許可の L 固着と nets の L 固着。200 ms のぶつかりと、続けて WI を押した 200 ms のぶつかり、書込み、印。"""
    way, nets = job; set_form(way); s = Who(7, lambda a: 0x2F00); s.load(0x35, 0xA55A); s.switch(write=True); s.take(); w0 = s.we_seen
    for n in ("BUF_SAFE_n", *nets): s.fault(n, 0)
    s.go(200_000_000); was = s.take(); s.set_keys({K.WI}); s.go(165_000_000); s.set_keys(set()); s.go(35_000_000)
    return was, s.take(), s.we_seen - w0, s.v["ERR"]


def stuck(job):
    way, net, x, seed = job; set_form(way); _, kind, right, _ = K.half((0xF935, "別の語", 0, "なし", seed, (net, x)))
    return kind + ("" if right or kind.startswith("止まる") else "、中身が違う")


def main():
    for way in [a for a in sys.argv[1:] if a in WAYS] or list(WAYS):
        n = set_form(way); print(f"\n# 74x32 を {way} 個（IC {n} 個{'、許可の線が L の間は WI を受けない' if BLOCK else ''}）: {' / '.join('・'.join(g) for g in WAYS[way])}\n", flush=True)
        sets = [("U25 の全出力（PWE_n・MOE_n・WOE_n）", ("PWE_n", "MOE_n", "WOE_n"))] + [(f"足した S{i + 1} の全出力", tuple(f"S_{x}" for x in g)) for i, g in enumerate(WAYS[way])] + [(f"足した OR の手前の {x}", (x,)) for x in TO]
        jobs = [(way, x, v, seed) for x in [f"S_{n}" for n in TO] + ["NOTIDLE", "WIG_n"] * BLOCK for v in (0, 1) for seed in (7, 12)]
        with Pool(4) as pool:
            print("|共通の許可 BUF_SAFE_n の L と重ねた L（待機中）|200 ms のぶつかり|続けて WI を押した 200 ms のぶつかり|書込み|異常の印|\n|---|---|---|---:|---:|")
            for (name, _), r in zip(sets, pool.map(idle, [(way, x) for _, x in sets], chunksize=1)): print(f"|{name}|{r[0]}|{r[1]}|{r[2]}|{r[3]}|", flush=True)
            print("\n|始めからの固着（1 語、種 7・12）|結果|\n|---|---|")
            for j, r in zip(jobs, pool.map(stuck, jobs, chunksize=1)): print(f"|{j[1]}={'LH'[j[2]]}（種 {j[3]}）|{r}|", flush=True)
        K.set_form = lambda f, _s=SET, w=wire(way): _s(BASE, w); sys.argv, keep = ["mark16.py", BASE], sys.argv; print(); K.main(); K.set_form = SET; sys.argv = keep


SET = K.set_form
if __name__ == "__main__": main()
