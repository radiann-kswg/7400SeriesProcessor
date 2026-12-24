"""ローダの電源電流を、いまの配線（card.json）の部品で数える（机上）。共通部（U1〜U20）と、書込みの手順（U21〜U37。書込みロック付き EEPROM の案だけ）を分ける。
資料の最大の値の足し算で、実測ではない。「仮定」と書いた値は、資料の頁を見ていない。16 進表示は別の基板で、その下書きの値を引く。
使い方: リポジトリ直下で  python -B work-in-progress/2026-12-23_loader/check_power.py
fight を付けると、線 1 本の固着（check_loader.py の故障の試験と同じ並び）で、線の上で 2 つの出力が逆を出し続ける場合と、細切れにぶつかる時間の合計を模型で数える（約 9 分）。
sram を付けると、記憶を SRAM のままにする案（案 A）でローダの基板に載る IC と電流を数える（数えただけ。3 回送る手順は描いていない）。"""
import random, runpy, sys
from multiprocessing import Pool
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import check_loader
from check_hold import DEPS          # 出力の足の表（模型の論理と突き合わせてある）
from sim_loader import CARD, Sim

FRAME = runpy.run_path(str(HERE.parent / "2026-12-22_slot_budget/power_recount.py"))
VCC = 5.25
TOL = 0.95                           # 抵抗は −5 % まで（仮定。card.json の値に誤差の指定は無い）
VF_MIN = 1.6                         # LED の順電圧の下の仮定（型番未定）

# ---- 資料の値 [mA]
ICC_LS = {"SN74LS156N": (10, "SDLS057 p.7"), "SN74LS193N": (34, "SDLS074 p.8")}       # ICC の最大。どちらも頁を目で見た（2026-12-23）
ICC_CMOS = 0.08                      # CMOS の IC 1 個の静止の電流。SN74HCT273（SCLS068H p.5）・SN74HCT541（SCLS306E p.5）で見た値を、ほかの HC・HCT・AHCT・ACT にも当てた（仮定）
DICC = {"AHCT": 1.5, "HCT": 2.9}     # TTL の電圧が来た入力 1 本の増分。SCLS068H p.5・SCLS306E p.5（HCT）、SCLS269Q p.5・SCLS233S p.5（AHCT）。型番未定の IC にも同じ値を当てた
# TTL の電圧になる線。H が電源まで上がらない（LS の出力、J12 の先）か、L が 0.5 V まで上がる（LS のオープンコレクタ）
TTL_H = {**{f"LC{i}": "U18（LS193）の出力" for i in range(4, 8)}, "RUN": "本体の出力（J12。系統は未確認で、TTL と置いた）",
         **{f"PD{i}": "記憶の出力（J12。H は 2.4 V 以上）" for i in range(16)}}
TTL_L = {**{f"COL{i}": "キーを通った U4（LS156）の L" for i in range(4)}, "ROW6_n": "U4（LS156）の L", "ROW7_n": "U4（LS156）の L"}
STATES = ("停止（READ の位置）", "実行中", "書込み中")
RUN_SW = FRAME["RUN_SW"]             # RUN_SW の出力に流れ続ける分（LOADER.md 4.3 節）
PD_H = 0.031                         # PD 1 本へ出す H の電流（check_lbuf.py の PD_H）
# 16 進表示の基板の上限と、状態ごとの値（../2026-12-22_hex_view2/DESIGN.md 7 章、check_drive.py。main 549553b、審査待ち）。
# 読出しは点灯＋PD 16 本が TTL の H、実行中は消灯＋PD・LA が TTL の H、書込み中はローダが CMOS の電圧で出すので増分なし
HEX, HEX_BY = 107, dict(zip(STATES, (153, 114, 107)))
# 動く分の上限の置き方（仮定）: IC 1 個の中の容量 100 pF、出力 1 本の負荷 50 pF が、どれも 32.768 kHz で動く
CPD, CL, F = 100e-12, 50e-12, 32768
I_FIGHT, T_FIGHT = 50, 79e-9         # PD の受け渡しで 2 つの出力が逆を出したときの 1 本の電流 [mA]（仮定。資料に値は無い）と、模型で出た重なりの最長（check_loader.py、種 1〜12）


