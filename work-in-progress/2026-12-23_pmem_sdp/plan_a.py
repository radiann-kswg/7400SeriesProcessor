"""案 A（SRAM と電池のまま、最終段・保持・照合を足す）の IC の数と外形の集計。審査待ちで、数えただけ。配置も配線もしていない。

    python3 -B plan_a.py

final_stage.json は最終段の IC の表（Codex の試験の構成に、こちらの試験で足した見張りを含む 22 個）。7400SeriesEmulator の直下で
    node <work-in-progress>/2026-12-22_select_guard/check_select.mjs <work-in-progress>/2026-12-22_order series seen gate stopmem parts
が出す 1 行を、IC ごとに改行しただけのもの。再入力の試験（refire）と分け方の探索（split）も同じ道具で、結果は README 2 章。
"""
import itertools
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parent / "2026-12-23_ir_open"))
import check_open as o

# 14 ピンの論理 IC。出力の足: 入力の足。74x74 は Q の足で半分を表す（もう片方の出力は 6・8 番）
UNITS = {"74x74": {5: (1, 2, 3, 4), 9: (10, 11, 12, 13)},
         "74x132": {3: (1, 2), 6: (4, 5), 8: (9, 10), 11: (12, 13)},
         "74x32": {3: (1, 2), 6: (4, 5), 8: (9, 10), 11: (12, 13)},
         "74x11": {12: (1, 2, 13), 6: (3, 4, 5), 8: (9, 10, 11)}}
QN = {5: 6, 9: 8}
FN = {"74x132": lambda a: 1 - min(a), "74x32": max, "74x11": min}

# 板の広さ。pmem の空きは select_guard の README「どこで基板を分けるか」（IC 14 個のとき、動かさずに 5 個、146 × 135 mm まで広げて 9 個）から、
# IR を開く案で足した U15 の 1 個を引いた概算。詰めた広さは、発注データの担当の概算（最終段 22 個が IC だけで約 136 × 80 mm）
CARD = (136, 129)
FREE = 5 + 9 - 1
TIGHT = 136 * 80 / 22

# 働き、IC の数（板を分けないとき）、SRAM と同じ板に要る数、数え方。範囲は（少ない読み、多い読み）
BLOCKS = [
    ("最終段（書込みの許可・終わり・選択）", (22, 24), (10, 11), "SRAM の隣と別の板に分けて、種類ごとに詰め直した数。探索のいちばん良い結果が 10＋12、探索 1 回だと 11＋13（split。下限の証明ではない）"),
    ("番地 8 bit と語 16 bit の保持と照合", (6, 6), (6, 6), "8 bit の保持 3、8 bit の比較 3"),
    ("3 回送る値を作る。送る側", (12, 12), (0, 0), "24 bit。XOR 6、2 入力の切替 6。ローダか手順の板"),
    ("同じ値を作る。受ける側", (12, 12), (12, 12), "同上。受けた値と比べるので、保持と同じ板"),
    ("復旧記録（D107・D109）", (10, 10), (10, 10), "SRAM 1、8 バイトの切替 7、読み返しの比較 1、番地の計数 1。保持電源の側"),
    ("閉じるパルスが出ないことの見張り", (0, 1), (0, 1), "FF 半分 1 と反転 1。いまの書込み経路の U13 前半と U11 の 1 ゲートが空けば 0、空かなければ下降縁の JK 1 個"),
]
# 最終段に足す比較用の形（どれも採用していない。README 2 章の 4. と、その後の 2026-12-24 の記録）。板の分け方は split の探索 1 回の結果
EXTRA = [
    ("時刻の照合（`slot`）", (3, 4), (1, 2), "74x74 を経路ごとに 2 個で +4。種類ごとに詰め直すと +3（SRAM の隣 11 → 12、別の板 13 → 15）"),
    ("開始待ちの期限（`wait`）", (2, 2), (0, 0), "74x132 を経路ごとに 1 個（1 回路ずつ使う）。ほかに経路ごとに R と C。探索では別の板の側"),
    ("OPEN の反転を別の IC へ（`sep`）", (0, 0), (0, 0), "`wait` の期限の IC の空きに入れるので 0（`join`）。`wait` を入れないなら 74x132 を 1 個。板の分け方は見ていない"),
]


