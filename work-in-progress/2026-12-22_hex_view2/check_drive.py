"""16 進表示の表示部（U1〜U9 と 7 セグメント）の直流の机上計算。資料の表の値だけを使い、配線と実物は見ない。
セグメントの電流、桁の陰極の電流、字形を作るダイオードの段のレベル、引上げた線の立上り、基板の電源電流。
U5・U9（74HC…AP）、U1〜U3（MC・MD の 74HCT240）、U6（CDB417E）は、同じ働きの TI の型番の値で計算している（実型番の資料は未照合）。"""
import json, math
from pathlib import Path
C = json.loads((Path(__file__).resolve().parent / "card.json").read_text(encoding="utf-8"))
P = {c["ref"]: c for c in C["components"]}
def ohm(ref):
    v = P[ref]["value"].split()[0]
    return float(v[:-1]) * 1e3 if v.endswith("k") else float(v)

# 資料の値（頁は 2026-12-23 に目で確かめた）。電圧は V、電流は A
HC541 = dict(voh=3.84, vol=0.33, ioh=6e-3, vil=1.35, io=35e-3, rail=70e-3, icc=80e-6, ci=(3e-12, 10e-12), dt=500e-9)   # SN74HC541 SCLS305E p.4・p.6（4.5 V、−40〜85 ℃）
S7417 = dict(vol=((16e-3, 0.4), (40e-3, 0.7)), iol=40e-3, iil=1.6e-3, icch=41e-3, vcc=(4.75, 5.25))             # SN7417 SDLS032H p.4・p.5（0〜70 ℃）
HC154 = dict(vol=0.33, iol=4e-3, vih=3.15, vil=1.35, io=25e-3, icc=80e-6, ci=(3e-12, 10e-12), dt=500e-9)       # CD74HC154 SCHS152D p.3（入力の容量は HC138 と同じと置いた）
HC138 = dict(voh=3.84, vol=0.33, iol=4e-3, icc=80e-6)                                                         # SN74HC138 SCLS107G p.6
HC163 = dict(icc=80e-6)                                                                                       # SN74HC163 SCLS298D p.7
HCT240 = dict(voh=3.84, vol=0.33, iol=6e-3, icc=80e-6)                                                        # SN74HCT240 SCLS174H p.5
HC14 = dict(vtp=(1.55, 2.5, 3.13), vtn=(0.9, 1.6, 2.45), hys=(0.4, 0.9, 2.1), icc=20e-6)                      # SN74HC14 SCLS085L p.4〜5（4.5 V）
# 資料で確かめていない値（仮定）。部品を決めたら置き換える
VF_LED = (1.6, 1.9, 2.2)          # 赤の 7 セグメントの順電圧（最小, 代表, 最大）
VF_D = (0.5, 0.6, 1.0)            # 1N4148 の順電圧。1.0 V は 10 mA のときの上限として各社の資料にある値（頁は未目視）
C_D = (1e-12, 4e-12)              # 1N4148 の容量（代表, 最大）。同上。前の版の字形のダイオード
C_D_LIM = 2e-12                   # 字形のダイオードに課す容量の上限（card の値に書いた条件。型番は未定）
C_OFF = (10e-12, 20e-12)          # 切れている 240 の出力 1 本の容量（代表, 最大）。SCLS174H に値が無い
C_WIRE = 10e-12                   # 配線と抵抗アレイの足
TOL = 0.05                        # 抵抗の許容差（個別の抵抗と RN1）
TOL_RN2 = 0.02                    # RN2 に課す許容差（card の値に書いた条件）
VF_FLOOR = 1.2                    # 赤の LED の順電圧がこれを下回ることは無いと置く（仮定）
K = math.log(9)                   # 10〜90 % の時間 = ln 9 × R × C

def seg(vcc, ron, vf, vol, r): return (vcc - vf - vol) / (r + ron)

