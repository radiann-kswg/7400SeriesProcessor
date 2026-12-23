"""昇圧を止める回路の下書き（build_stop.py → card.json）の机上計算。高圧の通電・製造は保留。
型番未定の部品（NPN・P チャネル・1N4148・電解コンデンサ）の値は仮定で、資料の頁と照合していない。合格は「この仮定のもとで計算が合う」の意味。"""
import json, sys
from math import exp, log
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "2026-12-23_boost_max1771")]
import check as boost
base = boost.base

PART = {c["ref"]: c for c in json.loads((HERE / "card.json").read_text(encoding="utf-8"))["components"]}
MUL = {"k": 1e3, "M": 1e6, "u": 1e-6, "n": 1e-9}


def val(ref, side=0):
    """card.json の値。side = -1 / +1 で公差の端（抵抗は 1% の表記があれば 1%、無ければ 5%。極性つきのコンデンサは 20%）。"""
    text = PART[ref]["value"]; head = text.split()[0]
    x = float(head[:-1]) * MUL[head[-1]] if head[-1] in MUL else float(head)
    t = .20 if PART[ref]["kind"] == "CP" else .01 if "1%" in text else .05
    return x * (1 + side * t)


def rated(ref): return float(PART[ref]["value"].split()[1].rstrip("V"))
def leak(ref): return .01 * val(ref) * 1e6 * rated(ref) * 1e-6     # アルミ電解の漏れ: 0.01 × µF × 定格電圧（µA）と置く
def par(a, b): return a * b / (a + b)


fails = []
def ok(name, cond, note=""):
    print(("  合格   " if cond else "  不合格 ") + name + ("  " + note if note else "")); cond or fails.append(name)


# ---- 仮定（型番未定。資料の頁は未照合）----
VBE_OFF, VBE_ON = .40, .72        # NPN: これ以下なら切れている / これだけあれば数 mA を流せる
HFE, SAT, BETA = 70, .25, 10      # hFE の下限、飽和電圧の上限、そのときの コレクタ ÷ ベース
IS, NVT = 2.52e-9, 1.752 * .02585 # 1N4148 の式の係数（広く使われている SPICE モデルの値、25 ℃）
DV = (-.12, .10)                  # その順電圧のずれ: 温度 0〜60 ℃（−2 mV/K）と個体差 ±50 mV と置く
V12C = (11.4, 12.6)               # 一次側の 12 V を ±5% と置く（出どころは未確認）
RPU = (9.5e3, 10e3, 10.5e3)       # モジュールの端子台に付ける 10 kΩ ±5%（基板の外）
IDSS = 250e-6                     # Q21 が切れているときの漏れの上限
PS1_START = .1                    # PS1 の起動 30 ms（代表値か最大かの表記なし）を 0.1 秒と多めに置く
PS1_EFF, PS1_LIM = .89, 1.5       # THM 6-1212 の効率と電流の制限（どちらも代表値、資料の文字の写し。頁は目視していない）
# ---- 資料の値 ----
V5S = (4.75, 5.25)                # 7805。元の下書き（nixie_iso/check_iso.py）と同じ
# TL431 の等級: 基準電圧の 25 ℃ の下限・上限と、温度で動く幅 VI(dev) の最大。TI SLVS543S p.9（TL431AC）・p.12（TL431BC）を目視
GRADE = {"TL431AC": (2.470, 2.520, .025), "TL431BC": (2.483, 2.507, .016)}
IREF = 4e-6 + 1.2e-6              # 入力電流の最大: 25 ℃ の 4 µA ＋ 温度で動く幅 1.2 µA（同じ頁）。小さい側は 0 と置く
U17 = next(g for g in GRADE if PART["U17"]["device"].startswith(g))
VREF = (GRADE[U17][0] - GRADE[U17][2], GRADE[U17][1] + GRADE[U17][2])     # 温度の分を両側に足した幅
VOH, IOZH = 2.5, 10e-6            # SN74ABT240A。TI SCBS098I p.3 を目視（VCC 4.5 V・−3 mA、出力が切のとき）
SHDN_L, SHDN_H = .4, 1.6          # MAX1771 の止める線のしきい値。Codex の読み（独立の目視なし）
V12S = (base.MIN12, base.MAX12)   # PS1 の出力。boost_max1771 と同じ