def family(dev):
    return next((f for f in ("AHCT", "ACT", "HCT", "LS", "HC") if f in dev), None)


def chips():
    ics = [c for c in CARD["components"] if "part" in c]
    assert [c["ref"] for c in ics] == [f"U{i}" for i in range(1, 38)]
    return ics


def build(groups):
    """組ごとの項目の表と、TTL の電圧が来る入力の一覧。組の名前は「共通部」と「書込みの手順」（LED と引上げをこの名前に付ける）"""
    two = {c["ref"]: c for c in CARD["components"] if "part" not in c}
    items, hits = [], []                          # (組, 項目, mA, 流れる状態（None は全部）, 走査の中の場所（同時に起きないものを分ける）)

    def add(grp, label, ma, when=None, slot=None): items.append((grp, label, ma, when, slot))

    def dicc(part, nets):
        n = 0
        for c in part:
            for k, net in c["pins"].items():
                if net not in nets or int(k) in DEPS[c["part"]]: continue
                fam = family(c["device"])
                if fam == "LS": continue                    # LS の入力は TTL の電圧を前提にした入力
                assert fam in DICC, (c["ref"], k, net, "TTL の電圧を、TTL 入力でない IC が受けている")
                n += DICC[fam]; hits.append((nets[net], f"{c['ref']}.{k} {net}", fam))
        return n

    led = lambda r: (VCC - VF_MIN) / (float(two[r]["value"].split("k")[0]) * TOL)
    pull = lambda r: VCC / (float(two[r]["value"][:-1]) * TOL)
    assert all(two[r]["value"].startswith("1k") for r in ("RN1", "RN2", "R16", "R17", "R18")) and two["R10"]["value"] == "4.7k" and two["R4"]["value"] == "10k"
    pick = lambda nets, *names: {n: w for n, w in nets.items() if n.startswith(names)}
    for grp, part in groups.items():
        add(grp, "LS の IC（U4・U18）", sum(ICC_LS[c["device"]][0] for c in part if c["device"] in ICC_LS))
        add(grp, "CMOS の IC の静止の電流", ICC_CMOS * sum(c["device"] not in ICC_LS for c in part))
        add(grp, "入力の増分: U18（LS193）の出力を受ける入力", dicc(part, pick(TTL_H, "LC")))
        add(grp, "入力の増分: 本体の RUN を受ける入力", dicc(part, pick(TTL_H, "RUN")))
        add(grp, "入力の増分: 記憶が出している PD を受ける入力", dicc(part, pick(TTL_H, "PD")))
        add(grp, "入力の増分: キーの列（1 行の 4 個を押した間）", dicc(part, pick(TTL_L, "COL")), slot="キー")
        add(grp, "入力の増分: 周の終わりの行（ROW6_n か ROW7_n の多い方）", max(dicc(part, pick(TTL_L, r)) for r in ("ROW6", "ROW7")), slot="周の終わり")
        add(grp, "動く分（仮定の上限）", (len(part) * CPD + sum(len(DEPS[c["part"]]) for c in part) * CL) * VCC * F * 1e3)
    add("共通部", "LED: 入力語 16 灯", 16 * led("RN1"))
    add("書込みの手順", "LED: 異常・書込み中・一致の 3 灯", 3 * led("R16"))
    add("共通部", "列の引上げ 4 本（1 行の 4 個を押した間）", 4 * pull("R10"), slot="キー")
    add("共通部", "行の引上げ（ROW6_n か ROW7_n の片方）", pull("R14"), slot="周の終わり")
    add("共通部", "スイッチと J12 の引上げ（RUN_K、READ か WRITE の片方、RUN、LBUF_n が L）", 4 * pull("R4"))
    add("共通部", "RUN_SW の出力", RUN_SW, when=STATES[1:2])
    add("共通部", "PD へ出す H（16 本）", 16 * PD_H, when=STATES[2:])
    return items, hits


def at(items, state, grps):
    mine = [(ma, sl) for g, _, ma, w, sl in items if g in grps and (w is None or state in w)]
    return sum(ma for ma, sl in mine if not sl) + max(sum(ma for ma, sl in mine if sl == k) for k in ("キー", "周の終わり"))


