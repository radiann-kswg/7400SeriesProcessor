"""16 進表示の保持の段の時間の机上計算。資料の表の値だけを使い、配線の遅れと実物は見ない。
574 の 2 組（U11・U12 と U13・U14）の出力の重なり、SHOW の前後に要る時間、重なりのときの電流の目安。"""
import json
from pathlib import Path
# 値は ns。資料は TI。HCT は 4.5 V・−40〜85 ℃、AHCT は 5 V ±0.5 V・−40〜85 ℃、どちらも CL = 50 pF。最小値が無い所は 0 と置く
F574 = {   # CLK→Q、OE→出す、OE→切る（最小, 代表, 最大）、tsu、th、tw
    "HCT": dict(q=(0, 30, 45), en=(0, 26, 38), dis=(0, 23, 38), su=25, h=5, w=20),          # SCLS177H p.5
    "AHCT": dict(q=(1, 7, 12), en=(1, 6, 12.5), dis=(1, 7, 11.5), su=3.5, h=1.5, w=5.5)}    # SCLS245N p.5〜6（時間の表は LE と書いてある）
F74 = {    # CLK→Q か Q の反転
    "HCT": dict(q=(0, 20, 35), su=15, h=0, w=23),        # SCLS169G p.5〜6
    "AHCT": dict(q=(1, 6.3, 10), su=5, h=0, w=5)}        # SCLS263R p.5〜6
F273 = {"HCT": dict(su=25, h=0, w=25), "AHCT": dict(su=5, h=0, w=6.5)}                       # SCLS068H p.5、SCLS375G p.5
HC14 = dict(pd=(0, 12, 31), vtp=3.13)                    # SCLS085L p.5〜6。基板の U9 は 74HC14AP で、その資料は未照合
# 出力の抵抗の目安（保証値ではない）。資料の VOH・VOL を電流で割った値: (P 側, N 側) の小さい側と大きい側。
# 小さい側は、HCT が 25 ℃ の代表値、AHCT が 25 ℃ の保証値（代表値が資料に無い）。AHCT の電流の目安は小さめに出る
RON = {"HCT": ((33, 28), (110, 55)), "AHCT": ((70, 45), (87.5, 55))}
VCC, CDEC, WIDTH = 5.5, 100e-9, 30500                    # 電源の上限、IC ごとのコンデンサ、ローダの SHOW の幅
RSER, CHD = 1500, 40e-12                                 # U13・U14 の出力の直列抵抗（R21〜R36）、HD 1 本の容量（仮定。240 の入力 10 pF までと 574 の出力と配線）
# 絶対最大定格: (出力 1 本, 電源と GND)。試験の電流: 出力の電圧を保証する条件。SCLS177H p.4・p.5、SCLS245N p.4・p.5
LIMIT = {"HCT": dict(io=35e-3, rail=70e-3, test=6e-3), "AHCT": dict(io=25e-3, rail=50e-3, test=8e-3)}
# TTL レベルの入力 1 本で増える電源電流の最大（5.5 V、−40〜85 ℃）。HCT は 0.5 V か 2.4 V、AHCT は 3.4 V の入力での値（2.4 V の値は資料に無い）
DICC = {"HCT": 2.9e-3, "AHCT": 1.5e-3}                   # 574 と 273 で同じ。SCLS177H p.5・SCLS068H p.5、SCLS245N p.5・SCLS375G p.5

def overlap(a, b):
    """WR が前回と違う SHOW で、片方の組が切れる前にもう片方が出している時間の上限と、両方が切れている時間の上限。"""
    f, g = F574[a], F74[b]
    skew = g["q"][2] - g["q"][0]
    return f["dis"][2] - f["en"][0] + skew, f["en"][2] - f["dis"][0] + skew, f["dis"][1] - f["en"][1]

