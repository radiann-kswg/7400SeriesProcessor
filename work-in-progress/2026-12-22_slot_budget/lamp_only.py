"""手順の 1.（灯と番地を見る）が受け持つ故障と、切離しを足した形の書込み中の重なりの試し（README 8.14 節「まだ決まっていないこと」）。机上の模型で、実測ではない。
使い方: python3 -B lamp_only.py          WRITE のまま隣の RI キーを押した場合と、キーの線の足が 1 本外れた場合の、番地・灯（LOCK）・印・書けた番地（復旧の記録の 00h は除く。約 20 秒）
        python3 -B lamp_only.py 切離し   書込み中に U25 の全出力と BUF_SAFE_n が L で重なるとき、向き合う線がローダの中（PDI）と PD に何本ずつ出るか（約 20 秒）"""
import os, sys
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


if __name__ == "__main__":
    if sys.argv[1:] == ["切離し"]: f, jobs = meet, [(a, t, w) for a in (("4", False, False), ("4", True, False), ("4", True, True)) for t in (30, 60) for w in ((0xA55A, 0x2F00), (0xF8FF, 0x0700), (0x0000, 0xFFFF))]
    else: f, jobs = press, [(k, key, None) for k in ("65", "79") for key in (WI, RI)] + [("79", WI, p) for p in PINS]
    with Pool(4) as p:
        for r in p.imap(f, jobs): print(*r, flush=True)
