"""EEPROM の案で、線でなく「足 1 本」だけが外れる故障を、全部の入力の足で試す（机上の模型。審査前、採用していない）。

    python3 -B pin_open.py FILE [65|71|76|79|65s|71s|79s]    結果を FILE（jsonl）へ 1 行ずつ足す。途中で止めても、同じ FILE を渡せば続きから走る（4 並列。79 で 1 時間ほど）
    python3 -B pin_open.py FILE sum               FILE をまとめる
    python3 -B pin_open.py FILE show [形]         印が出ずに誤った行だけ、押す前・押した後の表示と、書かれた中身を出す（4 並列）

線ごとの固着の試験（check_loader.py の stuck、record.py stuck など）は、同じ線を受ける足が全部一緒に変わり、書くのも 1 語だけ。SRAM の案で、消去の足 1 本だけの開放が
次の語で初めて現れた（設計側〈Codex〉の byte_clear.md、../2026-12-25_sram_seq/accept_pin.py）ので、こちらも足ごとに、2 語続けて試す。
正しさの見方: 進んだ番地の全部に、押したときに表示されていた番地と語が入っていること。異常の印が出たら「印あり」で、中身は問わない。
続きから走るときの取り違えを防ぐため、形と種は FILE の隣の「FILE.form」に残す。形か種が違う FILE、FILE.form の無い古い FILE は断る。
pmem と記録の EEPROM（表の外の模型）の足は数えない。
書いたのに 00 番地が HLT でない（途中のプログラムが走りうる）ときは、結果の終わりにそう書く。印が出たものでは見ない。
"""
import json, random, sys
from collections import Counter
from multiprocessing import Pool
from pathlib import Path
import hold_copy as H

MS = 1_000_000; LA, WORD, OLD = 0x35, 0xA55A, H.OLD


def init(name):
    global S, WAIT
    if name in H.FORMS: H.set_form(name); S = H.Sim; WAIT = 140
    elif name in ("65s", "71s", "79s"): import shut as K; K.init(name[:2], 2); S = K.S; WAIT = K.WAIT
    elif name == "76": import record as Q; Q.set_form(); S = Q.Sim; WAIT = 165
    else: import record_keep as K; K.init(); S = K.Sim; WAIT = 165


def pins(name):
    init(name); s = S(1, lambda a: OLD); out = []
    for r, (p, pin) in s.ics.items():
        ys = LOGIC(p, lambda n: 1, list(s.q[r]), ())
        out += [(r, k) for k, n in sorted(pin.items()) if k not in ys and n not in ("VCC", "GND", "NC", "XI", "XO", "OSC")]
    return out


def LOGIC(*a): import sim_loader; return sim_loader.logic(*a)


def cut(s, r, k, x):
    pin = s.ics[r][1]; was = s.v[pin[k]]; s.fan[pin[k]].remove((r, k)); pin[k] = ("GND", "VCC")[x]; s.eval(r, (k if x else -k,) if was != x else ())


def one(job):
    r, k, x, at, seed = job; s = S(seed, lambda a: OLD); s.load(LA, WORD); s.switch(write=True); want = {}; steps = 0
    if at is None: cut(s, r, k, x); s.go(20 * MS)
    for n in (0, 1):
        la, ld = s.num("LA", 8), s.num("LD", 16); lc = s.num("LC", 8); s.set_keys({WI})
        if n == 0 and at is not None: s.go(at); cut(s, r, k, x); s.go((WAIT + 25) * MS - at)
        else: s.go((WAIT + 25) * MS)
        s.set_keys(set()); s.go(35 * MS); d = s.num("LC", 8) - lc & 255; steps += d
        if d: want[la] = ld
        if H.lamp(s): break
    got = {a: s.word(a) for a in range(256)}; diff = {a: got[a] for a in range(1, 256) if got[a] != OLD}
    if H.lamp(s): c = "異常の印"
    elif s.v["LOCK"]: c = "書込み中のまま"
    elif steps != len(want) or any(diff.get(a) != v for a, v in want.items() if v != OLD): c = "**誤ったまま番地が進む（印なし）**"
    elif set(diff) - set(want): c = "番地は進まないが、中身が変わった（印なし）" if set(diff) - set(want) <= {LA, LA + 1} and all(diff[a] == WORD for a in set(diff) - set(want)) else "**別の番地か語が変わった（印なし）**"
    elif steps == 2: c = "2 語とも正しい" if set(want) == {LA, LA + 1} and set(want.values()) == {WORD} else "表示どおりに書けた（番地か語が入力と違う）"
    else: c = "書かない・進まない語がある（印なし）"
    if not H.lamp(s) and got[0] >> 11 != 0x1F and (got[0] != OLD or diff): c += "、00 が HLT でない"
    return c, job