def main():
    ics = chips()
    groups = {"共通部": ics[:20], "書込みの手順": ics[20:]}
    items, hits = build(groups)
    print("TTL の電圧が来る入力（1 本ごとに HCT 2.9 mA、AHCT 1.5 mA。資料の条件は「1 本が 0.5 V か 2.4 V」で、L の側だけの値は無いので同じ値を当てた）")
    seen = {}
    for why, pin, fam in hits: seen.setdefault((why, fam), []).append(pin)
    for (why, fam), pins in sorted(seen.items()): print(f"  {fam} {len(pins)} 本 ← {why}: {' '.join(pins)}")

    print("\n| 項目 | 共通部（U1〜U20）mA | 書込みの手順（U21〜U37）mA | 流れるとき |\n|---|---:|---:|---|")
    labels = list(dict.fromkeys(l for _, l, ma, _, _ in items if ma))
    val = lambda g, l: sum(ma for grp, lab, ma, _, _ in items if grp == g and lab == l)
    note = {l: "・".join(w) if w else f"走査の {sl} の間" if sl else "いつも" for _, l, _, w, sl in items}
    for l in labels: print(f"| {l} | {val('共通部', l):.1f} | {val('書込みの手順', l):.1f} | {note[l]} |")
    tot = {g: sum(ma for grp, _, ma, _, _ in items if grp == g) for g in groups}
    print(f"| **単純な和** | **{tot['共通部']:.1f}** | **{tot['書込みの手順']:.1f}** | 同時には起きないものも足した |")

    hd, hf = FRAME["HEX_DICC"], FRAME["HEX_FAULT"]
    print(f"\n16 進表示の基板（別の板）: 上限 {HEX} mA、TTL の H を受ける入力の増分 {hd:.1f} mA、故障 1 つ（2 組の 574 が逆の値を出し続ける）{hf} mA")
    print("| 組み合わせ | 数え方 | ローダの基板 | ＋16 進表示 | ＋表示の故障 | 仮の値 500 mA の残り |\n|---|---|---:|---:|---:|---:|")
    worst = {}
    for name, grps in (("共通部だけ（SRAM のまま）", ("共通部",)), ("共通部＋書込みの手順（EEPROM の案）", tuple(groups))):
        t = sum(tot[g] for g in grps)
        rows = [("単純な和", t, t + HEX + hd)] + [(st, at(items, st, grps), at(items, st, grps) + HEX_BY[st]) for st in STATES]
        for how, a, b in rows: print(f"| {name} | {how} | {a:.0f} | {b:.0f} | {b + hf:.0f} | {500 - b - hf:.0f} |")
        worst[name] = (rows[0][2] + hf, max(b for _, _, b in rows[1:]) + hf)
    old = FRAME["LOADER_LS"]
    print(f"前の数え方（docs/design/LOADER.md 1 章の候補を全部 LS の上限で。IC {sum(n for n, _, _ in old.values())} 個で {sum(n * ma for n, ma, _ in old.values()):.1f} mA。"
          "LBUF と 273 だけ CMOS に置き換え）は、同じ並びで 356／426／485 mA だった。部品の集まりが違うので、差をそのまま余りとは読まない。")

    q = 16 * I_FIGHT * T_FIGHT * 1e6             # 1 回の重なりの電荷 [nC]（mA × s × 1e6）
    print(f"\nPD の受け渡しの重なり（ふだん）: 模型で最長 {T_FIGHT*1e9:.0f} ns。16 本が {I_FIGHT} mA ずつ（仮定）なら 1 回 {q:.0f} nC で、1 周（7.8 ms）に 8 回あっても平均 {8*q*1e-9/7.8e-3*1e3:.2f} mA。"
          f"瞬間の {16*I_FIGHT/1000:.1f} A は IC の横の 0.1 µF が持つ（2 個で受けると {q/200:.2f} V 下がる）。")
    print("数えていないもの: U1（4060）の発振の段の電流（資料に値が無い）、LA・LOE_n・PWE_n の先の入力へ出す電流、J12・J13 の配線の降下、"
          "許可の線が固着したときに、ローダが書く区間の中で PD がぶつかる分（1 回 244 µs 以下。電流を抑える抵抗をまだ入れていない）。")
    bad = [f"{k}: {how} {v:.0f} mA" for k, vs in worst.items() for how, v in zip(("単純な和", "状態ごとの最大"), vs) if v > 500]
    print(f"\n外れ {len(bad)} 件", bad or "")
    return bool(bad)