if __name__ == "__main__":
    bad = 0
    rs = {ohm(f"R{i}") for i in range(11, 18)}; assert len(rs) == 1; r = rs.pop()
    ron = (HC541["voh"] - 4.5) / -HC541["ioh"]              # H の出力の抵抗の上限の目安（4.5 V で 6 mA 流したときの下がりから）
    hi = seg(S7417["vcc"][1], 0, VF_LED[0], 0, r * (1 - TOL))
    typ = seg(5.0, 33, VF_LED[1], 0.25, r)
    lo = seg(S7417["vcc"][0], ron, VF_LED[2], S7417["vol"][1][1], r * (1 + TOL))
    print(f"セグメント 1 本（{r:.0f} Ω）: {1e3*lo:.1f}〜{1e3*hi:.2f} mA、代表 {1e3*typ:.1f} mA。桁の陰極（7 本）: 最大 {7e3*hi:.1f} mA、代表 {7e3*typ:.0f} mA")
    print(f"  限度: U5 の出力の電圧を保証する試験の電流 {1e3*HC541['ioh']:.0f} mA、U5 の電源の足 {1e3*HC541['rail']:.0f} mA（絶対最大定格）、U6 の L の電流 {1e3*S7417['iol']:.0f} mA（推奨の上限）"
          f" → 余り {1e3*(HC541['ioh']-hi):.2f}・{1e3*(HC541['rail']-7*hi):.0f}・{1e3*(S7417['iol']-7*hi):.1f} mA")
    bad += hi > HC541["ioh"] or 7 * hi > S7417["iol"] or 7 * hi > HC541["rail"]
    vf_floor = lambda x: S7417["vcc"][1] - S7417["iol"] * x * (1 - TOL) / 7
    print(f"  U6 の 40 mA に収まる LED の順電圧の下限: {r:.0f} Ω なら {vf_floor(r):.2f} V、680 Ω なら {vf_floor(680):.2f} V（電源 5.25 V、抵抗 −5 %、出力の下がり 0 と置いた隅）")
    bad += vf_floor(r) > VF_FLOOR
    # 点灯の割合。発振は R1 で上がり（点灯）、R2 とダイオードで下がる（消灯）
    r1, r2, c11 = ohm("R1"), ohm("R2"), 10e-9; assert P["C11"]["value"] == "10n"
    duty = []
    for vtp, vtn in ((HC14["vtp"][1], HC14["vtn"][1]), (HC14["vtn"][1] + HC14["hys"][0], HC14["vtn"][1]), (HC14["vtp"][2], HC14["vtp"][2] - HC14["hys"][2])):
        th = r1 * c11 * math.log((4.5 - vtn) / (4.5 - vtp)); tl = r2 * c11 * math.log((vtp - VF_D[1]) / (vtn - VF_D[1]))
        duty.append((th / (th + tl), 8 * (th + tl)))
    d0 = duty[0][0] / 8
    print(f"点灯の割合: 1 区間のうち {100*min(d for d, _ in duty):.0f}〜{100*max(d for d, _ in duty):.0f} %、8 区間のうち 1 区間。1 本の平均は瞬時値の {100*d0:.1f} % で、代表 {1e3*typ*d0:.2f} mA、最小 {1e3*lo*min(d for d, _ in duty)/8:.2f} mA。"
          f"一巡 {1e3*min(t for _, t in duty):.1f}〜{1e3*max(t for _, t in duty):.1f} ms（{1/max(t for _, t in duty):.0f}〜{1/min(t for _, t in duty):.0f} Hz）")
    # 字形を作る段: HX の線が L のとき、ダイオードを通して S の線を引き下げる。S の H は RN2 が作る
    rn2, rn1 = ohm("RN2"), ohm("RN1")
    dio = [c for c in C["components"] if c.get("kind") == "DIODE" and c["pins"]["1"].startswith("HX")]
    per_hx = {}; per_s = {}
    for c in dio: per_hx[c["pins"]["1"]] = per_hx.get(c["pins"]["1"], 0) + 1; per_s[c["pins"]["2"]] = per_s.get(c["pins"]["2"], 0) + 1
    assert len(dio) == 34 and set(per_s) == {f"S{x}" for x in "ABCDEFG"}
    u4 = set(P["U4"]["pins"].values()); copy = P["U5"]["pins"]["11"]; assert P["U5"]["pins"]["9"] == "HX1_n" and set(per_hx) <= u4 | {copy}
    worst = max((k for k in per_hx if k in u4), key=per_hx.get); n = per_hx[worst]
    assert "±2%" in P["RN2"]["value"] and all("2 pF 以下" in c["value"] for c in dio)
    i_d = 5.25 / (rn2 * (1 - TOL_RN2)); i_hx = n * i_d      # ダイオードの順電圧と出力の L を 0 と置いた上限
    s_low = HC154["vol"] + VF_D[2]
    print(f"字形の段（RN2 {rn2:.0f} Ω ±{100*TOL_RN2:.0f} %）: ダイオード 1 本 ≤ {1e3*i_d:.2f} mA（順電圧を 0 と置いた上限）。U4 の出力でいちばん多い {worst} は {n} 本で ≤ {1e3*i_hx:.2f} mA（U4 の試験の電流 {1e3*HC154['iol']:.0f} mA、絶対最大定格 {1e3*HC154['io']:.0f} mA）")
    print(f"  1 の字形は HX1_n が {per_hx['HX1_n']} 本、U5 の 8 回路目の写し {copy} が {per_hx[copy]} 本（≤ {1e3*per_hx[copy]*i_d:.2f} mA。U5 の試験の電流 {1e3*HC541['ioh']:.0f} mA、L は {HC541['vol']} V 以下）")
    print(f"  {worst} の電流が U4 の試験の電流に収まるのは、誤差を入れた抵抗の下限が {n * 5.25 / HC154['iol']:.0f} Ω 以上のとき。いまの下限は {rn2 * (1 - TOL_RN2):.0f} Ω。写しを使わずに 5 本を 1 本で引くなら {5 * 5.25 / HC154['iol']:.1f} Ω 以上が要る")
    bad += per_hx[copy] * i_d > HC541["ioh"] or HC541["vol"] > HC154["vol"]
    print(f"  S の線の L ≤ {s_low:.2f} V（U4 の L {HC154['vol']} V ＋ ダイオード {VF_D[2]} V と置いた上限）、代表 {0.2 + VF_D[1]:.1f} V。U5 の L の入力の上限は {HC541['vil']} V（4.5 V）。余り {HC541['vil'] - s_low:.2f} V、代表 {HC541['vil'] - 0.2 - VF_D[1]:.2f} V")
    bad += i_hx > HC154["iol"] or s_low > HC541["vil"]
    # 引上げた線の立上り。合否は、抵抗の誤差の上側と容量の最大で見る（代表の値だけで合格にしない）
    n_s = max(per_s.values()); room = {}
    for name, rr, tol, cs, lim in (("S の線（RN2）", rn2, TOL_RN2, (HC541["ci"][0] + n_s * C_D[0] + C_WIRE, HC541["ci"][1] + n_s * C_D_LIM + C_WIRE), HC541["dt"]),
                                   ("NB の線（RN1）", rn1, TOL, tuple(ci + 6 * co + C_WIRE for ci, co in zip(HC154["ci"], C_OFF)), HC154["dt"])):
        t = (K * rr * cs[0], K * rr * (1 + tol) * cs[1]); room[name] = lim / (K * rr * (1 + tol))
        print(f"{name} {rr:.0f} Ω ±{100*tol:.0f} %: 容量 {1e12*cs[0]:.0f}〜{1e12*cs[1]:.0f} pF（代表〜最大）で、立上り（10〜90 %）は代表 {1e9*t[0]:.0f} ns、上限 {1e9*t[1]:.1f} ns。"
              f"受ける IC の入力の遷移時間の上限 {1e9*lim:.0f} ns、余り {1e9*(lim - t[1]):.1f} ns。収まる容量は {1e12*room[name]:.1f} pF まで")
        bad += t[1] > lim
    fixed = HC541["ci"][1] + n_s * C_D_LIM
    print(f"  S の線の容量の内訳（最大）: U5 の入力 {1e12*HC541['ci'][1]:.0f} pF、ダイオード {n_s} 本 × {1e12*C_D_LIM:.0f} pF、配線 {1e12*C_WIRE:.0f} pF（仮定）。配線に使えるのは {1e12*(room['S の線（RN2）'] - fixed):.1f} pF まで")
    # 前の版の部品（1N4148 の最大 4 pF、抵抗 ±5 %）では、抵抗の値をどう選んでも両立しない
    c_old = HC541["ci"][1] + n_s * C_D[1] + C_WIRE
    lo_old = 5 * (5.25 - VF_D[0]) / HC154["iol"] / (1 - TOL); hi_old = HC541["dt"] / (K * c_old) / (1 + TOL)
    print(f"  前の版（1N4148 の最大 {1e12*C_D[1]:.0f} pF で {1e12*c_old:.0f} pF、抵抗 ±5 %）: 6.8 kΩ の立上りの上限は {1e9*K*6800*(1+TOL)*c_old:.1f} ns。5 本を 1 本で引くと、電流から要る値は {lo_old:.0f} Ω 以上、立上りから要る値は {hi_old:.0f} Ω 以下で、両立しない")
    assert lo_old > hi_old
    i_nb = 5.25 / (rn1 * (1 - TOL))
    print(f"  NB の線を 240 が L に引く電流 ≤ {1e3*i_nb:.1f} mA（試験の電流 {1e3*HCT240['iol']:.0f} mA）。L は {HCT240['vol']} V 以下で、U4 の L の入力の上限 {HC154['vil']} V に対して余り {HC154['vil'] - HCT240['vol']:.2f} V")
    bad += i_nb > HCT240["iol"]
    # U8 → U6 の入力と 240 の許可
    print(f"U8 が桁の線 1 本を L に引く電流: U6 の入力 {1e3*S7417['iil']} mA（試験の電流 {1e3*HC138['iol']:.0f} mA）。L {HC138['vol']} V ≤ 0.8 V、H {HC138['voh']} V ≥ 2 V")
    bad += S7417["iil"] > HC138["iol"]
    # 電源電流（5.25 V。点灯中の瞬時の最大）
    cmos = 3 * HCT240["icc"] + HC154["icc"] + HC541["icc"] + HC163["icc"] + HC138["icc"] + HC14["icc"] + 6 * 80e-6
    items = [("U6（出力が全部 H のとき）", S7417["icch"]), ("セグメント 7 本（8 を出す）", 7 * hi), ("RN1（F を出す。4 本とも L）", 4 * i_nb), ("RN2（1 を出す。5 本が L）", (per_hx["HX1_n"] + per_hx[copy]) * i_d),
             ("R3（RUN が L）", 5.25 / (ohm("R3") * (1 - TOL))), ("CMOS の静止分（14 個）と発振", cmos + 1e-3),
             ("J2 の引下げ（ローダの出力から流れる）", 3 * 5.25 / 1e4 + 16 * 5.25 / 47e3)]
    tot = sum(v for _, v in items)
    print("電源電流の上限（5.25 V、点灯中の瞬時値。同時には起きない最大どうしの和）: " + "、".join(f"{k} {1e3*v:.1f}" for k, v in items) + f" → 計 {1e3*tot:.0f} mA")
    print(f"  J12 の PD 16 本が TTL レベルの H（2.4 V）に留まる読出しでは ＋46.4 mA で {1e3*tot + 46.4:.0f} mA。実行中は消灯で、LA も数えて 69.6 mA を足し {1e3*(S7417['icch'] + i_d + cmos + 1e-3) + 69.6:.0f} mA（check_time.py）")
    raise SystemExit(bad)