def trip_of(grade, r51, r52):
    """監視が正常と見る下限の幅。r51・r52 は（公称、誤差）。基準電圧は温度の分を両側に、入力電流は 0〜IREF。"""
    lo, hi, dev = GRADE[grade]; (a, ta), (b, tb) = r51, r52
    return (lo - dev) * (1 + a * (1 - ta) / (b * (1 + tb))), (hi + dev) * (1 + a * (1 + ta) / (b * (1 - tb))) + IREF * a * (1 + ta)


def stop_line():
    print("1. 止める線（二次側。5 V があるときだけ L に引く）")
    hi, lo = val("R55", -1), val("R56", 1)
    k = (val("R56", -1) / (val("R56", -1) + val("R55", 1)), lo / (lo + hi))      # 分圧の比の下限と上限
    rth, re = par(val("R55", 1), val("R56", 1)), val("R57", 1)
    ic = V12S[1] / RPU[0]; ib = ic / BETA
    off, on = VBE_OFF / k[1], (VBE_ON + (ic + ib) * re + ib * rth) / k[0]
    trip = (VREF[0] * (1 + val("R51", -1) / val("R52", 1)), VREF[1] * (1 + val("R51", 1) / val("R52", -1)) + IREF * val("R51", 1))
    now = trip_of(U17, (val("R51"), val("R51", 1) / val("R51") - 1), (val("R52"), val("R52", 1) / val("R52") - 1))
    assert max(abs(a - b) for a, b in zip(trip, now)) < 1e-9, (trip, now)
    print(f"  二次側 5 V が {off:.2f} V 以下なら必ず放す。{on:.2f} V 以上なら必ず引く（引く電流 {ic*1e3:.2f} mA）。その間はどちらとも言えない")
    print(f"  監視（U17 = {U17}、R51 {PART['R51']['value']}、R52 {PART['R52']['value']}）が正常と見る下限は {trip[0]:.3f}〜{trip[1]:.3f} V（基準電圧は温度の分を両側に足し、入力電流は 0〜{IREF*1e6:.1f} µA）")
    ok("監視が正常と見ている間は、止める線を必ず引けている", on < trip[0], f"{on:.2f} V < {trip[0]:.3f} V")
    ok("二次側 5 V が規格の内なら、監視は必ず正常と見る", trip[1] < V5S[0], f"{trip[1]:.3f} V < {V5S[0]} V")
    ok("元の下書きの検査の目安より上で切れる", trip[0] > 4.4, f"{trip[0]:.3f} V > 4.4 V")
    print("  比べた組み合わせ（下限〜上限 V。右は 必ず引く・4.4 V・4.75 V までの余り）")
    for name, g, r51, r52 in (("元の値（±1 % の等級、12 kΩ ±1 %）", "TL431AC", (10e3, .01), (12e3, .01)), ("R52 だけ 12.4 kΩ ±1 %", "TL431AC", (10e3, .01), (12.4e3, .01)),
                              ("R52 12.1 kΩ、抵抗を 2 本とも ±0.5 %", "TL431AC", (10e3, .005), (12.1e3, .005)), ("等級だけ ±0.5 % に", "TL431BC", (10e3, .01), (12e3, .01)),
                              ("等級を ±0.5 % に、R52 12.1 kΩ ±1 %", "TL431BC", (10e3, .01), (12.1e3, .01))):
        a, b = trip_of(g, r51, r52)
        print(f"    {name}: {a:.3f}〜{b:.3f}、余り {a-on:+.3f}・{a-4.4:+.3f}・{V5S[0]-b:+.3f}" + ("" if a > max(on, 4.4) and b < V5S[0] else "  ← 外れ"))
    have = (V5S[0] * k[0] - VBE_ON - ic * 1.1 * re) / rth
    low = SAT + (ic + have) * re
    ok("5 V の下限でも Q11 が飽和する", ic / have <= BETA, f"ベース {have*1e3:.2f} mA、コレクタ ÷ ベース = {ic/have:.1f} ≤ {BETA}")
    ok("L の電圧", low <= SHDN_L, f"{low:.2f} V ≤ {SHDN_L} V（飽和電圧 {SAT} V は仮定）")
    short = (V5S[1] * k[1] - .55) / val("R57", -1); watt = V12S[1] * short
    ok("止める線が昇圧の入力に触れても Q11 が持つ", watt <= .3, f"{short*1e3:.0f} mA、{watt:.2f} W ≤ 0.3 W")
    print("  モジュール側: 線が切れたとき H になるには、SHDN—GND 間の抵抗 Rx が次の値より大きいこと（10 kΩ のとき。Rx は未測定）")
    for vp in (5.0, boost.steady(val("R60", 1), base.models()[0]["mA"] / 1e3 * base.MIN12)["vi"]):
        print(f"    モジュールの入力 {vp:.2f} V: {SHDN_H} V に届くのは Rx ≥ {RPU[2]*SHDN_H/(vp-SHDN_H)/1e3:.1f} kΩ、2.0 V なら Rx ≥ {RPU[2]*2/(vp-2)/1e3:.1f} kΩ")
    print(f"    10 kΩ を小さくできる下限: L の電圧 {SHDN_L} V から {V12S[1]/((SHDN_L-SAT)/re)/1e3:.1f} kΩ（Q11 のベースの余裕は別に見る）")
    return trip