def same(f, key, new=True):
    """FILE（jsonl）が、この形と種の続きかを確かめる。違えば止める。"""
    m = Path(f"{f}.form"); old = m.read_text(encoding="utf-8") if m.exists() else None
    if old is None and new and not (f.exists() and f.stat().st_size): m.write_text(key, encoding="utf-8")
    elif old != key: sys.exit(f"{f} は「{old or '形の記録なし'}」の結果で、「{key}」の続きではない。別の FILE を渡す")


def show(job):
    r, k, x, at, seed = job; s = S(seed, lambda a: OLD); s.load(LA, WORD); s.switch(write=True); out = []; f = lambda c: f"{s.num(c + 'C' if c == 'L' else c, 8 if c == 'L' else 16):0{2 if c == 'L' else 4}X}"
    if at is None: cut(s, r, k, x); s.go(20 * MS)
    for n in (0, 1):
        a = f"{f('L')}・{f('LD')}"; s.set_keys({WI})
        if n == 0 and at is not None: s.go(at); cut(s, r, k, x); s.go((WAIT + 25) * MS - at)
        else: s.go((WAIT + 25) * MS)
        s.set_keys(set()); s.go(35 * MS); out.append(f"{a} → {f('L')}・{f('LD')}")
    return job, "、".join(out), " ".join(f"{a:02X}={s.word(a):04X}" for a in range(1, 256) if s.word(a) != OLD) or "なし"


from joint import WI                                                       # noqa: E402

if __name__ == "__main__":
    f = Path(sys.argv[1]); arg = [a for a in sys.argv[2:] if a not in ("show", "sum")]; name = arg[0] if arg else "79"
    if len(arg) > 1 or name not in ("65", "71", "76", "79", "65s", "71s", "79s"): sys.exit(f"知らない形: {arg}")
    if "sum" not in sys.argv: same(f, f"pin_open {name} 時刻の種 1 模型の種 7", "show" not in sys.argv)
    if "show" in sys.argv:
        js = [json.loads(l) for l in f.read_text(encoding="utf-8").splitlines()]; js = [tuple(j) for c, j in js if c.startswith(("**", "番地は", "表示"))]
        with Pool(4, init, (name,)) as pool:
            for (r, k, x, at, _), o, w in pool.imap(show, sorted(js, key=str)): print(f"{'始' if at is None else '途'} {r}.{k}={'LH'[x]}: {o}。書かれた語 {w}", flush=True)
        sys.exit()
    if "sum" not in sys.argv:
        ps = pins(name); rnd = random.Random(1); jobs = [(r, k, x, at, 7) for r, k in ps for x in (1, 0) for at in (None, rnd.randint(14, 120) * MS)]
        done = {tuple(json.loads(l)[1]) for l in f.read_text(encoding="utf-8").splitlines()} if f.exists() else set(); todo = [j for j in jobs if j not in done]; print(f"形 {name}: 入力の足 {len(ps)} 本、残り {len(todo)}／{len(jobs)} 通り", flush=True)
        with Pool(4, init, (name,)) as pool, f.open("a", encoding="utf-8") as o:
            for r in pool.imap_unordered(one, todo, chunksize=2): o.write(json.dumps(r, ensure_ascii=False) + "\n"); o.flush()
    c = {}
    for l in f.read_text(encoding="utf-8").splitlines(): k, (r, p, x, at, _) = json.loads(l); c.setdefault(k, []).append(f"{'始' if at is None else '途'} {r}.{p}={'LH'[x]}")
    for k, x in sorted(c.items(), key=lambda a: -len(a[1])): print(f"- {k}: {len(x)}" + (f"（{'、'.join(sorted(x))}）" if len(x) < 80 and k not in ("2 語とも正しい", "異常の印") else ""))