# ---- SRAM の案（案 A）のローダ。EEPROM の案の手順（U21〜U37）のうち、記憶の種類によらない働きの IC だけを残した仮の分け方。手順そのものは描いていない
SRAM_KEEP = {"U21": "書く回の番号と待ちの数え", "U22": "書込み中と異常の記憶（異常の保持と、LED での通知の元）", "U23": "書く区間と読み返す区間", "U24": "AND（FZ_n・RDY2 ほか）",
             "U25": "PWE_n と出力の許可", "U26": "書く回の番号と終わりの合図", "U30": "OR（RUNX ほか）"}
SRAM_BACK = {"U35": "読み返しと入力語の比較、下位", "U36": "同、上位"}        # 案 A の表では読戻しの比較は pmem の側（../2026-12-22_order/stack_check.md）。ローダにも残す場合だけ数える
SRAM_DROP = {"U27": "解錠の区間の合図", "U28": "番地の切替、下位", "U29": "同、上位", "U31": "解錠の型、下位", "U32": "同、上位", "U33": "印、下位", "U34": "印、上位", "U37": "読み返しと印の比較"}
SEND_ICS, SEND_OUT, SEND_LC = 12, 48, 8     # 3 回送る値（元・補数・1 bit 回した値）を作る側: XOR 6 と 2 入力の切替 6（../2026-12-23_pmem_sdp/plan_a.py の「送る側」）。出力 48 本。
                                            # U18（LS193）の出す LC4..7 を受ける入力は、1 bit につき XOR と隣の bit の切替の 2 本と置いた（仮定）


def sram():
    ics = chips()
    assert {c["ref"] for c in ics[20:]} == set(SRAM_KEEP) | set(SRAM_BACK) | set(SRAM_DROP)
    tot = lambda part: sum(ma for g, _, ma, _, _ in build({"共通部": ics[:20], "書込みの手順": part})[0] if g == "書込みの手順")
    common = sum(ma for g, _, ma, _, _ in build({"共通部": ics[:20], "書込みの手順": []})[0] if g == "共通部")
    keep = [c for c in ics[20:] if c["ref"] in SRAM_KEEP]
    back = [c for c in ics[20:] if c["ref"] in SRAM_BACK]
    t_keep, t_back, t_all = tot(keep), tot(keep + back) - tot(keep), tot(ics[20:])
    send = SEND_ICS * ICC_CMOS + (SEND_ICS * CPD + SEND_OUT * CL) * VCC * F * 1e3 + SEND_LC * DICC["HCT"]
    hd, hf = FRAME["HEX_DICC"], FRAME["HEX_FAULT"]
    print("SRAM の案（案 A）でローダの基板に載る分（数えただけ。3 回送る手順と、pmem との手順の線は描いていない。電源 5.25 V、資料の最大の足し算）")
    print("| まとまり | IC | 単純な和 mA | 中身 |\n|---|---:|---:|---|")
    print(f"| 共通部 | 20 | {common:.1f} | U1〜U20 |")
    print(f"| 手順のうち、記憶の種類によらない分 | {len(keep)} | {t_keep:.1f} | {'、'.join(f'{k}（{v}）' for k, v in SRAM_KEEP.items())}。LED 3 灯を含む |")
    print(f"| 読み返しと入力語の比較（ローダにも残す場合） | {len(back)} | {t_back:.1f} | U35・U36。記憶が出している PD を受ける入力 16 本の増分を含む |")
    print(f"| 3 回送る値を作る（送る側） | {SEND_ICS} | {send:.1f} | XOR 6、2 入力の切替 6（HCT 級と仮定）。U18 の出力を受ける入力 {SEND_LC} 本の増分 {SEND_LC * DICC['HCT']:.1f} mA を含む（仮定） |")
    lo, hi = common + t_keep + send, common + t_keep + t_back + send
    n = 20 + len(keep) + SEND_ICS
    print(f"| **SRAM の案の合計** | **{n}〜{n + len(back)}** | **{lo:.0f}〜{hi:.0f}** | ＋16 進表示 {lo + HEX + hd:.0f}〜{hi + HEX + hd:.0f}、＋表示の故障 1 つ {lo + HEX + hd + hf:.0f}〜{hi + HEX + hd + hf:.0f}（仮の値 500 mA） |")
    print(f"| EEPROM の案（いまの下書き） | 37 | {common + t_all:.0f} | ＋16 進表示 {common + t_all + HEX + hd:.0f}、＋表示の故障 1 つ {common + t_all + HEX + hd + hf:.0f} |")
    print(f"SRAM の案で要らない IC（{len(SRAM_DROP)} 個）: {'、'.join(f'{k}（{v}）' for k, v in SRAM_DROP.items())}")
    print("数えていないもの: 3 回送る順を進める回路の増分（U21・U26 の数えで足りるかは未確認）、pmem から返る線（保持・切離しの成立、処理中、完了の可否、異常）を受ける入力、"
          "pmem の側に足す IC（../2026-12-23_pmem_sdp/plan_a.py）、復旧記録（D107）の保持電源の側の電流。")
    return 0