if __name__ == "__main__":
    bad = 0
    for a in F574:
        for b in F74:
            both, none, typ = overlap(a, b)
            lo, hi = (VCC / sum(r) for r in reversed(RON[a]))
            print(f"574 が {a}、U15 が {b}: 重なり ≤ {both} ns、両方切れ ≤ {none} ns、代表値どうし {typ} ns（＋U15 の 2 出力の差）"
                  f" / 直列抵抗が無い場合の 1 本の電流の目安 {1e3*lo:.0f}〜{1e3*hi:.0f} mA、8 本で {CDEC*1e9:.0f} nF が下がる分 ≤ {8*hi*both*1e-9/CDEC:.2f} V")
    d = 2 * HC14["pd"][2]                                # SHOW から SHOW_B まで（U9 の 2 段）。最小は 0 と置く
    for fam in F574:
        su = max(F574[fam]["su"], F74[fam]["su"], F273[fam]["su"]); h = max(F574[fam]["h"], F74[fam]["h"], F273[fam]["h"])
        w = max(F574[fam]["w"], F74[fam]["w"], F273[fam]["w"])
        cover = d + F74[fam]["q"][2] + F574[fam]["dis"][2]
        print(f"{fam}: SHOW の前に要る {su} ns（目標 50）、後に要る {d + h} ns（目標 100）、重なりが終わるまで {cover} ns、SHOW の幅の下限 {w} ns（ローダは {WIDTH} ns）")
        bad += su > 50 or d + h > 100 or w > WIDTH
    print("SHOW の H: HC14 の上側のしきい値の最大", HC14["vtp"], "V。HCT の出力は 4.5 V・−4 mA で 3.84 V 以上（SCLS169G・SCLS068H の表）。余り", round(3.84 - HC14["vtp"], 2), "V")
    card = json.loads((Path(__file__).resolve().parent / "card.json").read_text(encoding="utf-8"))
    ser = [c for c in card["components"] if c.get("kind") == "R" and c["pins"]["1"].startswith("XD")]
    assert len(ser) == 16 and {c["value"] for c in ser} == {"1.5k"} and RSER == 1500, "card.json の直列抵抗と合わない"
    i = VCC / RSER                                       # 2 組が逆の値を出し続けた場合（切替の重なり、U15 の出力の故障）。出力の抵抗は 0 と置く
    print(f"直列 {RSER} Ω: 1 本 ≤ {1e3*i:.1f} mA、IC 1 個（8 本）≤ {8e3*i:.0f} mA、16 本 ≤ {16e3*i:.0f} mA、抵抗 1 本 ≤ {1e3*VCC*i:.0f} mW、"
          f"重なり 73 ns で {CDEC*1e9:.0f} nF が下がる分 ≤ {8*i*73e-9/CDEC*1e3:.2f} mV")
    for fam, m in LIMIT.items():
        print(f"  {fam}574: 絶対最大定格は出力 ±{1e3*m['io']:.0f} mA・電源と GND ±{1e3*m['rail']:.0f} mA、出力の電圧を保証する試験の電流 ±{1e3*m['test']:.0f} mA"
              f" → 余り {1e3*(m['io'] - i):.1f}・{1e3*(m['rail'] - 8*i):.0f}・{1e3*(m['test'] - i):.1f} mA")
        bad += i >= m["test"] or 8 * i >= m["rail"]
    print(f"入力語を出すときの HD の立上り（10〜90 %）≈ {2.2*RSER*CHD*1e9:.0f} ns（HD 1 本を {CHD*1e12:.0f} pF と置いた場合）。HCT の入力の遷移時間の上限は 500 ns（SCLS177H p.4。240 の資料は未照合）")
    bad += 2.2 * RSER * CHD > 500e-9
    ics = {c["ref"]: c for c in card["components"] if "part" in c}
    ttl = {n for u in ("U10", "U11", "U12") for n in ics[u]["pins"].values() if n[:2] in ("LA", "PD") and n[2:].isdigit()}   # J12 から来る線。出す側が TTL なら H は 2.4 V まで下がりうる
    assert len(ttl) == 24
    print(f"J12 の LA・PD が TTL レベルの H のときに増える電源電流の上限: HCT で {len(ttl)} 本 × {1e3*DICC['HCT']} mA = {1e3*len(ttl)*DICC['HCT']:.1f} mA"
          f"（PD の 16 本だけなら {16e3*DICC['HCT']:.1f} mA）。AHCT は 3.4 V の入力で {1e3*len(ttl)*DICC['AHCT']:.0f} mA、2.4 V の値は資料に無い")
    raise SystemExit(bad)
