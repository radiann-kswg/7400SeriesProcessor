"""手順の 1.（灯と番地を見る）が受け持つ故障と、切離しを足した形の書込み中の重なりの試し（README 8.14 節「問い A〜D の答え」）。机上の模型で、実測ではない。
使い方: python3 -B lamp_only.py          WRITE のまま隣の RI キーを押した場合と、キーの線の足が 1 本外れた場合の、番地・灯（LOCK）・印・書けた番地（復旧の記録の 00h は除く。約 20 秒）
        python3 -B lamp_only.py 切離し   書込み中に U25 の全出力と BUF_SAFE_n が L で重なるとき、向き合う線がローダの中（PDI）と PD に何本ずつ出るか（約 20 秒）
        python3 -B lamp_only.py 引く     LOCK の線全体が H・L に引かれた場合（設計側の 2026-12-27 03:56 の試しの照合と、65s・79s の形。約 20 秒）
        python3 -B lamp_only.py 延ばす   74HC14 と RC で灯を延ばす見積もりの、延びる時間の幅（資料の最大・最小から。配線していない）
        python3 -B lamp_only.py 照合     番地の切替の足 1 本の故障が、終わりの全 256 語の照合で見つかるか（sram_addr.py の論理だけの模型。約 1 秒）"""
import math, os, sys
from multiprocessing import Pool
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "2026-12-24_loader_mark16"))
import cut as C, pin_open as P
MS = P.MS
RI, WI = 18, 17
PINS = (("U6", 3, 0), ("U10", 1, 0), ("U6", 4, 1), ("U10", 2, 1), ("U14", 4, 1), ("U27", 2, 0))     # (IC, 外れる足, 入力が落ち着く側)


def press(job):
    form, key, pin = job; P.init(form); s = P.S(7, lambda a: P.OLD); s.load(P.LA, P.WORD); s.switch(write=True)
    if pin: P.cut(s, *pin); s.go(20 * MS)
    s.watch, s.log = {"LOCK"}, []; a = s.num("LC", 8); s.set_keys({key}); s.go((P.WAIT + 25) * MS); s.set_keys(set()); s.go(35 * MS); t = [x[0] / 1e6 for x in s.log]
    return job, f"{a:02X}h -> {s.num('LC', 8):02X}h", f"灯 {t[1] - t[0]:.1f} ms" if len(t) == 2 else f"灯の変化 {len(t)} 回", "印 " + str(P.H.lamp(s)), "書けた番地 " + str([f"{x:02X}h" for x in range(1, 256) if s.word(x) != P.OLD])


def face(s, net): return sum(len({x for x in s.drv.get(f"{net}{i}", {}).values() if x is not None}) > 1 for i in range(16))


def meet(job):
    form, when, (word, old) = job; C.set_form(form); s = C.J.Key(7, lambda a: old); s.load(0x35, word); s.switch(write=True)
    s.set_keys({C.WI}); s.go(when * MS); assert s.v["LOCK"]
    for n in ["BUF_SAFE_n"] + [n for k, n in s.ics["U25"][1].items() if k in (4, 5, 6, 7, 9, 10, 11, 12) and n != "NC"]: s.fault(n, 0)
    s.go(200 * MS); s.set_keys(set()); s.go(35 * MS); return form, when, f"{word:04X}h/{old:04X}h", f"PDI {face(s, 'PDI')} 本", f"PD {face(s, 'PD')} 本", f"印 {s.v['ERR']}"


def pull(job):
    form, x, at = job; P.init(form); s = P.S(7, lambda a: P.OLD); s.load(0x35, 0xA55A); s.switch(write=True)
    if x is not None and not at: s.fault("LOCK", x); s.go(20 * MS)
    s.set_keys({WI}); s.go(at * MS)
    if at: s.fault("LOCK", x)
    s.go((P.WAIT + 25 - at) * MS); s.set_keys(set()); s.go(35 * MS)
    return form, "正常" if x is None else f"{at} ms から {'LH'[x]}", f"書込みのパルス {s.we_seen} 回", f"番地 {s.num('LC', 8):02X}h", f"印 {P.H.lamp(s)}", f"35h = {s.word(0x35):04X}h"


