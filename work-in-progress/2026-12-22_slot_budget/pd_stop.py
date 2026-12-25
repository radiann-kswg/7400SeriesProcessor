"""PD の二重故障で「書込みが止まり、異常の印が出る」か（所有者 2026-12-25 18:07 の読み）を、EEPROM の案の 52 個の形で確かめる（机上の模型。実測ではない。README 8.7 節）。
二重故障 = 共通の許可 BUF_SAFE_n の L 固着と、IC 1 個の出力が全部 L。個別の停止のつなぎと分け方（2 個・3 個）は、回路の担当の ../2026-12-24_loader_mark16/stop_each.py のもの。そちらは待機中だけなので、ここでは語 4 組と、停止・実行中・書込み中も見る。
見るもの: 印が出るまでの時間、故障のあとの書込みの合図の数、印のあとの数、変わった番地、そのあと WRITE INST を押しても書かないか。
使い方: python3 -B pd_stop.py [種 | SRAM]（既定の種は 7。4 並列で約 6 分。SRAM = SRAM の案の手順の下書きで、待機中の LOE_n の L に印が出るかだけを見る。数秒）"""
import sys
from multiprocessing import Pool
from loader_forms import WIP
from pd_two import FORM, STATE, TWO, WI, mark16
from stop_each import BASE, SET, WAYS, set_form             # 74x32 を 2 個・3 個に分けた形

assert BASE == FORM; SPLIT = {'なし': ()} | {f'{k} 個': v for k, v in WAYS.items()}
WORDS = ((0xA55A, 0x2F00, 0x35), (0xF8FF, 0x0700, 0x35), (0xFFFF, 0x0000, 0xFF), (0x0000, 0xFFFF, 0x10))   # 入力語、記憶の前の中身、番地
AT = (10, 30, 60, 90, 120)                                 # 書込みの始めから故障までの ms
MS = 1_000_000
COUNT = lambda s: s.num('LC', 8)                            # 番地のカウンタ。LA は印を書く間 00h に替わるので見ない


def start(job):
    split, seed, state, (word, old, la), *_ = job
    n = set_form(split[0]) if SPLIT[split] else SET(FORM); assert n == 52 + len(SPLIT[split]); s = mark16.Sim(seed, lambda a: old); s.load(la, word)
    if state in STATE[1::2]: s.switch(write=True)
    if state == STATE[2]: s.switch(write=False); s.switch(run=1); assert s.v['RUN'] == 1
    assert not s.v['ERR']; return s


def good(job):
    """故障なしの 1 語。書けて、印が出ず、番地が 1 つ進む。"""
    s = start(job); got = mark16.I.word(s); assert got == '正しく書けた' and not s.v['ERR'] and COUNT(s) == job[3][2] + 1 & 255, (job, got)
    return s.we_margin


def bad(job):
    split, seed, state, (word, old, la), nets, ms = job; s = start(job)
    if ms: s.set_keys({WI}); s.go(ms*MS)
    mem = lambda: [s.word(a) for a in range(256)]
    was, n0, t0, a0 = mem(), s.we_seen, s.t, COUNT(s); s.watch, s.log = {'ERR'}, []; mark = None
    for x in nets: s.fault(x, 0)
    for _ in range(200 if ms else 40):                     # 書込み中は、残りの書込みと時間切れ（最長 172 ms）まで見る
        s.go(MS)
        if mark is None and s.v['ERR']: mark = ((next(t for t, n, x in s.log if x) - t0)/MS, s.we_seen)
    s.set_keys(set()); s.go(20*MS); now, n1 = mem(), s.we_seen; moved = [a for a in range(256) if now[a] != was[a]]
    a1 = COUNT(s); held = s.v['ERR'] and [x for _, _, x in s.log] == [1]       # 一度出た印が消えない
    if state != STATE[2]: s.switch(write=True)
    s.set_keys({WI}); s.go(165*MS); s.set_keys(set()); s.go(20*MS)
    return job, mark and mark[0], held, n1 - n0, mark and n1 - mark[1], [(f'{a:02X}h', f'{was[a]:04X}', f'{now[a]:04X}') for a in moved], s.we_seen - n1, mem() == now, COUNT(s) - a1, a1 - a0


def sram():
    sys.path.insert(0, str(WIP/'2026-12-25_sram_seq')); import seq
    for seed in range(6): s = seq.Bench(seed); s.fault('LOE_n', 0); s.go(400*MS); print(f"種 {seed}: 待機中に LOE_n を L に固定して 400 ms。印 {s.v['ERR']}、書いた数 {s.writes}")


def main():
    rows, seed = {}, int(sys.argv[1]) if len(sys.argv) > 1 else 7
    with Pool(4) as pool:
        m = pool.map(good, [(sp, seed, STATE[1], w) for sp in SPLIT for w in WORDS], chunksize=1)
        print(f'故障なし {len(m)} 回: 全部書けて印は出ない。番地・データが決まってから書込みの縁までの最短 {min(m)} ns\n')
        jobs = []
        for sp, groups in SPLIT.items():
            for name, nets in [('U25', TWO)] + [('・'.join(g), (TWO[0], *('S_' + n for n in g))) for g in groups]:
                for st in STATE:
                    for w in WORDS:
                        for ms in (AT if st == STATE[3] else (0,)): jobs.append((sp, seed, st, w, nets, ms)); rows[sp, nets] = name
        got = pool.map(bad, jobs, chunksize=1)
    print('| 個別の停止 | 全部 L になる IC（共通の許可の L と重なる） | 状態 | 回数 | 印が出て、消えない | 印までの時間の最長 ms | 書込みの合図（故障から印まで、1 回の最大） | 同（印のあと） | 書込み先が変わった | ほかの番地が変わった | 番地が進んだ | そのあと WRITE INST で書いたか、番地が進んだ |\n|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|')
    for sp, nets in rows:
        for st in STATE:
            g = [r for r in got if (r[0][0], r[0][4], r[0][2]) == (sp, nets, st)]; t = [r[1] for r in g if r[1] is not None]
            own = sum(any(a == f'{r[0][3][2]:02X}h' for a, *_ in r[5]) for r in g); rest = sum(any(a != f'{r[0][3][2]:02X}h' for a, *_ in r[5]) for r in g)
            print(f'| {sp} | {rows[sp, nets]} | {st} | {len(g)} | {sum(bool(r[2]) for r in g)} | {max(t, default=0):.1f} | {max(r[3] - (r[4] or 0) for r in g)} | {sum(r[4] or 0 for r in g)} | {own} | {rest} | {sum(r[9] != 0 for r in g)} | {sum(r[6] > 0 or not r[7] or r[8] != 0 for r in g)} |')
    print('\n故障のあとに中身が変わったか、番地が進んだもの（番地、前、後。印までの ms、進んだ数）:'); [print(r[0], r[5], r[1], r[9]) for r in got if r[5] or r[9]]
    print('\n外れ（印が出ない・消える・印のあとに書く・番地が進む）:')
    for r in got:
        if not r[2] or r[4] or r[6] or not r[7] or r[8]: print(r)


if __name__ == '__main__': sram() if sys.argv[1:] == ['SRAM'] else main()