def inventory():
    """最終段と pmem の、使っている FF とゲート。"""
    chips = json.loads((HERE / "final_stage.json").read_text(encoding="utf-8"))
    pmem = [dict(ref=r, part=d["part"], pins=d["pins"]) for r, d in o.q55.devices(o.build("pmem")).items() if d.get("part") in UNITS]
    for title, rows in (("最終段", chips), ("いまの pmem（U11〜U14）", pmem)):
        ff = [(c["ref"], q) for c in rows if c["part"] == "74x74" for q in QN]
        gate = [(c["ref"], y) for c in rows if c["part"] != "74x74" for y in UNITS[c["part"]]]
        pins = {c["ref"]: c["pins"] for c in rows}
        idle = lambda ref, *out: all(pins[ref][str(p)].startswith("NC") for p in out)
        spare = [f"{r}.{q}" for r, q in ff if idle(r, q, QN[q])] + [f"{r}.{y}" for r, y in gate if idle(r, y)]
        print(f"{title}: IC {len(rows)} 個。FF の半分 {len(ff)} 個、ゲート {len(gate)} 個。出力がどこにもつながっていないもの {spare or 'なし'}")
        yield spare


def settle(pins, fixed):
    """いまの pmem の U11・U12・U14 を、与えた線の値で落ち着くまで回す。"""
    v = dict(VCC=1, GND=0, **fixed)
    for _ in range(20):
        old = dict(v)
        for ref in ("U11", "U12", "U14"):
            p = pins[ref]
            for out, ins in UNITS[p["part"]].items():
                net = p["pins"][str(out)]
                if net not in fixed and all(p["pins"][str(i)] in v for i in ins): v[net] = FN[p["part"]]([v[p["pins"][str(i)]] for i in ins])
        if v == old: return v
    raise RuntimeError("落ち着かない")


def old_arm():
    """いまの pmem の式で、WI を押したままリセットが明けたとき。U13 の 2 つの出力を 00〜11 に固定する（Codex の arm.md の 1 行目を別に計算）。"""
    pins = o.q55.devices(o.build("pmem"))
    assert pins["U8"]["pins"]["27"] == pins["U9"]["pins"]["27"] == pins["U12"]["pins"]["11"] == "WE_n"
    hold = dict(RUN=0, T0_n=0, LOE_n=0, PWE_n=0, L_REL=0, R_REL=1, CE2=1, PWR_OK=1)
    # 壊れていないとき: リセット中に READY が L で ARM は 0。明けても ARM_CLK は上がらないので 0 のまま
    edge = [settle(pins, dict(hold, RST_n=r, ARM=0, IR_OPEN=0))["ARM_CLK"] for r in (0, 1)]
    assert edge == [0, 0]
    low = [(a, i) for a, i in itertools.product((0, 1), repeat=2) if settle(pins, dict(hold, RST_n=1, ARM=a, IR_OPEN=i))["WE_n"] == 0]
    print(f"いまの pmem で、WI を押したままリセットが明ける: U13.5・U13.9 の固定 4 組のうち WE_n が L になるもの {len(low)} 組 {low}（壊れていなければ ARM は 0 のまま）")
    assert low == [(1, 0), (1, 1)]
    return len(low)