def hold():
    print("2. 別系統の遮断と保持（一次側。二次側が正常な間だけ PS1 の入力を通す）")
    assert PART["U21"]["device"] == "SN74ABT240AN" and PART["U21"]["pins"]["7"] == "HOLD", "U21 を替えたら VOH と漏れを見直す"
    ic = V12C[1] / val("R61", -1)
    ib = (VOH - VBE_ON) / val("R62", 1) - VBE_ON / val("R63", -1)
    ok("保持: Q22 が飽和する", ic / ib <= BETA, f"ベース {ib*1e3:.2f} mA、コレクタ {ic*1e3:.2f} mA、比 {ic/ib:.1f} ≤ {BETA}")
    stray = (IOZH + leak("C61")) * val("R63", 1)
    ok("保持が出ていないとき Q22 が切れる", stray <= VBE_OFF, f"U21 の漏れ {IOZH*1e6:.0f} µA ＋ C61 の漏れ {leak('C61')*1e6:.1f} µA で {stray*1e3:.0f} mV ≤ {VBE_OFF*1e3:.0f} mV")
    ok("Q21 のゲートの電圧", V12C[0] - SAT >= 10 and V12C[1] <= 20 * .8, f"{V12C[0]-SAT:.1f}〜{V12C[1]:.1f} V（±20 V の 80% 以下、しきい値 −1〜−4 V は仮定）")
    ok("切れている間の PS1 の入力", IDSS * val("R65", 1) <= 8 * .5, f"Q21 の漏れ {IDSS*1e6:.0f} µA × R65 = {IDSS*val('R65',1):.1f} V ≤ PS1 が止まる 8 V の半分")
    # 起動の窓: i(t) = (V12C − Vbe) / R64 × exp(−t / (R64·C61))。Q22 が要るのは R63 の分 ＋ コレクタ ÷ hFE
    def window(v, r64, c, vbe, r63, hfe, left=0.):
        return r64 * c * log((v - left - vbe) / r64 / (vbe / r63 + (v / val("R61")) / hfe))
    w = (window(V12C[0], val("R64", -1), val("C61", -1), VBE_ON, val("R63", -1), HFE),
         window(V12C[1], val("R64", 1), val("C61", 1), .50, val("R63", 1), 1e9))
    print(f"  起動の窓（V12C を入れてから、保持なしで Q21 が通っている時間）: {w[0]:.2f}〜{w[1]:.2f} 秒")
    tau = val("C61", 1) * val("R50", 1)
    for wait in (1, 2, 3):
        left = V12C[1] * exp(-wait / tau)
        again = window(V12C[0], val("R64", -1), val("C61", -1), VBE_ON, val("R63", -1), HFE, left)
        print(f"  切ってから {wait} 秒で入れ直す: C61 の残り {left:.2f} V、窓の下限 {again:.2f} 秒")
    return w


def delay(v5, vref, c, side, dv=0., x0=0., dt=5e-4):
    """点灯の遅れ。D62 が通っている間、監視の入力は C63 の電圧 ＋ D62 の順電圧。C63 は分圧（D62 経由）と R66 の両方から充電される。
    D62 は指数の式（IS・NVT）に、順電圧のずれ dv を足した形。監視の入力が vref に届いた時刻を返す（届かなければ None）。"""
    up, dn, r66 = val("R51", side), val("R52", -side), val("R66", side)
    iref, lk = (IREF, leak("C63")) if side > 0 else (0., 0.)
    x, t, v = x0, 0., x0 + .5
    while t < 10:
        for _ in range(40):
            e = exp(min(60, (v - x - dv) / NVT))
            v -= ((v5 - v) / up - v / dn - iref - IS * (e - 1)) / (-1 / up - 1 / dn - IS * e / NVT)
        if v >= vref: return t
        x += dt / c * (IS * (exp(min(60, (v - x - dv) / NVT)) - 1) + (v5 - x) / r66 - lk)
        t += dt
    return None


