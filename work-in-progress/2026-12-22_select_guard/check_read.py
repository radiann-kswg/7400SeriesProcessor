"""読出し中の故障を見つけたあとの復旧の記録（所有者の方針 2、D51〜D59・D107）。引数は 2026-12-22_order の場所。
見つけたら実行を止め、記録の状態に「全語の照合が要る」印を付けてから、全 256 語を照合する。その順番と抜けを数える。"""
import sys
sys.path.insert(0, sys.argv[1])
from guard import record, restore

old = record(0x35, 0xA55A, 0xA5)   # 直前の書込みは正常完了
ref = [(a*0x9E37 + 0x1234) & 0xFFFF for a in range(256)]

# 1. 印を付けないまま電源を入れ直すと、記録は「正常」のまま。読出し中に壊れた語は記録の番地と関係ない
print("印なしで復電:", restore(old))
assert restore(old) == "clean"

# 2. 印は状態の 1 バイト（6 番地）を 00 にする。書込みの途中で電源が切れて任意の値が残っても、正常に見えるのは元の A5 のままの場合だけ
left = [v for v in range(256) if restore(old[:6]+bytes([v])+old[7:]) == "clean"]
print("印を付ける途中の断電 256 通り: 正常に見える", len(left), [hex(v) for v in left])
assert left == [0xA5] and restore(old[:6]+b"\0"+old[7:]) == "service"

# 3. 壊れた 1 語（番地 256 × 変化 1 bit 16 通り、または別の語の値）を、記録の 1 番地だけの照合と全 256 語の照合で比べる
one = full = total = 0
for a in range(256):
    for bad in [ref[a] ^ 1 << b for b in range(16)] + [ref[a ^ 0x80]]:
        ram = ref.copy(); ram[a] = bad; total += 1
        one += ram[0x35] != ref[0x35]
        full += any(x != y for x, y in zip(ram, ref))
print("壊れた語", total, "通り: 記録の番地だけの照合で見つかる", one, "、全 256 語の照合で見つかる", full)
assert full == total