def stuck_open():
    """IR を開く回路で、閉じる側が働かないとき。T3 から T0 へ入る T0_n↓ で IR_OPEN が H かを見る（リセット中は見ない）。"""
    lo, hi = o.width()
    cases = {"正常": None,
             "閉じるパルスが出ない（U15 の後半が起動しない）": lambda p: p["U15"]["pins"].update({"10": "GND"}),
             "FF が倒れない（U13.13 が H のまま）": lambda p: p["U13"]["pins"].update({"13": "VCC"})}
    out = {}
    for title, edit in cases.items():
        card = o.build("pmem")
        if edit: edit(o.q55.devices(card))
        n = able = seen = naive = 0
        for w1, w2, trig, dq, q0 in itertools.product((lo, hi), (lo, hi), (0, o.TRIG), (0, o.CLR), (0, 1)):
            sim = o.Sim(card, w1, w2, trig, dq, q0)
            for _, wave in o.scenarios():
                n += 1
                le, t0 = {"LE": sim.run(wave)}, wave["T0_n"]
                run = lambda t: o.val(wave, "RST_n", t)
                # T0 を出た縁（T0_n↑）を見た後の T0_n↓ だけを数える。台本の始まりは T3 の途中に FF の初期値を置いただけなので外す（check_open と同じ扱い）
                falls = [t for (s, a), (t, b) in zip(t0, t0[1:]) if a and not b and s > 0 and run(t)]
                opened = [t for t in falls if any(v for s, v in le["LE"] if s < t)]
                able += bool(opened)
                seen += any(o.val(le, "LE", t) for t in falls)
                # 比べる: 221 の前半の起動（リセットの解除でも起動する）を時計にした場合
                naive += any(o.val(le, "LE", s) for s, _ in sim.pulses(0, wave))
        out[title] = (n, able, seen, naive)
        print(f"{title}: {n} 通り。開いた後に T0_n↓ がある {able}、T0_n↓ で IR_OPEN が H {seen}（221 の前半の起動で見ると {naive}）")
    n, able, seen, naive = out["正常"]
    assert seen == 0 and naive > 0                    # 正常では誤って働かない。221 の起動を時計にすると、T0 でのリセットや投入で誤って働く
    for title in list(cases)[1:]:
        n, able, seen, _ = out[title]
        assert seen == able > 0, title                # 機会があれば、最初の T0_n↓ で必ず気づく
    return out


def tally():
    now = sum(r[0] == "U" for r in o.q55.devices(o.build("pmem")))
    print(f"\n|働き|IC|SRAM と同じ板|数え方|\n|---|---:|---:|---|\n|いまの pmem（IR を開く案）|{now}|{now}|増やす前|")
    rng = lambda a: str(a[0]) if a[0] == a[1] else f"{a[0]}〜{a[1]}"
    for name, total, same, how in BLOCKS: print(f"|{name}|{rng(total)}|{rng(same)}|{how}|")
    add = [tuple(sum(b[k][i] for b in BLOCKS) for i in (0, 1)) for k in (1, 2)]
    print(f"|**足す分の合計**|**{rng(add[0])}**|**{rng(add[1])}**||")
    for name, total, same, how in EXTRA: print(f"|{name}。比較用の形|{rng(total)}|{rng(same)}|{how}|")
    more = [tuple(add[k][i] + sum(b[k + 1][i] for b in EXTRA) for i in (0, 1)) for k in (0, 1)]
    print(f"|**比較用の形も入れた合計**|**{rng(more[0])}**|**{rng(more[1])}**|上の 3 行は採用していない。12/28 の比較用|")
    least = sum(b[2][0] for b in BLOCKS[:2])
    mm = lambda n: f"{CARD[0]} × {n * TIGHT / CARD[0]:.0f} mm"
    print(f"\npmem の空きは約 {FREE} 個ぶん。SRAM と同じ板に足す数は、最終段の残りと保持・照合だけで {least} 個（詰めて {mm(least)}）、"
          f"受ける側と復旧記録も同じ板なら {rng(add[1])} 個（詰めて {mm(add[1][0])}〜{mm(add[1][1])}）。カードは {CARD[0]} × {CARD[1]} mm、奥行きの限りは 135 mm")
    assert least > FREE
    return add


if __name__ == "__main__":
    spare = list(inventory())
    assert spare == [["X2.11"], []]                   # 最終段の空きは OR 1 個だけ、pmem の U11〜U14 に空きは無い
    old_arm(); stuck_open(); tally()