def late(t_on, load, eff, r, vin=base.MIN12, lim=.75, dt=2e-6, end=1.6):
    """案 A。t_on まで表示を止め、そのあと load（178 V での電流）をつなぐ。178 V に届いた時刻、つないだあとの最小、終わりの高圧と入力。"""
    v12 = vi = vo = t = 0.; c12, k = 10.33e-6, boost.TON / (2 * boost.L) * boost.TON / (boost.TON + boost.TOFF)
    reach, low = None, 1e9
    while t < end:
        cap = vin * min(1, t / .03)
        i = (v12 - vi) / r
        want = boost.LOGIC * (v12 > 7) + i + c12 * (cap - v12) / dt
        v12 += dt / c12 * (min(lim, max(0, want)) - boost.LOGIC * (v12 > 7) - i)
        ld = load if t >= t_on else 0.
        need = (vo * vo / 446500 + ld * vo * vo / boost.HV) / eff / max(vi, 1e-9)
        draw = 0. if vi <= 3 else min(k * vi, need) if vo >= boost.HV else k * vi
        vi += dt / boost.CIN * (i - draw)
        if vo < v12: vo = v12
        vo += dt * (eff * vi * draw / max(vo, 5) - vo / 446500 - ld * vo / boost.HV) / boost.COUT
        t += dt
        if reach is None and vo >= boost.HV: reach = t
        if t >= t_on: low = min(low, vo)
    return dict(ms=None if reach is None else round(reach * 1e3), low=round(low, 1), vo=round(vo, 1), vi=round(vi, 2))


def dark(win):
    print("3. 点灯を遅らせる（電源を入れた直後は表示を止め、高圧が上がってからつなぐ）")
    slow = [delay(V5S[0], VREF[1], val("C63", 1), 1, dv) for dv in DV]
    assert None not in slow, "5 V の下限で監視が正常と見ない"
    d = (min(delay(V5S[1], VREF[0], val("C63", -1), -1, dv, x0=.6 + max(dv, 0)) for dv in DV), delay(5., 2.495, val("C63"), 0), max(slow))
    fresh = min(delay(V5S[1], VREF[0], val("C63", -1), -1, dv) for dv in DV)
    print(f"  遅れ（二次側 5 V が立ってから点灯の許可まで）: {d[0]:.2f}〜{d[2]:.2f} 秒、中心 {d[1]:.2f} 秒。下限は、切った直後に入れ直して C63 に D63 の順電圧の分が残っている場合（残っていなければ {fresh:.2f} 秒）")
    print(f"  同じ式を Wolfram で解いた値（delay.wl、25 ℃）と比べる: 中心 {d[1]:.3f} 秒 / 0.580、上限の条件でずれ 0 のとき {delay(V5S[0], VREF[1], val('C63', 1), 1):.3f} 秒 / 1.035")
    r = val("R60", 1)
    bare = {eff: boost.start(r, lim=.75, eff=eff)["ms"] for eff in (.75, .65, .61)}
    print(f"  表示をつながない起動で 178 V に届く時刻 ms（効率ごと）: {bare}")
    ok("高圧が上がってから点灯する", d[0] >= 1.5 * max(bare.values()) / 1e3, f"遅れの下限 {d[0]:.2f} 秒 ≥ {max(bare.values())} ms の 1.5 倍")
    ok("起動の窓が終わる前に保持が始まる", win[0] >= 1.5 * (PS1_START + d[2]), f"窓の下限 {win[0]:.2f} 秒 ≥（PS1 の起動 {PS1_START} 秒 ＋ 遅れの上限 {d[2]:.2f} 秒）の 1.5 倍")
    for m, name in zip(base.models(), ("15 kΩ", "22 kΩ")):
        out = (m["mA"] / 1e3 * base.MIN12) * boost.EFF / boost.HV - boost.HV / 446500
        for eff in (.75, .65):
            res = {t: late(t, out, eff, r) for t in (0., d[0])}
            print(f"  {name}・効率 {eff}・表示 {out*1e3:.2f} mA: はじめからつなぐ {res[0.]}、遅れの下限 {d[0]:.2f} 秒でつなぐ {res[d[0]]}")
            if name == "15 kΩ":
                ok(f"遅らせてつなげば 178 V を保つ（{name}・効率 {eff}）", res[d[0]]["vo"] >= boost.HV - .5 and res[d[0]]["low"] >= boost.HV - 10, f"つないだあとの最小 {res[d[0]]['low']} V、終わり {res[d[0]]['vo']} V、入力 {res[d[0]]['vi']} V")
    dly = V5S[0] - leak("C63") * val("R66", 1)
    okr = V5S[0] * val("R52", 1) / (val("R52", 1) + val("R51", -1))
    ok("ふだんは D62 が逆向きで、監視に響かない", dly - okr >= 1, f"C63 は {dly:.2f} V（漏れ {leak('C63')*1e6:.1f} µA × R66 を引いた値）、監視の入力は {okr:.2f} V")