def hold():
    """LOCK -> 抵抗 -> 74HC14 -> ダイオードと Rd で C を放電 -> Rt で充電 -> 74HC14 -> 灯。閾値と漏れは TI SN74HC14（SCLS085L）の VT+（4.5 V で 1.55〜3.13、6 V で 2.1〜4.2 V）と II 1 µA。"""
    Rt, C, Rd, lo, hi = 680e3, 3.3e-6, 330, .89, 1.11; f = 1.55 / 4.5, 4.2 / 6                  # lo・hi は R 1 %・C 10 %
    t = lambda k, v0, f, leak: k * Rt * C * math.log((1 + leak - v0) / (1 + leak - f)); leak = 1e-6 * Rt / 4.5
    print(f"延びる時間 {t(lo, .4 / 4.5, f[0], leak):.2f}〜{t(hi, 0, f[1], -leak):.2f} 秒（Rt 680 kΩ、C 3.3 µF）。放電の時定数 {Rd * C * hi * 1e3:.1f} ms（一番短い灯は 6.7 ms）、放電の始めの電流 {(5.25 - .3) / Rd * 1e3:.1f} mA、灯の枝が短絡しても LOCK から {5.5 / (22e3 * .99) * 1e3:.3f} mA")


def reread():
    """番地の切替の足 1 本が外れたとき、終わりの全 256 語の照合で必ず見つかるか。番地の経路は回路の担当の sram_addr.py の論理だけの模型（問い C、SRAM の案の形）"""
    import random, importlib.util as U; from pathlib import Path
    spec = U.spec_from_file_location("sram_addr", Path(__file__).resolve().parents[1] / "2026-12-23_pmem_sdp/sram_addr.py"); A = U.module_from_spec(spec); spec.loader.exec_module(A)
    rnd = random.Random(1); n = {"外れたまま、全番地を書く": [0, 0], "外れたまま、使う番地だけ書く": [0, 0], "書く間だけ外れる、1 語の書き直し": [0, 0]}
    for cut in [(r, k, x) for r in A.ICS for k in (1, 15, *(s[i] for s in A.SETS for i in (0, 1))) for x in (0, 1)]:
        for size in (8, 64, 128, 200, 256):
            for pc in (0, 255):
                to = [A.pa(a, pc, cut) for a in range(256)]; want = [rnd.randrange(1, 65536) if a < size else 0 for a in range(256)]; got = []
                for m, top in (([65535] * 256, 256), ([0] * 256, size)):
                    for a in range(top): m[to[a]] = want[a]
                    got.append((m, [m[t] for t in to]))                                   # 読むときも同じ足が外れている
                k1, k2, k3 = n
                for key, (m, seen) in zip((k1, k2), got): n[key][0] += m != want; n[key][1] += m != want and seen == want
                for a in rnd.sample(range(256), 16): m = want[:]; m[to[a]] = want[a]; n[k3][0] += m != want       # 読むときは直っているので、中身の違いがそのまま見える
    for k, (bad, miss) in n.items(): print(f"{k}: 中身が壊れた {bad} 回のうち、全 256 語の照合で見つからない {miss} 回"); assert not miss


if __name__ == "__main__":
    if sys.argv[1:] == ["照合"]: reread(); sys.exit()
    if sys.argv[1:] == ["延ばす"]: hold(); sys.exit()
    if sys.argv[1:] == ["引く"]: f, jobs = pull, [(k, x, a) for k in ("65s", "71s", "79s") for x, a in ((None, 0), (0, 0), (1, 0), (0, 30), (1, 30), (0, 60), (1, 60))]
    elif sys.argv[1:] == ["切離し"]: f, jobs = meet, [(a, t, w) for a in (("4", False, False), ("4", True, False), ("4", True, True)) for t in (30, 60) for w in ((0xA55A, 0x2F00), (0xF8FF, 0x0700), (0x0000, 0xFFFF))]
    else: f, jobs = press, [(k, key, None) for k in ("65", "79") for key in (WI, RI)] + [("79", WI, p) for p in PINS]
    with Pool(4) as p:
        for r in p.imap(f, jobs): print(*r, flush=True)
