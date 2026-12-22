"""SRAM を別の板へ移す案で、番地 8 本とデータ 16 本の線が途切れて戻るときの検査。

python check_bus.py [guard.py のあるフォルダ]
受け取り方は Codex の guard.receive（元の値、全ビットの補数、1 ビット回した値の 3 回）をそのまま使う。
論理だけ。時間・電圧・隣の線からの回り込み・電源の途切れは見ない。
"""
import random
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, sys.argv[1] if len(sys.argv) > 1 else str(ROOT / "2026-12-22_order"))
from guard import receive, rotated  # noqa: E402

ALL = 0xFFFFFF
rng = random.Random(1)
EDGE = [0, ALL, 0x555555, 0xAAAAAA, 0x35A55A, 0x00FF00, 0xFF0000, 0x00FFFF]
WORDS = EDGE + [rng.getrandbits(24) for _ in range(56)]
GROUPS = [((1 << n) - 1) << i for n in range(1, 25) for i in range(25 - n)]  # 隣り合う n 本


def frames(p):
    return [p, p ^ ALL, rotated(p)]


def lines():
    """線の束が、3 回の受け取りのうちどれかで切れる。切れた線は L・H・前の語の残りに見える。"""
    once, three = Counter(), Counter()
    for k, p in enumerate(WORDS):
        old = WORDS[k - 1]
        for g in GROUPS:
            for stuck in (0, ALL, old):
                bad = p & ~g | stuck & g
                # 1 回だけ取り込み、SRAM に書いた番地をそのまま読み直して語だけ比べる
                kind = "正しい" if bad == p else "語の違いで止まる" if (bad ^ p) & 0xFFFF else "別の番地に書いて完了"
                once[kind] += 1
                for when in range(1, 8):
                    f = [x & ~g | stuck & g if when >> i & 1 else x for i, x in enumerate(frames(p))]
                    got = receive(*f)
                    three["断る" if got is None else "正しい" if got == divmod(p, 65536) else "違う値を受ける"] += 1
    return once, three


def strobes(reset):
    """取り込みの合図が 1 回抜けるか、1 回余分に入る。続けて 2 語を送る。"""
    out, sample = Counter(), None
    for p in WORDS:
        for q in WORDS:
            if p == q:
                continue
            for at in range(3):
                for n in (0, 2):
                    buf, got = [], []
                    for who, w in ((0, p), (1, q)):
                        if reset:
                            buf = []
                        for i, x in enumerate(frames(w)):
                            for _ in range(n if (who, i) == (0, at) else 1):
                                buf.append(x)
                                if len(buf) == 3:
                                    r = receive(*buf)
                                    if r is not None:
                                        got.append((who, r))
                                    buf = []
                    wrong = [r for who, r in got if r != divmod((p, q)[who], 65536)]
                    out["違う値を受ける" if wrong else "正しいか断る"] += 1
                    sample = sample or wrong and (f"{p:06X}", f"{q:06X}", at + 1, n)
    return out, sample


once, three = lines()
print("1 回だけ取り込む:", dict(once))
print("3 回取り込む:", dict(three))
for reset in (False, True):
    print("合図の抜け・重なり、語ごとに数え直" + ("す:" if reset else "さない:"), *strobes(reset))
assert once["別の番地に書いて完了"] and not three["違う値を受ける"]
assert not strobes(True)[0]["違う値を受ける"]