def fuse(trip):
    print("4. 案 A の電流（直列 30 Ω のあとを昇圧モジュールへ送る）")
    r = (val("R60", -1), val("R60", 1))
    watts = [m["mA"] / 1e3 * base.MIN12 for m in base.models()]
    st = [boost.steady(r[1], w) for w in watts]
    short, edge = V12S[1] / r[0], V12S[0] / (2 * r[1])
    print(f"  ふだん {[s['mA'] for s in st]} mA（15 kΩ / 22 kΩ、効率 75%）。効率が下がった限界で {edge*1e3:.0f} mA。モジュールの入力の短絡で {short*1e3:.0f} mA")
    print(f"  R60 の損失 W: ふだん {[s['loss'] for s in st]}、限界 {edge*edge*r[1]:.2f}、短絡 {short*short*r[0]:.1f}（定格 7 W）")
    ok("モジュールが壊れても、D1 に渡る電力は 5 W に届かない", V12S[1] ** 2 / (4 * r[0]) <= 5, f"直列抵抗を通して渡せる上限 {V12S[1]**2/(4*r[0]):.2f} W")
    for f in (.125, .160):
        print(f"  ヒューズ T{f*1e3:.0f} mA: ふだんは定格の {st[0]['mA']/f/10:.0f}%（元の下書きの目安は 75% 以下）、短絡は {short/f:.2f} 倍（2.1 倍以上なら 2 分以内に切れる）、限界は {edge/f:.2f} 倍")
    if st[0]["mA"] / 1e3 > .125 * .75: print("  指摘: 元の下書きの T125 mA は、案 A ではふだんの電流が目安（75%）を超える。定格の見直しが要る")
    ok("T160 mA なら、ふだんは 75% 以下で、短絡は 2.1 倍以上", st[0]["mA"] / 1e3 <= .160 * .75 and short >= 2.1 * .160)
    load = boost.LOGIC + edge
    ok("PS1（THM 6-1212、500 mA）の電流", load <= .5 * .8, f"二次側 5 V の分 {boost.LOGIC*1e3:.0f} mA ＋ 昇圧の限界 {edge*1e3:.0f} mA = {load*1e3:.0f} mA ≤ 定格の 80%")
    print("  PS1 の入力側（V12C）: 入力の電力 = 二次側の電流 × 出力の上限 12.228 V ÷ 効率 0.89、電流 = 電力 ÷ V12C（ふだんと限界の二次側の電流は出力が下限 11.772 V のときの値で、掛ける電圧は上限。悪い側に寄せた組み合わせで、12 V で換算するより約 2% 大きい）")
    for name, i in (("ふだん", boost.LOGIC + st[0]["mA"] / 1e3), ("限界", load), ("短絡", boost.LOGIC + short), ("PS1 の制限", PS1_LIM * .5)):
        w = i * V12S[1] / PS1_EFF
        print(f"    {name}: 二次側 {i*1e3:.0f} mA、入力 {w:.2f} W、V12C 12 V で {w/12*1e3:.0f} mA、{V12C[0]} V で {w/V12C[0]*1e3:.0f} mA")


if __name__ == "__main__":
    trip = stop_line()
    win = hold()
    dark(win)
    fuse(trip)
    print("\n" + (f"不合格 {len(fails)} 件: {fails}" if fails else "全部合格（机上計算。型番未定の部品の値は仮定）"))
    raise SystemExit(bool(fails))
