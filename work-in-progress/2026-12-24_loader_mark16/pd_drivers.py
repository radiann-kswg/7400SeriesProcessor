"""待機中に 541・540 の許可が 2 本とも L に固着したとき、PD で何と何がぶつかるかを数える（机上の模型。審査前）。直列抵抗を J12 の手前に置けば足りるかを見るため。

    python3 -B pd_drivers.py [形]          既定は watch+mark16+rec+x。約 1 分（1 本だけで動く）
    python3 -B pd_drivers.py 正常 [形]     故障なしで 1 語を書く間の、出す側が替わるときの重なり（語 4 通り × 種 12）
    python3 -B pd_drivers.py 一括 [形]     待機中に、共通の許可の L 固着と、U25 の出力が全部 L になる故障が重なる場合（Codex の 2026-12-25 03:50 の頼み）

相手は、J12 の先（mem = 記憶、pmem）か、ローダの中の IC か。書込みの位置・RUN なし・WI なしの 200 ms と、続けて WI を押した 200 ms。
"""
import sys
from collections import Counter
import mark16 as K
from mark16 import I, Sim, WI

PAIRS = [("BUF_SAFE_n", n) for n in ("WOE_n", "MOE1_n", "MOE2_n", "MOE_n", "UOE_n")] + [("MOE2_n",), ("MOE_n",), ("WOE_n",), ("BUF_SAFE_n",)]


class Who(Sim):
    """PD の線ごとに、値の違う出力を同時に出している相手の組と、その長さを足す。"""
    def __init__(s, *a): s.now, s.tot, s.one = {}, Counter(), Counter(); super().__init__(*a)

    def put(s, net, x, who):
        super().put(net, x, who)
        if not net.startswith("PD"): return
        v = {w: y for w, y in s.drv[net].items() if y is not None}; new = frozenset(v) if len(set(v.values())) > 1 else None
        old = s.now.get(net)
        if old and old[0] != new: s.tot[old[0], net] += s.t - old[1]; s.one[old[0]] = max(s.one[old[0]], s.t - old[1])
        if not old or old[0] != new: s.now[net] = (new, s.t) if new else None

    def take(s):
        for net, o in s.now.items():
            if o: s.tot[o[0], net] += s.t - o[1]; s.now[net] = (o[0], s.t)
        out = Counter(); lines = {}
        for (w, net), t in s.tot.items():
            k = "ローダの IC どうし" if not w & {"mem", "pmem"} else "ローダと J12 の先"
            out[k] = max(out[k], t); lines.setdefault(k, set()).add(net)
        s.tot.clear()
        return "、".join(f"{k} {len(lines[k])} 本・最長 {out[k] / 1e6:.4g} ms" for k in sorted(out)) or "無い"


def normal(form):
    """出す側が替わるときの重なり。1 回の最長を、相手の種類ごとに。"""
    n = K.set_form(form); one = Counter()
    for seed in range(1, 13):
        for word in (0xA55A, 0x5AA5, 0x0000, 0xFFFF):
            s = Who(seed, lambda a: I.OLD); s.load(0x35, word); s.switch(write=True); s.set_keys({WI}); s.go(180_000_000); s.set_keys(set()); s.go(20_000_000)
            assert not s.v["ERR"]
            for w, t in s.one.items(): one["ローダの IC どうし" if not w & {"mem", "pmem"} else "ローダと J12 の先"] = max(one["ローダの IC どうし" if not w & {"mem", "pmem"} else "ローダと J12 の先"], t)
    print(f"形 {form}（IC {n} 個）、故障なしの 1 語（語 4 × 種 12）。1 回の重なりの最長: " + ("、".join(f"{k} {t} ns" for k, t in one.items()) or "無い"))


def whole(form):
    """200 ms の後の PD の各線で、記憶に逆らう出力の数・ローダの中で逆らう線・出ている H と L の数。電流は、出力ごとの抵抗 R（-5 %）と 5.25 V・理想の出力。"""
    n = K.set_form(form); print(f"形 {form}（IC {n} 個、種 7、待機中）。BUF_SAFE_n の L と U25 の PWE_n・MOE_n・WOE_n の L\n\n|入力語|記憶|記憶とぶつかる線|うち 2 出力が同じ向き|ローダの中でぶつかる線|記憶に逆らう出力 H／L|記憶の足 1 本の最大 680 Ω／1 kΩ|印|実効の書込み|\n|---|---|---:|---:|---:|---|---|---:|---:|")
    for word, old in ((0xF835, 0x0700), (0xA55A, 0x2F00), (0xF8FF, 0x0700)):
        s = Sim(7, lambda a: old); s.load(0x35, word); s.switch(write=True); w0 = s.we_seen
        for x in ("BUF_SAFE_n", "PWE_n", "MOE_n", "WOE_n"): s.fault(x, 0)
        s.go(200_000_000); two = inner = hot = 0; up = Counter(); worst = 0
        for i in range(16):
            d = {w: y for w, y in s.drv[f"PD{i}"].items() if y is not None}; m = d.pop("mem"); a = [y for y in d.values() if y != m]
            hot += bool(a); two += len(a) > 1; inner += len(set(d.values())) > 1; up.update(a); worst = max(worst, len(a))
        assert all(s.word(a) == old for a in range(256))
        print(f"|{word:04X}h|{old:04X}h|{hot}|{two}|{inner}|{up[1]}／{up[0]}|{worst * 5250 / 646:.2f}／{worst * 5250 / 950:.2f} mA|{s.v['ERR']}|{s.we_seen - w0}|", flush=True)


def main():
    if sys.argv[1:2] == ["一括"]: return whole(sys.argv[2] if len(sys.argv) > 2 else "watch+mark16+rec+x")
    if sys.argv[1:2] == ["正常"]: return normal(sys.argv[2] if len(sys.argv) > 2 else "watch+mark16+rec+x")
    form = sys.argv[1] if len(sys.argv) > 1 else "watch+mark16+rec+x"; n = K.set_form(form)
    print(f"形 {form}（IC {n} 個、種 7）。PD でぶつかった相手（本数と、1 本の合計の最長）\n\n|L に固着|待機中の 200 ms|続けて WI を押した 200 ms|異常の印|\n|---|---|---|---:|")
    for nets in PAIRS:
        s = Who(7, lambda a: I.OLD); s.load(0x35, 0xA55A); s.switch(write=True); s.take()
        for x in nets: s.fault(x, 0)
        s.go(200_000_000); idle = s.take(); s.set_keys({WI}); s.go(180_000_000); s.set_keys(set()); s.go(20_000_000)
        print(f"|{'・'.join(nets)}|{idle}|{s.take()}|{s.v['ERR']}|", flush=True)


if __name__ == "__main__": main()
