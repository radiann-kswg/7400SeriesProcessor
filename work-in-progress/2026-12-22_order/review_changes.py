"""部品番号ごとに保存版と比較案を照合する。発注・型番互換の判定には使わない。"""
import csv
import json
import sys
from collections import Counter

import logic_options
import turnaround

sys.path.insert(0, str(logic_options.WIP / "2026-12-22_min_change"))
import check_latch

# 候補だけがあり、接続を現行図から転用できるか判断できない位置。
SUPPLIES = {"power_entry.U1": "PTN78020WAH", "nixie_iso.U16": "TSR 0.5-2450"}
REROUTE = {
    "nixie_scan.U11": "光入力を直結しない。駆動段分離と桁電流を再検査",
    "nixie_iso.U20": "走査側に移設し、電源断時の逆給電を確認",
    "nixie_iso.U21": "走査側に移設し、BCD と小数点を別途確認",
}
CAUTIONS = {
    "ctrl.U13": "clk.U5 の ACT 化と組で検査。単独では RST_n 過負荷",
    "clk.U5": "ctrl.U13 と RST_n・STOP・起動順を照合",
    "pmem.U3": "下位 8 本の保持。pc ⑦ と D89 を再審査",
    "pmem.U4": "上位 8 本の保持。IR11 負荷と IN 終了を再審査",
}
BOARD = {
    "bsel": "P4 比較。上下の負荷・伝搬・表示電流",
    "io": "IN 解放と OUT 8 のタイミング",
    "pc": "分岐と STOP 時の保持",
    "pmem": "D50・保持電源は別途審査",
    "power_entry": "入口第2案。電源監視・片電源と再配線を確認",
    "nixie_141": "高圧側の絶縁審査待ち",
    "nixie_iso": "絶縁・帰路・二次側電源を確認",
    "nixie_scan": "低圧模擬試験のみ",
    "hex_mux": "元案は hex_view2。入力保持と駆動の切替を確認",
}


def review():
    """端子差は U 部品の局所ネット名で比較。未作図の電源候補は空欄にしない。"""
    options = {r[0]: r for group in logic_options.groups(supply=True).values() for r in group}
    cards = [json.loads(p.read_bytes()) for p in logic_options.card_paths("power_entry2")]
    for card in cards + [logic_options.source()]:
        name = card["card"]
        trial = card
        latch_trial = name in ("clk", "ctrl", "pmem")
        if latch_trial:
            trial = check_latch.build(name)
        elif name == "hex_view2":
            name, trial = "hex_mux", logic_options.variant()
        old, new = turnaround.devices(card), turnaround.devices(trial)
        for ref in sorted((r for r in old.keys() | new.keys() if r.startswith("U")), key=lambda r: int(r[1:])):
            key = name + "." + ref
            a, b = old.get(ref, {}), new.get(ref, {})
            before, after = a.get("device", "追加"), b.get("device", "撤去")
            if key in options and not latch_trial:
                after = options[key][2]
            p, q = a.get("pins", {}), b.get("pins", {})
            changed = " ".join(sorted((i for i in p.keys() | q.keys() if p.get(i) != q.get(i)), key=int))
            note = CAUTIONS.get(key, BOARD.get(name, ""))
            if key in SUPPLIES:
                after, scope, changed = SUPPLIES[key], "保留", "未作図"
            elif key in REROUTE:
                scope, changed, note = "回路・基板変更", "未作図", REROUTE[key]
            elif changed or a.get("part") != b.get("part"):
                scope = "回路・基板変更"
            elif not p or (key in options and options[key][-1] == "完全型番の確認待ち"):
                scope, note = "保留", "完全型番または端子未確認"
            elif before != after:
                scope = "同じ配線で比較"
            else:
                scope = "現行維持"
            yield key, before, after, scope, changed, note


if __name__ == "__main__":
    rows = list(review())
    with open(sys.argv[1], "x", encoding="utf-8-sig", newline="") as stream:
        out = csv.writer(stream)
        out.writerow(["位置", "保存版または元案", "比較候補", "局所配線の区分（未承認）", "変更端子", "注意"])
        out.writerows(rows)
    print(len(rows), dict(Counter(r[3] for r in rows)))