class Keep(Sim):
    last = None

    def __init__(s, *a, **k): Keep.last = s; super().__init__(*a, **k)


def fight(job):
    """1 本を固定して 1 語を書く間に、1 ms 以上ぶつかり続けた線と、ぶつかった時間の合計が 1 ms 以上の線（細切れに繰り返す場合）。"""
    check_loader.Sim = Keep
    kind, _ = check_loader.stuck(job)
    s = Keep.last
    dur, tot = dict(s.fight), dict(s.clash)
    for n, t in s.bump.items(): dur[n] = max(dur.get(n, 0), s.t - t); tot[n] = tot.get(n, 0) + s.t - t
    return job, kind, sorted(n for n, d in dur.items() if d >= 1_000_000), {n: d for n, d in tot.items() if d >= 1_000_000}


def fights():
    nets = sorted({x for c in CARD["components"] if "part" in c for x in c["pins"].values()} - {"VCC", "GND", "NC", "XI", "XO"})
    late = ["RUNQ", "RUNX", "UOE_n"]; nets = [a for a in nets if a not in late] + late       # check_loader.py と同じ並び、同じ時刻
    r = random.Random(1)
    sets = (("始めから固定", [(a, x, None) for a in nets for x in (0, 1)]), ("途中から固定", [(a, x, r.randint(1, 120) * 1_000_000) for a in nets for x in (0, 1)]))
    with Pool(3) as pool:
        for title, jobs in sets:
            got = sorted(pool.imap_unordered(fight, jobs, chunksize=4), key=lambda g: g[0][:2])
            hit = [g for g in got if g[2]]
            print(f"{title}: {len(jobs)} 通りのうち、1 ms 以上ぶつかり続けた線があるのは {len(hit)} 通り")
            for (a, x, _), k, w, _ in hit:
                pd = [n for n in w if n.startswith("PD")]
                print(f"  {a}={x}（{k}）: PD {len(pd)} 本" + (f"、ほか {' '.join(n for n in w if n not in pd)}" if len(pd) < len(w) else ""))
            rep = [g for g in got if g[3] and not g[2]]
            print(f"  ほかに、細切れのぶつかりの合計が 1 ms 以上の線があるのは {len(rep)} 通り（固定してから 185〜205 ms の間の合計）")
            for (a, x, _), k, _, tot in rep:
                pd = [n for n in tot if n.startswith("PD")]
                print(f"  {a}={x}（{k}）: PD {len(pd)} 本、1 本で最長 {max(tot.values()) / 1e6:.1f} ms" + (f"、ほか {' '.join(n for n in tot if n not in pd)}" if len(pd) < len(tot) else ""))
    return 0


if __name__ == "__main__": sys.exit(fights() if "fight" in sys.argv else sram() if "sram" in sys.argv else main())
