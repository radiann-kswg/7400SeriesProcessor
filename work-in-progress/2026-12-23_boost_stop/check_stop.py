"""昇圧を止める回路の下書き（build_stop.py → card.json）の机上計算。高圧の通電・製造は保留。
型番未定の部品（NPN・PNP・P チャネル・1N4148・電解コンデンサ）の値は仮定。NPN・PNP は候補の型番の資料の値を目安に置き（下の「仮定」）、ほかは資料の頁と照合していない。合格は「この仮定のもとで計算が合う」の意味。"""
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


# ---- 仮定（型番未定）----
# トランジスタの 3 行は、候補の型番 2N3904（NPN）・2N3906（PNP）の資料の値を目安に置いた（onsemi 2N3903/D Rev. 9 p.2、2N3906/D Rev. 4 p.2 を 2026-12-24 に目視。型番は採用していない）。
# VBE_ON: VBE(sat) の最大 0.85 V（コレクタ 10 mA・ベース 1 mA、25 ℃。ここで流すのは約 1 mA なので多めの側）に、0 ℃ までの分 +0.05 V（−2 mV/K と置く）を足した。前の版の 0.72 V は根拠の無い置き方で甘かった
# VBE_OFF: 資料に規定が無い。0.40 V と置く（60 ℃ でもコレクタの電流は 1 µA に届かない見込み。計算の式からの見込みで、測っていない）
# SAT・BETA: VCE(sat) の最大は NPN 0.2 V・PNP 0.25 V（どちらも 10 mA・1 mA、つまり コレクタ ÷ ベース = 10）。大きい方を両方に使う。HFE: 1 mA での最小は NPN 70・PNP 80（25 ℃。低温の分は入れていない）
VBE_OFF, VBE_ON = .40, .90        # NPN・PNP とも: これ以下なら切れている / これだけあれば必ず入る
HFE, SAT, BETA = 70, .25, 10      # hFE の下限、飽和電圧の上限、そのときの コレクタ ÷ ベース
IS, NVT = 2.52e-9, 1.752 * .02585 # 1N4148 の式の係数（広く使われている SPICE モデルの値、25 ℃）
DV = (-.12, .10)                  # その順電圧のずれ: 温度 0〜60 ℃（−2 mV/K）と個体差 ±50 mV と置く
V12C = (11.4, 12.6)               # 一次側の 12 V を ±5% と置く（出どころは未確認）
RPU = (9.5e3, 10e3, 10.5e3)       # モジュールの端子台に付ける 10 kΩ ±5%（基板の外）
IDSS = 250e-6                     # Q21 が切れているときの漏れの上限
ILEAK = 1e-6                      # 切れている小信号トランジスタ（Q12・Q13）のコレクタの電流の上限。VBE_OFF と同じ見込み（ベース—エミッタ間 0.40 V 以下・60 ℃ で 1 µA に届かない）で、測っていない
# PS1 = THM 6-1212。Traco Power「THM 6 Series」Rev. October 8, 2026 の p.1〜3 を 2026-12-24 に目視（型番は案 A の候補で、採用は審査で決める）
PS1_START = .1                    # 起動は 30 ms（代表値だけで、最大の規定は無い。p.3）。0.1 秒と多めに置く
PS1_EFF, PS1_LIM = .89, 1.5       # 効率 89 %（p.1）と出力電流の制限 150 %（p.3）。どちらも代表値だけ
PS1_STOP = (7., 8.8)              # 入力の低電圧で止まる電圧: 最小 7 V・代表 8 V・最大 8.8 V（12 V 入力の型。p.2）
PS1_CAP = 260e-6                  # つなげる容量の上限（12 V 出力の型。p.3）
PS1_OVP = (13.5, 16.)             # 過電圧保護が働く出力の電圧（12 V 出力の型。p.3）
PS1_TOL = (.01 + .002 + .002, .0002)   # 出力の誤差の最大: 設定 ±1 % ＋ 入力の変動 0.2 % ＋ 負荷の変動 0.2 %（p.2）と、温度 ±0.02 %/K（p.3）
TCR = 100e-6 * 35                 # しきい値を決める抵抗の温度の分: ±100 ppm/K × 35 K（0〜60 ℃）と置く（型番未定）
VF = (1.0, 1.4)                   # U14 の LED の順電圧の幅。元の下書き（nixie_iso/check_iso.py）と同じ置き方
CTR, IIL = .40 * .5, 1e-6         # U14 の伝達比 40% × 経年の仮定 0.5、SEC_OK_n を受ける入力の電流。同上
KLOW = 1.8                        # TL431 が引き切ったときの陰極の電圧の下の側（資料 p.25 の応用の説明は約 2 V。規定の値は無い）。電流を多めに数えるのに使う
CISS = 2e-9                       # Q21 のゲートの容量（型番未定）
DROP5 = 2.                        # 7805 が 5 V を保つのに要る入出力の差（資料は未照合）
R60_HOT = 300e-6 * 200            # R60 が短絡の電流で熱くなったときの抵抗の増え方: 300 ppm/K × 200 K と置く（型番未定。温度係数と温度上昇は資料で確かめる）
HOLDER = .05                      # ヒューズのホルダの接触と線の抵抗（型番未定）
BLOW = 2.1                        # 定格のこの倍数以上なら 2 分以内に切れる。下の資料 p.1 の表（210 % で 120 秒以内）と合う
# ヒューズの候補のシリーズの値。Littelfuse「218 Series」（5×20 mm、遅断、IEC 60127-2 Sheet 3）Revised 04/09/25 の p.1・p.2 を 2026-12-24 に目視。型番は決めていない
# 定格 A: (冷えた抵抗の代表 Ω、定格電流での電圧降下の最大 V)。p.1: 150 % は 60 分以上切れない、210 % は 120 秒以内、275 % は 0.6〜10 秒、400 % は 0.15〜3 秒
F218 = {.125: (4.2, 1.9), .160: (3.7, 1.5), .200: (1.6, 1.3), .250: (1.0495, 1.1), .315: (.8475, 1.0)}
F218_W15 = 1.6                    # T160 mA の、定格の 1.5 倍での損失の最大 W（p.2）
F218_BREAK = (35., 250.)          # 遮断の定格: 35 A、交流 250 V（p.2）。直流の定格は載っていない
FLOOR = .65                       # 置いている効率の幅 65〜75 % の下の端。定常の解が残る効率の下限は、これ以下であること
# ---- 資料の値 ----
V5S = (4.75, 5.25)                # 7805。元の下書き（nixie_iso/check_iso.py）と同じ
# TL431 の等級: 基準電圧の 25 ℃ の下限・上限と、温度で動く幅 VI(dev) の最大。TI SLVS543S p.9（TL431AC）・p.12（TL431BC）を目視
GRADE = {"TL431AC": (2.470, 2.520, .025), "TL431BC": (2.483, 2.507, .016)}
IREF = 4e-6 + 1.2e-6              # 入力電流の最大: 25 ℃ の 4 µA ＋ 温度で動く幅 1.2 µA（同じ頁）。小さい側は 0 と置く
# 同じ p.12（TL431BC の表）を目視: 基準電圧の条件は 陰極 = 基準の足・10 mA。陰極の電圧が上がると基準電圧は最大 2.7 mV/V 下がる（10 V まで）。
# 動的インピーダンスは最大 0.5 Ω（1〜100 mA、1 kHz 以下）。働くのに要る陰極の電流は最大 0.6 mA。しきい値の手前で流れる電流の規定は無く（漏れ 0.5 µA は基準の足が 0 V のとき）、0.6 mA を上限と置く
IK_NOM, DVKA, ZKA, IMIN = 10e-3, 2.7e-3, .5, .6e-3
IZMIN = 1e-3                      # 動的インピーダンスの規定が当てはまる陰極の電流の下端（同じ頁。条件は 1〜100 mA、陰極 = 基準の足）。これより少ない電流に soft() は使えない
TSR_LOW = 5 * (1 - .03 - .004 - .006 - .00375) - .015 - .020   # U16 を TSR 0.5-2450 にしたときの谷（2026-12-22_power_buck/README.md 4 章の計算）
U17 = next(g for g in GRADE if PART["U17"]["device"].startswith(g))
VREF = (GRADE[U17][0] - GRADE[U17][2], GRADE[U17][1] + GRADE[U17][2])     # 温度の分を両側に足した幅
VOH, IOZH = 2.5, 10e-6            # SN74ABT240A。TI SCBS098I p.3 を目視（VCC 4.5 V・−3 mA、出力が切のとき）
# MAX1771。Maxim 19-0263 Rev 2（3/02）の p.2・p.3 を 2026-12-24 に目視
SHDN_L, SHDN_H = .4, 1.6          # 止める線（SHDN）のしきい値: L は 0.4 V 以下、H は 1.6 V 以上（V+ = 2〜16.5 V。p.3）
SHDN_I = 1e-6                     # SHDN の入力電流の最大 ±1 µA（V+ = 16.5 V、SHDN = 0 V か V+。p.3）。SHDN の絶対最大は −0.3 V〜V+ ＋ 0.3 V（p.2）
VIN_MAX = (16.5, 17.)             # V+ の動作の上限と絶対最大（p.1・p.2）
# スイッチの時間の幅（p.2）: 最大オン時間 12〜20 µs（代表 16）、最小オフ時間 1.8〜2.8 µs（代表 2.3）。コイルは刻印 101 だけで公差は未確認（−30 %・+20 % と置く。boost_max1771/check.py と同じ）
# 入力から取る電流が少ない組と多い組。代表の組（16 µs・2.3 µs・100 µH）に加えて、起動の時間と、遅らせてつないだあとの保持をこの 2 組でも見る
SPREAD = {"オン 12 µs・オフ 2.8 µs・コイル +20 %": (12e-6, 2.8e-6, 1.2), "オン 20 µs・オフ 1.8 µs・コイル −30 %": (20e-6, 1.8e-6, .7)}
V12S = (base.MIN12, base.MAX12)   # PS1 の出力。boost_max1771 と同じ（12 V ±1.9 %。資料の値との照合は fuse() の中）


def corners():
    """MAX1771 の時間とコイルの幅の端で boost の式を回すための入れ替え。使い終わったら代表の組に戻す。"""
    typ = (boost.TON, boost.TOFF, boost.L)
    for name, (ton, toff, kl) in SPREAD.items():
        boost.TON, boost.TOFF, boost.L = ton, toff, typ[2] * kl
        yield name
    boost.TON, boost.TOFF, boost.L = typ


def reach(r):
    """表示をつながない起動で 178 V に届く時刻 ms。代表の組（効率ごと）と、幅の端の組での最大。"""
    bare = {eff: boost.start(r, lim=.75, eff=eff)["ms"] for eff in (.75, .65, .61)}
    edge = {name: max(boost.start(r, lim=.75, eff=eff)["ms"] for eff in (.75, .65, .61)) for name in corners()}
    return bare, edge


def rr(ref, side=0): return val(ref, side) * (1 + side * TCR)      # しきい値を決める抵抗: 誤差に温度の分を重ねる
def soft(i_edge, vka, vref):
    assert i_edge >= IZMIN, f"陰極 {i_edge*1e3:.3f} mA は動的インピーダンスの規定の範囲（{IZMIN*1e3:.0f} mA 以上）の外"
    return ZKA * (IK_NOM - i_edge) + DVKA * max(0., vka - vref)
"""TL431 が i_edge を流し始める点は、基準電圧（10 mA・陰極 = 基準の足で決めた値）より最大これだけ低い（基準の足での V）。上の側には足さない。"""


def trip_of(grade, r51, r52):
    """監視が正常と見る下限の幅（陰極の電圧と電流の分を引く前）。r51・r52 は（公称、誤差）。誤差に温度の分 TCR を重ねる。基準電圧は温度の分を両側に、入力電流は 0〜IREF。"""
    lo, hi, dev = GRADE[grade]; (a, ta), (b, tb) = r51, r52
    end = lambda x, t, side: x * (1 + side * t) * (1 + side * TCR)
    return (lo - dev) * (1 + end(a, ta, -1) / end(b, tb, 1)), (hi + dev) * (1 + end(a, ta, 1) / end(b, tb, -1)) + IREF * end(a, ta, 1)


def rise(vref, r58, r59, r69, iref): return vref * (1 + r58 / r59 + r58 / r69) + iref * r58                # Q12 が切れている間のしきい値。r69 は R69 ＋ R55 ＋ R56（GNDS へ）
def fall(vref, r58, r59, r69, iref, vce): return (vref * (1 / r58 + 1 / r59 + 1 / r69) + iref + vce / r69) / (1 / r58 + 1 / r69)   # Q12 が通っている間（R69 は 5 V − vce へ）


def stop_line():
    print("1. 止める線（二次側。5 V が U18 のしきい値より高いときだけ L に引く）")
    assert PART["U18"]["device"].startswith("TL431BC") and U17 == "TL431BC", "等級を替えたら資料の値を見直す"
    re = val("R57", 1); ic = V12S[1] / RPU[0]; vb = VBE_ON + ic * 1.1 * re          # Q11 が引き切るのに要るベースの電圧
    k = (val("R56", -1) / (val("R56", -1) + val("R55", 1)), val("R56", 1) / (val("R56", 1) + val("R55", -1)))
    # ---- 監視（U17。道筋 2）----
    raw = (VREF[0] * (1 + rr("R51", -1) / rr("R52", 1)), VREF[1] * (1 + rr("R51", 1) / rr("R52", -1)) + IREF * rr("R51", 1))
    now = trip_of(U17, (val("R51"), val("R51", 1) / val("R51") - 1), (val("R52"), val("R52", 1) / val("R52") - 1))
    assert max(abs(x - y) for x, y in zip(raw, now)) < 1e-9, (raw, now)
    # 早い導通 = U14 の LED が光り始めるかもしれない点（正常と見る下限の下の端を決める）。確実な導通 = SEC_OK_n を引き切る電流を必ず流せる点（上の端を決める）。2 つを別に確かめる
    edge17 = VF[0] / val("R54", 1)                                               # U14 の LED が光り始める陰極の電流
    ok("早い導通（U17）: 光り始める陰極の電流が、動的インピーダンスの規定の範囲にある", edge17 >= IZMIN, f"{edge17*1e3:.3f} mA ≥ {IZMIN*1e3:.0f} mA（R54 の上限 {val('R54', 1):.0f} Ω で {VF[0]} V）")
    ok("しきい値の手前で U17 が流す電流では U14 が光らない", IMIN * val("R54", 1) <= VF[0], f"{IMIN*1e3:.1f} mA × R54 = {IMIN*val('R54',1)*1e3:.0f} mV ≤ {VF[0]*1e3:.0f} mV（0.6 mA は置いた上限。実測が要る）")
    d17 = soft(edge17, raw[0] - VF[0] - edge17 * val("R53", -1), VREF[0]) * (1 + rr("R51", -1) / rr("R52", 1))
    trip = (raw[0] - d17, raw[1])
    need17 = VF[1] / val("R54", -1) + (V5S[1] / val("R40", -1) + 4 * IIL) / CTR
    can17 = (trip[1] - VF[1] - VREF[1]) / val("R53", 1)
    low17 = (trip[0] - VF[1] - VREF[0]) / val("R53", 1)                         # 基準電圧が下限の個体が、光り始める電圧で流せる電流（陰極を基準電圧より下げない）
    sure17 = max(raw[0], VREF[0] + VF[1] + need17 * val("R53", 1))               # その個体が要る電流を必ず流せる電圧
    print(f"  監視（U17 = {U17}、R51 {PART['R51']['value']}、R52 {PART['R52']['value']}）が正常と見る下限は {trip[0]:.3f}〜{trip[1]:.3f} V")
    print(f"    内訳: 基準電圧は温度の分を両側に、抵抗は誤差に温度の分 ±{TCR*100:.2f}% を重ね、入力電流は 0〜{IREF*1e6:.1f} µA で {raw[0]:.3f}〜{raw[1]:.3f} V。下の側は、陰極の電圧と電流が資料の条件（10 mA）と違う分 {d17*1e3:.0f} mV を引いた")
    ok("確実な導通（U17）: 監視の上限の電圧で、U14 を光らせる電流を流せる", can17 >= need17, f"陰極が基準電圧の上限 {VREF[1]:.3f} V にあるとして {can17*1e3:.3f} mA ≥ 要る {need17*1e3:.3f} mA")
    ok("確実な導通（U17）: 基準電圧が下限の個体も、光り始める電圧 {:.3f} V で要る電流を流せる".format(trip[0]), low17 >= need17,
       f"陰極を基準電圧の下限 {VREF[0]:.3f} V より下げずに {low17*1e3:.3f} mA ≥ 要る {need17*1e3:.3f} mA（その個体が切り替わる幅は {trip[0]:.3f}〜{sure17:.3f} V。陰極が基準電圧より下がったときの値は資料に無い）")
    # ---- 止める線の検出（U18・Q12・R69。道筋 1）----
    r69 = (rr("R69", -1), rr("R69", 1)); pull = val("R55", -1) + val("R56", -1)
    on = rise(VREF[1], rr("R58", 1), rr("R59", -1), r69[0] + pull, IREF)
    lowon = rise(VREF[0], rr("R58", -1), rr("R59", 1), r69[1] + val("R55", 1) + val("R56", 1), 0.)     # 基準電圧が下限の個体が引き始める電圧
    edge18 = VBE_OFF / val("R67", 1)                                             # Q12 が入り始めるかもしれない陰極の電流（早い導通）
    ok("早い導通（U18）: Q12 が入り始める陰極の電流が、動的インピーダンスの規定の範囲にある", edge18 >= IZMIN, f"{edge18*1e3:.3f} mA ≥ {IZMIN*1e3:.0f} mA（R67 の上限 {val('R67', 1):.0f} Ω で {VBE_OFF} V）")
    first = fall(VREF[0], rr("R58", -1), rr("R59", 1), r69[0], 0., 0.)
    d18 = soft(edge18, first - VBE_OFF - edge18 * val("R68", -1), VREF[0])
    off = fall(VREF[0] - d18, rr("R58", -1), rr("R59", 1), r69[0], 0., 0.)
    typ = (fall(2.495, val("R58"), val("R59"), val("R69"), 2e-6, .1), rise(2.495, val("R58"), val("R59"), val("R69") + val("R55") + val("R56"), 2e-6))
    print(f"  二次側 5 V が {off:.2f} V 以下なら必ず放す。{on:.2f} V 以上なら必ず引く（引く電流 {ic*1e3:.2f} mA）。その間は個体と、それまでどちらにいたかで決まる")
    print(f"    代表の個体（基準電圧 2.495 V、入力電流 2 µA）は、上がるとき {typ[1]:.3f} V で引き、下がるとき {typ[0]:.3f} V で放す（幅 {1e3*(typ[1]-typ[0]):.0f} mV。R69 が作る）")
    bare = (fall(VREF[0] - d18, rr("R58", -1), rr("R59", 1), 1e15, 0., 0.), rise(VREF[1], rr("R58", 1), rr("R59", -1), 1e15, IREF))
    print(f"    R69 が切れた場合は幅が無くなり、{bare[0]:.2f}〜{bare[1]:.2f} V の間のどこかで切り替わる")
    WL = (4.0397, 4.3306, 4.4392, 4.7179)     # stop_line.wl の結果（節点の式を Solve で解き、端の組み合わせを全部回した最小・最大）
    WL2 = (1.0466, 1.0582, 4.4026, 4.5416, 6.3087, 4.0908)   # 同じく edge17・edge18・need17・low17・can17（mA）と、基準電圧が下限の個体が引き始める電圧
    ok("別の書き方（Wolfram、stop_line.wl）と 0.5 mV 以内で合う", max(abs(x - y) for x, y in zip((off, on) + trip, WL)) < 5e-4, f"必ず放す {off:.4f} / {WL[0]}、必ず引く {on:.4f} / {WL[1]}、監視 {trip[0]:.4f}〜{trip[1]:.4f} / {WL[2]}〜{WL[3]}")
    ok("早い導通・確実な導通の電流も Wolfram と 0.5 µA・0.5 mV 以内で合う", max(abs(x - y) for x, y in zip((edge17 * 1e3, edge18 * 1e3, need17 * 1e3, low17 * 1e3, can17 * 1e3, lowon), WL2)) < 5e-4,
       f"edge17 {edge17*1e3:.4f}、edge18 {edge18*1e3:.4f}、need17 {need17*1e3:.4f}、low17 {low17*1e3:.4f}、can17 {can17*1e3:.4f} mA、引き始め {lowon:.4f} V")
    ok("監視が正常と見ている間は、止める線を必ず引けている", on < trip[0], f"{on:.3f} V < {trip[0]:.3f} V（余り {trip[0]-on:.3f} V）")
    ok("二次側 5 V が規格の内なら、監視は必ず正常と見る", trip[1] < V5S[0], f"{trip[1]:.3f} V < {V5S[0]} V（余り {V5S[0]-trip[1]:.3f} V）")
    ok("U16 を TSR 0.5-2450 に替えても、資料の限界の内なら監視は正常と見る", trip[1] < TSR_LOW, f"{trip[1]:.3f} V < 谷 {TSR_LOW:.3f} V（余り {TSR_LOW-trip[1]:.3f} V。谷は 4.75 V より低い）")
    ok("元の下書きの検査の目安より上で切れる", trip[0] > 4.4, f"{trip[0]:.3f} V > 4.4 V")
    print("  監視の部品を替えたときの比較（下限〜上限 V。陰極の電圧と電流の分は同じ値を引いた。右は 必ず引く・4.4 V・4.75 V までの余り）")
    for name, g, r51, r52 in (("元の値（±1 % の等級、12 kΩ ±1 %）", "TL431AC", (10e3, .01), (12e3, .01)), ("R52 だけ 12.4 kΩ ±1 %", "TL431AC", (10e3, .01), (12.4e3, .01)),
                              ("R52 12.1 kΩ、抵抗を 2 本とも ±0.5 %", "TL431AC", (10e3, .005), (12.1e3, .005)), ("等級だけ ±0.5 % に", "TL431BC", (10e3, .01), (12e3, .01)),
                              ("等級を ±0.5 % に、R52 12.1 kΩ ±1 %（いまの値）", "TL431BC", (10e3, .01), (12.1e3, .01)), ("いまの値で、抵抗を 2 本とも ±0.1 %", "TL431BC", (10e3, .001), (12.1e3, .001))):
        x, y = trip_of(g, r51, r52); x -= d17
        print(f"    {name}: {x:.3f}〜{y:.3f}、余り {x-on:+.3f}・{x-4.4:+.3f}・{V5S[0]-y:+.3f}" + ("" if x > max(on, 4.4) and y < V5S[0] else "  ← 外れ"))
    # ---- 引けるか・放せるか（on の電圧で。それより高い側は余りが増える）----
    for v in (on, V5S[1]):
        icq = (v - vb) / val("R55", -1) + v / r69[0] + v / val("R72", -1)        # Q12 のコレクタの電流（多めに。R72 は Q14 のベースへ行く分で、ベース—エミッタ間の電圧を引かずに数える）
        need, can = VBE_ON / val("R67", -1) + icq / BETA, (v - VBE_ON - VREF[1]) / val("R68", 1)
        ok(f"U18 が Q12 を入れ切る（二次側 5 V が {v:.2f} V）", can >= need, f"陰極が {VREF[1]:.3f} V にあるとして {can*1e3:.2f} mA ≥ 要る {need*1e3:.2f} mA（実際の陰極はもっと下がる）")
    icq = (lowon - vb) / val("R55", -1) + lowon / r69[0] + lowon / val("R72", -1)
    need, can = VBE_ON / val("R67", -1) + icq / BETA, (lowon - VBE_ON - VREF[0]) / val("R68", 1)
    ok(f"確実な導通（U18）: 基準電圧が下限の個体も、引き始める電圧 {lowon:.2f} V で Q12 を入れ切る", can >= need, f"陰極を基準電圧の下限 {VREF[0]:.3f} V より下げずに {can*1e3:.2f} mA ≥ 要る {need*1e3:.2f} mA")
    have = (on - SAT - vb) / val("R55", 1) - vb / val("R56", -1)
    ok(f"{on:.2f} V でも Q11 が飽和する", ic / have <= BETA, f"ベース {have*1e3:.2f} mA、コレクタ ÷ ベース = {ic/have:.1f} ≤ {BETA}（Q12 の飽和電圧 {SAT} V を引いた）")
    havelo = (off - SAT - vb) / val("R55", 1) - vb / val("R56", -1)             # Q12 が入っていることがある最も低い電圧（基準電圧が下限の個体が放す直前）
    ok(f"確実な導通（Q11）: Q12 が入っていることがある最も低い {off:.2f} V でも Q11 が飽和する", havelo > 0 and ic / havelo <= BETA, f"ベース {havelo*1e3:.3f} mA、コレクタ ÷ ベース = {ic/havelo if havelo > 0 else float('inf'):.1f} ≤ {BETA}")
    WL3 = (.1799, .2672, 2.7363, 3.1335)      # stop_line.wl の結果: Q11 のベースに残る電流（必ず放す電圧・必ず引く電圧）、Q12 を入れ切るのに要る電流・流せる電流（引き始める電圧）。mA
    ok("トランジスタの駆動の電流も Wolfram と 0.5 µA 以内で合う", max(abs(x * 1e3 - y) for x, y in zip((havelo, have, need, can), WL3)) < 5e-4,
       f"Q11 のベース {havelo*1e3:.4f}・{have*1e3:.4f} mA、Q12 に要る {need*1e3:.4f}・流せる {can*1e3:.4f} mA")
    ok("しきい値の手前で U18 が流す電流では Q12 が入らない", IMIN * val("R67", 1) <= VBE_OFF, f"{IMIN*1e3:.1f} mA × R67 = {IMIN*val('R67',1)*1e3:.0f} mV ≤ {VBE_OFF*1e3:.0f} mV（0.6 mA は置いた上限。実測が要る）")
    top = (V5S[1] - vb) / val("R55", -1) - vb / val("R56", 1)
    low = SAT + (ic + top) * re
    ok("L の電圧", low <= SHDN_L, f"{low:.2f} V ≤ {SHDN_L} V（飽和電圧 {SAT} V は仮定。ベースの電流は 5 V の上限のとき {top*1e3:.2f} mA）")
    short = (V5S[1] * k[1] - .55) / val("R57", -1); watt = V12S[1] * short
    ok("止める線が昇圧の入力に触れても Q11 が持つ", watt <= .3, f"{short*1e3:.0f} mA、{watt:.2f} W ≤ 0.3 W")
    coarse = (VBE_OFF / k[1], vb + (ic / BETA + vb / val("R56", -1)) * val("R55", 1))
    print(f"  U18 か Q12 が通ったままになった場合は、R55・R56 の粗い検出に戻る: {coarse[0]:.2f} V 以下で必ず放し、{coarse[1]+SAT:.2f} V 以上で必ず引く（前の版の 1.93〜4.34 V に当たる）")
    istop = (V5S[1] - .55 - KLOW) / val("R68", -1) + V5S[1] / (val("R58", -1) + val("R59", -1)) + (V5S[1] - .55) / val("R55", -1) + (V5S[1] - .55) / val("R72", -1)
    print(f"  この検出が二次側 5 V から取る電流: 最大 {istop*1e3:.1f} mA（陰極 {KLOW} V と置く）。前の版の R55・R56 は {V5S[1]/(3.9e3*.99+val('R56',-1))*1e3:.1f} mA")
    ok("線が切れたとき、IC 自身の入力電流だけなら H に届く", 5. - SHDN_I * RPU[2] >= SHDN_H, f"入力電流の最大 {SHDN_I*1e6:.0f} µA × 10 kΩ = {SHDN_I*RPU[2]*1e3:.1f} mV しか下がらない。届くかどうかを決めるのは、基板の上の SHDN—GND 間の抵抗 Rx（下）")
    ok("PS1 の過電圧保護が働く上限でも、MAX1771 の入力の動作の範囲の内", PS1_OVP[1] <= VIN_MAX[0], f"{PS1_OVP[1]:.0f} V ≤ {VIN_MAX[0]} V（絶対最大 {VIN_MAX[1]:.0f} V）。モジュールの入力のコンデンサは刻印 16 V で、余りが無い（PS1 の中の故障のとき）")
    print("  SHDN は入力電圧 ＋ 0.3 V を超えてはいけない（絶対最大）: 10 kΩ の先はモジュール自身の入力で、Q11 は引くだけなので超えない。端子台の 5-12V が IC の V+ と同じ節かは、実物で確かめる")
    print("  モジュール側: 線が切れたとき H になるには、SHDN—GND 間の抵抗 Rx が次の値より大きいこと（10 kΩ のとき。Rx は未測定）")
    for vp in (5.0, boost.steady(val("R60", 1), base.models()[0]["mA"] / 1e3 * base.MIN12)["vi"]):
        print(f"    モジュールの入力 {vp:.2f} V: {SHDN_H} V に届くのは Rx ≥ {RPU[2]*SHDN_H/(vp-SHDN_H)/1e3:.1f} kΩ、2.0 V なら Rx ≥ {RPU[2]*2/(vp-2)/1e3:.1f} kΩ")
    print(f"    10 kΩ を小さくできる下限: L の電圧 {SHDN_L} V から {V12S[1]/(max(SHDN_L-SAT, 1e-9)/re)/1e3:.1f} kΩ（Q11 のベースの余裕は別に見る）")
    return dict(trip=trip, off=off, on=on, istop=istop)


def hold():
    print("2. 別系統の遮断と保持（一次側。二次側が正常な間だけ PS1 の入力を通す）")
    assert PART["U21"]["device"] == "SN74ABT240AN" and PART["U21"]["pins"]["7"] == "HOLD", "U21 を替えたら VOH と漏れを見直す"
    ic = V12C[1] / val("R61", -1)
    ib = (VOH - VBE_ON) / val("R62", 1) - VBE_ON / val("R63", -1)
    ok("保持: Q22 が飽和する", ic / ib <= BETA, f"ベース {ib*1e3:.2f} mA、コレクタ {ic*1e3:.2f} mA、比 {ic/ib:.1f} ≤ {BETA}")
    stray = (IOZH + leak("C61")) * val("R63", 1)
    ok("保持が出ていないとき Q22 が切れる", stray <= VBE_OFF, f"U21 の漏れ {IOZH*1e6:.0f} µA ＋ C61 の漏れ {leak('C61')*1e6:.1f} µA で {stray*1e3:.0f} mV ≤ {VBE_OFF*1e3:.0f} mV")
    ok("Q21 のゲートの電圧", V12C[0] - SAT >= 10 and V12C[1] <= 20 * .8, f"{V12C[0]-SAT:.1f}〜{V12C[1]:.1f} V（±20 V の 80% 以下、しきい値 −1〜−4 V は仮定）")
    ok("切れている間の PS1 の入力", IDSS * val("R65", 1) <= PS1_STOP[0] * .5, f"Q21 の漏れ {IDSS*1e6:.0f} µA × R65 = {IDSS*val('R65',1):.1f} V ≤ PS1 が止まる電圧の最小 {PS1_STOP[0]:.0f} V の半分")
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
    iref, lk = (IREF, leak("C63") + ILEAK) if side > 0 else (0., 0.)     # 漏れは C63 と、切れている Q13（R70 の先）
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
    print(f"  同じ式を Wolfram で解いた値（delay.wl、25 ℃）と比べる: 中心 {d[1]:.3f} 秒 / 0.580、上限の条件でずれ 0 のとき {delay(V5S[0], VREF[1], val('C63', 1), 1):.3f} 秒 / 1.040")
    r = val("R60", 1)
    bare, edge = reach(r)
    slowest = max(list(bare.values()) + list(edge.values()))
    print(f"  表示をつながない起動で 178 V に届く時刻 ms（効率ごと、スイッチの時間とコイルは代表の値）: {bare}")
    print(f"    スイッチの時間（資料の最小・最大）とコイルの幅の端では、効率 0.61 のとき: {edge}")
    ok("高圧が上がってから点灯する", d[0] >= 1.5 * slowest / 1e3, f"遅れの下限 {d[0]*1e3:.0f} ms ≥ {slowest} ms の 1.5 倍（{1.5*slowest:.0f} ms。代表の値だけなら {max(bare.values())} ms の 1.5 倍）")
    ok("起動の窓が終わる前に保持が始まる", win[0] >= 1.5 * (PS1_START + d[2]), f"窓の下限 {win[0]:.2f} 秒 ≥（PS1 の起動 {PS1_START} 秒 ＋ 遅れの上限 {d[2]:.2f} 秒）の 1.5 倍")
    for m, name in zip(base.models(), ("15 kΩ", "22 kΩ")):
        out = (m["mA"] / 1e3 * base.MIN12) * boost.EFF / boost.HV - boost.HV / 446500
        for eff in (.75, .65):
            res = {t: late(t, out, eff, r) for t in (0., d[0])}
            print(f"  {name}・効率 {eff}・表示 {out*1e3:.2f} mA: はじめからつなぐ {res[0.]}、遅れの下限 {d[0]:.2f} 秒でつなぐ {res[d[0]]}")
            if name == "15 kΩ":
                ok(f"遅らせてつなげば 178 V を保つ（{name}・効率 {eff}）", res[d[0]]["vo"] >= boost.HV - .5 and res[d[0]]["low"] >= boost.HV - 10, f"つないだあとの最小 {res[d[0]]['low']} V、終わり {res[d[0]]['vo']} V、入力 {res[d[0]]['vi']} V")
    out = (base.models()[0]["mA"] / 1e3 * base.MIN12) * boost.EFF / boost.HV - boost.HV / 446500
    for name in corners():
        res = {eff: late(d[0], out, eff, r) for eff in (.75, .65)}
        first = late(0., out, .75, r)
        ok(f"幅の端でも、遅らせてつなげば 178 V を保つ（15 kΩ、{name}）", all(x["vo"] >= boost.HV - .5 and x["low"] >= boost.HV - 10 for x in res.values()),
           f"効率 0.75 / 0.65 の終わり {res[.75]['vo']} / {res[.65]['vo']} V。はじめからつなぐと効率 0.75 でも {first['vo']} V" + ("（178 V に届かない）" if first["ms"] is None else ""))
    dly = V5S[0] - (leak("C63") + ILEAK) * val("R66", 1)
    okr = V5S[0] * val("R52", 1) / (val("R52", 1) + val("R51", -1))
    ok("ふだんは D62 が逆向きで、監視に響かない", dly - okr >= 1, f"C63 は {dly:.2f} V（C63 の漏れ {leak('C63')*1e6:.1f} µA と Q13 の漏れ {ILEAK*1e6:.0f} µA × R66 を引いた値）、監視の入力は {okr:.2f} V")


def fuse(istop):
    print("4. 案 A の電流（直列 30 Ω のあとを昇圧モジュールへ送る）")
    led = lambda r: (V5S[1] - VF[0] - 1.9) / (r * .95)                             # U14 の LED の最大。元の計算（2026-12-22_order/nch6300.py の logic）と同じ式
    dled = led(val("R53")) - led(130)                                             # 元の計算は R53 = 130 Ω。値を替えた分を足す
    i71 = V12S[1] / val("R71", -1)                                                # 遅れの掛け直しの R71（二次側 12 V から直接。検出が引いている間は Q14 が全部を流す）
    logic = boost.LOGIC + istop + dled + i71
    r = (val("R60", -1), val("R60", 1))
    watts = [m["mA"] / 1e3 * base.MIN12 for m in base.models()]
    st = [boost.steady(r[1], w) for w in watts]
    short, edge = V12S[1] / r[0], V12S[0] / (2 * r[1])                             # short は最大（R60 の下限・電源の上限）。抵抗と電源の負担を見るのに使う
    weak = V12S[0] / r[1]                                                          # 短絡の電流の最小（R60 の上限・電源の下限、ヒューズ 0 Ω）。ヒューズが切れるかはこちらで見る
    print(f"  ふだん {[s['mA'] for s in st]} mA（15 kΩ / 22 kΩ、効率 75%）。効率が下がった限界で {edge*1e3:.0f} mA。モジュールの入力の短絡で {weak*1e3:.0f}〜{short*1e3:.0f} mA（ヒューズ 0 Ω、R60 は冷えた値）")
    print(f"  R60 の損失 W: ふだん {[s['loss'] for s in st]}、限界 {edge*edge*r[1]:.2f}、短絡 {short*short*r[0]:.1f}（定格 7 W）")
    ok("モジュールが壊れても、D1 に渡る電力は 5 W に届かない", V12S[1] ** 2 / (4 * r[0]) <= 5, f"直列抵抗を通して渡せる上限 {V12S[1]**2/(4*r[0]):.2f} W")
    for f in (.125, .160):
        print(f"  ヒューズ T{f*1e3:.0f} mA: ふだんは定格の {st[0]['mA']/f/10:.0f}%（元の下書きの目安は 75% 以下）、短絡は {weak/f:.2f}〜{short/f:.2f} 倍（{BLOW} 倍以上なら 2 分以内に切れる）、限界は {edge/f:.2f} 倍")
    if st[0]["mA"] / 1e3 > .125 * .75: print("  指摘: 元の下書きの T125 mA は、案 A ではふだんの電流が目安（75%）を超える。定格の見直しが要る")
    print(f"  ヒューズの抵抗を 0 Ω と置けば、T160 mA はふだん 75% 以下で、短絡は最小でも {BLOW} 倍以上（{weak*1e3:.0f} mA ≥ {BLOW*160:.0f} mA）。実物の抵抗を入れた合否は下の検査（前の版は、この 0 Ω の値で合格としていた）")
    rtot = V12S[0] / (BLOW * .160)                                                 # 短絡で定格の BLOW 倍を流せる直列の抵抗の合計の上限
    room = (rtot - r[1], rtot - r[1] * (1 + R60_HOT) - HOLDER)
    print(f"  短絡で T160 mA が切れる条件: 直列の抵抗の合計 ≤ {rtot:.3f} Ω（電源の下限 {V12S[0]:.3f} V ÷ {BLOW*160:.0f} mA）。R60 の上限 {r[1]:.1f} Ω を引くと、足せるのは {room[0]:.4f} Ω まで")
    print(f"    R60 が熱くなる分 +{R60_HOT*100:.0f}%（{r[1]*R60_HOT:.2f} Ω）とホルダ・線 {HOLDER} Ω を引くと、ヒューズ自身（切れる直前の熱い状態）に残るのは {room[1]:.2f} Ω。どちらも置いた値で、R60 とホルダの型番を決めて資料で確かめる")
    for x in (1., 2., room[1], room[0]):
        i = V12S[0] / (r[1] * (1 + R60_HOT) + HOLDER + x)
        print(f"    ヒューズが {x:.2f} Ω のとき: 短絡の最小 {i*1e3:.0f} mA = 定格の {i/.160:.2f} 倍、R60 の損失 {i*i*r[1]*(1+R60_HOT):.1f} W" + ("" if i >= BLOW * .160 else "  ← 切れるとは言えない（目安の 2.1 倍に届かない）"))
    print(f"    PS1 は短絡の最大でも定格の内（下の検査）なので、出力は下限 {V12S[0]:.3f} V を保つと置いた。この下限に負荷・温度の分が入っているかは資料と未照合")
    floor = lambda rt: boost.EFF * watts[0] * 4 * rt / base.MIN12 ** 2      # 定電力の負荷に解が残る効率の下限（15 kΩ 案）。直列の抵抗に比例する
    print("  ヒューズ自身の抵抗（動作時）は R60 と直列に入る。足したときの効率の下限（15 kΩ 案）: " + "、".join(f"{x} Ω で {floor(r[1] + x):.2f}" for x in (0, 1, 2, 4, 6)) + f"（1 Ω につき {floor(1):.3f}）")
    print("  効率の下限を保てるヒューズの抵抗: " + "、".join(f"下限 {f:.2f} なら {f / floor(1) - r[1]:.1f} Ω まで" for f in (.65, .70, .75)) + "。ヒューズの型番と抵抗は未定で、上の「ふだん」「限界」は抵抗 0 Ω での値")
    print("  候補のシリーズ（Littelfuse 218、遅断）の値で見る。抵抗は冷えた値の代表で、動作時と切れる直前はこれより大きい。「定格で」は、定格電流での電圧降下の最大から出した抵抗の上限")
    fit = {}
    for f, (cold, drop) in F218.items():
        i = V12S[0] / (r[1] * (1 + R60_HOT) + HOLDER + cold)                       # 短絡の最小（ヒューズは冷えた抵抗のまま、という甘い側）
        back = PS1_LIM * .5 / f                                                    # R60 が短絡したとき、PS1 の制限（代表値）で流せる電流
        fit[f] = (st[0]["mA"] / 1e3 <= f * .75, floor(r[1] + cold) <= FLOOR, i >= BLOW * f)
        print(f"    T{f*1e3:.0f} mA: 冷えた抵抗 {cold:.2f} Ω（定格で {drop/f:.1f} Ω 以下）。ふだんは定格の {st[0]['mA']/f/10:.0f}%" + ("" if fit[f][0] else " ✗") + f"、効率の下限 {floor(r[1] + cold):.2f}（定格の抵抗なら {floor(r[1] + drop/f):.2f}）" + ("" if fit[f][1] else " ✗")
              + f"、短絡の最小 {i*1e3:.0f} mA = {i/f:.2f} 倍" + ("" if fit[f][2] else " ✗") + f"。R60 が短絡したときは PS1 の制限 {PS1_LIM*500:.0f} mA（代表値）で {back:.1f} 倍")
    pmax = V12S[1] ** 2 / (4 * (r[0] + HOLDER))
    print(f"  ヒューズに渡せる電力の上限は {pmax:.2f} W（R60 の下限・電源の上限で、ヒューズの抵抗が R60 と同じになったとき）。資料の T160 mA の「定格の 1.5 倍での損失の最大」は {F218_W15} W で、1.5 倍は 60 分以上切れない電流")
    print(f"    → 抵抗が大きい個体は、モジュールの入力が短絡しても 1.5 倍（{.160*1.5*1e3:.0f} mA）まで流れず、切れない。直列抵抗で電流を抑える形では、短絡を切る役をヒューズに持たせられない")
    print(f"  遮断の定格は {F218_BREAK[0]:.0f} A・交流 {F218_BREAK[1]:.0f} V。直流の定格は資料に無い（ここで切る電流は PS1 の制限の {PS1_LIM*500:.0f} mA 程度・12 V）")
    ok("候補の T160 mA（Littelfuse 218）が、型番を決める条件（ふだん 75% 以下・効率の下限 {:.2f} 以下・短絡で {} 倍以上）に入る".format(FLOOR, BLOW), all(fit[.160]),
       "入らない: 冷えた抵抗でも効率の下限が {:.2f}、短絡は {:.2f} 倍。3 つとも入る定格はこのシリーズに無い（{}）。ヒューズの扱いは審査で決める（README の「ヒューズ」）".format(
           floor(r[1] + F218[.160][0]), V12S[0] / (r[1] * (1 + R60_HOT) + HOLDER + F218[.160][0]) / .160, "、".join(f"T{f*1e3:.0f} は{'・'.join(n for n, x in zip(('ふだん', '効率', '短絡'), fit[f]) if not x)}が外れ" for f in F218)))
    dt = ((1 - V12S[0] / 12) - PS1_TOL[0]) / PS1_TOL[1]
    ok("PS1 の出力の幅（±1.9 %）が、資料の誤差の合計を含む", dt >= 0, f"設定・入力・負荷の合計 ±{PS1_TOL[0]*100:.1f} %（最大）。残りの {((1-V12S[0]/12)-PS1_TOL[0])*100:.1f} % は温度 ±{dt:.0f} K の分（±{PS1_TOL[1]*100:.2f} %/K）。抵抗に置いた ±35 K なら ±{(PS1_TOL[0]+35*PS1_TOL[1])*100:.1f} %（{12*(1-PS1_TOL[0]-35*PS1_TOL[1]):.3f}〜{12*(1+PS1_TOL[0]+35*PS1_TOL[1]):.3f} V）。リップル 40 mV（代表値）は入れていない")
    direct = sum(val(c) for c, x in PART.items() if x.get("kind") in ("C", "CP") and "V12S" in x["pins"].values())
    ok("PS1 の出力に直接つながる容量が、資料の上限の内", 1.2 * direct <= PS1_CAP, f"{direct*1e6:.2f} µF（+20 % で {1.2*direct*1e6:.1f} µF）≤ {PS1_CAP*1e6:.0f} µF。モジュールの入力の {boost.CIN*1e6:.0f} µF は R60 の後ろなので、抵抗の負荷として下の検査で見る")
    ok("急な接続・短絡でも PS1 の定格の内", logic + short <= .5, f"二次側 5 V の分と R71 で {logic*1e3:.1f} mA ＋ {short*1e3:.1f} mA = {(logic+short)*1e3:.1f} mA ≤ 500 mA（余り {(.5-logic-short)*1e3:.1f} mA。R60 の下限 {r[0]:.1f} Ω、ヒューズの抵抗は 0 Ω と置いた）")
    load = logic + edge
    ok("PS1（THM 6-1212、500 mA）の電流", load <= .5 * .8, f"二次側 5 V の分と R71 で {logic*1e3:.1f} mA（うち止める線の検出 {istop*1e3:.1f} mA、R53 を {val('R53'):.0f} Ω にした分 {dled*1e3:.1f} mA、12 V から直接取る R71 {i71*1e3:.2f} mA）＋ 昇圧の限界 {edge*1e3:.0f} mA = {load*1e3:.0f} mA ≤ 定格の 80%")
    print("  PS1 の入力側（V12C）: 入力の電力 = 二次側の電流 × 出力の上限 12.228 V ÷ 効率 0.89、電流 = 電力 ÷ V12C（ふだんと限界の二次側の電流は出力が下限 11.772 V のときの値で、掛ける電圧は上限。悪い側に寄せた組み合わせで、12 V で換算するより約 2% 大きい）")
    for name, i in (("ふだん", logic + st[0]["mA"] / 1e3), ("限界", load), ("短絡", logic + short), ("PS1 の制限", PS1_LIM * .5)):
        w = i * V12S[1] / PS1_EFF
        print(f"    {name}: 二次側 {i*1e3:.0f} mA、入力 {w:.2f} W、V12C 12 V で {w/12*1e3:.0f} mA、{V12C[0]} V で {w/V12C[0]*1e3:.0f} mA")
    return logic, st[0]["mA"] / 1e3


def again(sl, logic, run):
    print("5. 動作中に二次側 5 V が下がったとき（目安。7805 の落差・Q21 の容量は仮定で、U14 が切れる時間は資料と未照合。PS1 が止まる電圧は資料の幅）")
    gate = val("R61", 1) * CISS * log(V12C[1] / 1.)
    print(f"  監視が切れると、U21 の出力が切れて Q22 が切れ、Q21 のゲートが R61 で上がる: ゲートの容量 {CISS*1e9:.0f} nF と置いて、しきい値の下の側 1 V まで {gate*1e6:.0f} µs（これに U14 が切れる時間が足される）")
    bleed = boost.HV ** 2 / 446500 / boost.EFF
    for name, i in (("表示が点いていた", logic + run), ("表示が消えていた", logic + bleed / V12S[0])):
        w = i * V12S[1] / PS1_EFF
        t = [val("C30") * (V12C[0] - x) / (w / V12C[0]) * 1e3 for x in PS1_STOP[::-1]]
        print(f"  Q21 が切れてから PS1 の入力（C30 {PART['C30']['value'].split()[0]}）が、PS1 の止まる {PS1_STOP[1]}〜{PS1_STOP[0]:.0f} V に下がるまで（{name}。入力 {w/V12C[0]*1e3:.0f} mA）: {t[0]:.2f}〜{t[1]:.2f} ms")
    tau = boost.COUT * 446500
    disp = base.models()[0]["mA"] / 1e3 * base.MIN12 * boost.EFF / boost.HV - boost.HV / 446500
    print(f"  この間に 5 V が戻れば Q21 は入り直し、高圧はほとんど下がっていない: 昇圧が止まっていても 1 ms で {boost.HV*(1-exp(-1e-3/tau)):.2f} V（表示の電流 {disp*1e3:.2f} mA が流れ続けても {(disp+boost.HV/446500)*1e-3/boost.COUT:.2f} V）")
    print(f"  戻らなければ PS1 が止まり、保持は V12C を入れ直すまで戻らない。二次側 12 V が 5 V ＋ {DROP5:.0f} V を割ると 5 V が下がり、{sl['on']:.2f}〜{sl['off']:.2f} V で止める線を放す")
    print(f"  昇圧が止まったあとの高圧（COUT {boost.COUT*1e6:.1f} µF と放電の抵抗 446.5 kΩ。モジュールの実物の値は未測定）: 時定数 {tau:.2f} 秒、60 V まで {tau*log(boost.HV/60):.1f} 秒、30 V まで {tau*log(boost.HV/30):.1f} 秒")
    print(f"  起動の窓（2 章）の間は保持なしで Q21 が通るので、その間に 5 V が低いまま昇圧が動くのを止めるのは止める線だけ: {sl['off']:.2f} V 以下なら必ず止まる（前の版は 1.93 V 以下）")


def clampx(v5, vref, side, dv):
    """D62 が監視の入力を離す C63 の電圧: 監視の入力がちょうど vref のときに D62 を流れる電流から順電圧を出して引く。"""
    return vref - NVT * log(((v5 - vref) / val("R51", side) - vref / val("R52", -side)) / IS + 1) - dv


def drain(x, t=None, to=None, v12=V12S[0], v5=V5S[1], dt=2e-5):
    """検出が放している間（Q13 が入っている間）の C63 の電圧。遅い側: C63・R70・R71 は上限、hFE は下限、Q13 の飽和電圧は上限、R66 と分圧から入る電流は多め（D62 の順電圧を 0 と置く）。
    t を渡すと t 秒後の電圧、to を渡すとその電圧に下がるまでの秒（3 秒で届かなければ None）。"""
    c, r66, r51, r52, r70 = val("C63", 1), val("R66", -1), rr("R51", -1), rr("R52", 1), val("R70", 1)
    cap, n = HFE * max(0., v12 - VBE_ON) / val("R71", 1), 0
    while (n * dt < t) if to is None else (x > to and n * dt < 3):
        x += dt / c * ((v5 - x) / r66 + max(0., (v5 - x) / r51 - x / r52) - min(cap, max(0., x - SAT) / r70)); n += 1
    return x if to is None else n * dt if x <= to else None


def bump(dips, eff, r, load, st=None, xok=0., tail=.6, dt=4e-6):
    """遅れの掛け直しを入れた形で、動作中に止める線の検出が放したときの高圧。dips =（放している秒、引いている秒）の並びで、最後に tail 秒だけ引いたままにする。
    late() と同じ昇圧の式に C63 を足した。放している間は昇圧が止まって表示も消え、Q13 が C63 を放電する（drain() と同じ遅い側）。引いている間は R66 と分圧から充電する（速い側: C63 は下限、D62 の順電圧は 0.45 V と置く）。
    表示は、検出が引いていて C63 が xok 以上のときだけつながる（早くつながる側）。放電は遅い側・充電は速い側で、同じ個体では同時に起こらない組み合わせ。
    st（PS1・昇圧の入力・高圧・C63 の電圧）を渡さなければ、電源を入れて 0.3 秒で表示をつなぎ、0.9 秒たった状態を返す（C63 は 5 V の上限まで充電済みと置く）。"""
    v12, vi, vo, x = st or (0., 0., 0., 0.)
    c12, k = 10.33e-6, boost.TON / (2 * boost.L) * boost.TON / (boost.TON + boost.TOFF)
    cdn, cup, r66, r51, r52, r70, v5 = val("C63", 1), val("C63", -1), val("R66", -1), rr("R51", -1), rr("R52", 1), val("R70", 1), V5S[1]
    cap, low, dip, wait, xend, t = HFE * (V12S[0] - VBE_ON) / val("R71", 1), 1e9, 1e9, 1e9, x, 0.
    for span, pull in ([y for a, b in dips for y in ((a, False), (b, True))] + [(tail, True)] if st else [(.9, True)]):
        since = None if pull else 0.
        for n in range(round(span / dt)):
            i = (v12 - vi) / r
            want = boost.LOGIC * (v12 > 7) + i + c12 * (base.MIN12 * (1 if st else min(1, t / .03)) - v12) / dt
            v12 += dt / c12 * (min(.75, max(0, want)) - boost.LOGIC * (v12 > 7) - i)
            on = pull and (x >= xok if st else t >= .3)
            ld = load if on else 0.
            need = (vo * vo / 446500 + ld * vo * vo / boost.HV) / eff / max(vi, 1e-9)
            draw = 0. if not pull or vi <= 3 else min(k * vi, need) if vo >= boost.HV else k * vi
            vi += dt / boost.CIN * (i - draw)
            if vo < v12: vo = v12
            vo += dt * (eff * vi * draw / max(vo, 5) - vo / 446500 - ld * vo / boost.HV) / boost.COUT
            if pull: x += dt / cup * ((v5 - x) / r66 + max(0., (v5 - x - .45) / r51 - (x + .45) / r52))
            else: x += dt / cdn * ((v5 - x) / r66 + max(0., (v5 - x) / r51 - x / r52) - min(cap, max(0., x - SAT) / r70)); xend = x
            t += dt; dip = min(dip, vo)
            if on and st:
                low = min(low, vo)
                if since is None: wait, since = min(wait, n * dt), 0.
    if not st: return (v12, vi, vo, v5)
    return dict(low=round(low, 1), dip=round(dip, 1), vo=round(vo, 1), vi=round(vi, 2), x=round(xend, 2), wait=None if wait > 1e8 else round(wait * 1e3))


def rearm(sl, win):
    """昇圧が止まるたびに C63 を放電する形。(e) は所有者の 2026-12-24 09:06 の決定で、条件つきで card.json に入れた（Q13・Q14・R70〜R72。型番は未定）。(a)〜(c) は比べただけの形。"""
    print("6. 昇圧が止まるたびに点灯の遅れを掛け直す（Q13・Q14・R70〜R72。条件つきで下書きに入れた。審査の 2）")
    bare, edge = reach(val("R60", 1))
    need = 1.5 * max(list(bare.values()) + list(edge.values())) / 1e3
    low = lambda x0: min(delay(V5S[1], VREF[0], val("C63", -1), -1, dv, x0=x0) for dv in DV)
    a, b = 0., 3.
    for _ in range(14):
        m = (a + b) / 2
        a, b = (m, b) if low(m) >= need else (a, m)
    print(f"  掛け直しが無い形: C63 に {a:.2f} V より多く残ると、遅れの下限が {need*1e3:.0f} ms（高圧が上がる時間の 1.5 倍）に足りない。D63 の順電圧を 0.5〜0.7 V と置くと、5 V の底が {a-.7:.2f}〜{a-.5:.2f} V より高い場合（{sl['off']:.2f} V より上では昇圧が止まらないので関係しない）")
    for x in (1., 1.5, 2.):
        print(f"    C63 に {x} V 残ったときの遅れの下限: {low(x):.2f} 秒")
    full = V5S[1]
    print("  比べただけの形（下書きには入れていない）")
    # (a) DLY から Q12 のコレクタ（SD_C）へダイオード
    sdb = (full - .7) * val("R56", 1) / (val("R55", -1) + val("R56", 1))
    print(f"  (a) DLY から SD_C へダイオード 1 本: 放電の電流が R55 を通って Q11 のベースへ入り、SD_B は {sdb:.2f} V（{VBE_OFF} V 以下でないと Q11 が切れていると言えない）→ 止めている間に止める線を引く。使えない")
    # (b) PNP のエミッタフォロワ（ベースを SD_C へ）
    print(f"  (b) PNP 1 個（エミッタ DLY、ベースを抵抗で SD_C）: 充電の始めにベース—エミッタ間へ逆向きに最大 {full:.2f} V。小信号トランジスタの逆耐圧は型番ごとの値で、未照合（5 V の品が多い）→ 型番を決めないと使えると言えない")
    # (c) NPN 1 個を止める線で駆動（コレクタ DLY、ベースを Rb で止める線）
    for rb in (100e3, 10e3):
        rx = SHDN_H / ((5. - SHDN_H) / RPU[2] - (SHDN_H - .6) / rb)
        ib = (SHDN_H - VBE_ON) / rb; t = val("C63", 1) * (full - a) / (ib * HFE)
        print(f"  (c) NPN 1 個を止める線で駆動、ベースの抵抗 {rb/1e3:.0f} kΩ: 止める線が {SHDN_H} V に届く Rx の下限は {RPU[2]*SHDN_H/(5.-SHDN_H)/1e3:.1f} → {rx/1e3:.1f} kΩ（入力 5 V）。止める線が {SHDN_H} V しか無いと、ベース {ib*1e6:.0f} µA・hFE {HFE} で C63 を {a:.2f} V まで下げるのに {t:.2f} 秒")
    # ---- (e) 下書きに入れた形: 放電の Q13 を二次側 12 V から R71 で駆動し、検出が引いている間（SD_C が H）は Q14 が Q13 のベースを落とす ----
    assert [PART[q]["pins"] for q in ("Q13", "Q14")] == [{"1": "GNDS", "2": "DLY_B", "3": "DLY_C"}, {"1": "GNDS", "2": "DLY_HB", "3": "DLY_B"}], "Q13・Q14 のつなぎ方を替えたら式を見直す"
    assert (PART["R70"]["pins"], PART["R71"]["pins"], PART["R72"]["pins"]) == ({"1": "DLY", "2": "DLY_C"}, {"1": "V12S", "2": "DLY_B"}, {"1": "SD_C", "2": "DLY_HB"})
    print(f"  (e) 下書きに入れた形（R70 {PART['R70']['value']} Ω、R71 {PART['R71']['value']}Ω、R72 {PART['R72']['value']}Ω）。二次側 12 V で動くので、5 V の底にも Rx にもよらない")
    i14 = (sl["off"] - SAT - VBE_ON) / val("R72", 1); k14 = V12S[1] / val("R71", -1) / i14
    ok(f"検出が引いている間は Q14 が飽和して Q13 を切る（Q12 が入っていることがある最も低い {sl['off']:.2f} V でも）", k14 <= BETA,
       f"ベース {i14*1e6:.1f} µA、コレクタ {V12S[1]/val('R71',-1)*1e3:.3f} mA、コレクタ ÷ ベース = {k14:.2f} ≤ {BETA}。Q13 のベースは飽和電圧 {SAT} V ≤ {VBE_OFF} V。R72 が候補の 100 kΩ のままだと {k14*100e3/val('R72'):.1f} で余りが無い")
    sdc = (V5S[1] / rr("R69", -1) + ILEAK) * (val("R55", 1) + val("R56", 1))
    ok("検出が放している間は Q14 が切れている", sdc <= VBE_OFF, f"SD_C に残るのは、R69 を通る電流（多めに 5 V の上限 ÷ R69）と Q12 の漏れ {ILEAK*1e6:.0f} µA が R55・R56 に作る {sdc*1e3:.0f} mV ≤ {VBE_OFF*1e3:.0f} mV（Q11 のベースはこれより低い）")
    i13 = (V12S[0] - VBE_ON) / val("R71", 1); into = V5S[1] / val("R66", -1) + V5S[1] / rr("R51", -1); floor = SAT + into * val("R70", 1)
    ok("検出が放している間は Q13 が飽和して C63 を低く保つ", into / i13 <= BETA and floor <= a,
       f"ベース {i13*1e3:.3f} mA、R66 と分圧から入る電流は多めに {into*1e3:.2f} mA、比 {into/i13:.2f} ≤ {BETA}。C63 の底は {floor:.2f} V ≤ {a:.2f} V")
    ipk = V5S[1] / val("R70", -1)
    ok("放電の電流が Q13 の条件（100 mA 以上を流せる品）の内", ipk <= .1 * .8, f"最大 {ipk*1e3:.0f} mA（5 V の上限 ÷ R70 の下限）≤ 100 mA の 80 %。1 回の放電で R70 が受けるのは {val('C63',1)*V5S[1]**2/2*1e3:.1f} mJ 以下")
    t79, t25 = drain(V5S[1], to=a), drain(V5S[1], to=floor + .05)
    print(f"    遅い側の放電（C63 +20 %、hFE {HFE}、12 V の下限、入る電流は多め）: はじめは Q13 が流せる {HFE*i13*1e3:.1f} mA で下がり、{a:.2f} V まで {t79*1e3:.0f} ms、底の近く（{floor+.05:.2f} V）まで {t25*1e3:.0f} ms")
    print(f"    その間の高圧の下がり（表示は消えていて、分圧の抵抗だけ）: {a:.2f} V までで {boost.HV*(1-exp(-t79/(boost.COUT*446500))):.1f} V、底の近くまでで {boost.HV*(1-exp(-t25/(boost.COUT*446500))):.1f} V")
    again_ = low(floor)
    ok("放電のあとの遅れの下限", again_ >= need, f"C63 に底の {floor:.2f} V が残るとして {again_:.2f} 秒 ≥ {need*1e3:.0f} ms")
    wl = [delay(V5S[1], VREF[0], val("C63", -1), -1, 0., x0=x, dt=1e-4) for x in (SAT, .95)]
    ok("同じ式を Wolfram で解いた値（delay.wl、順電圧のずれ 0）と 1 ms 以内で合う", SAT == .25 and max(abs(x - y) for x, y in zip(wl, (.3524, .2490))) < 1e-3, f"0.25 V 残り {wl[0]:.4f} / 0.3524 秒、0.95 V 残り {wl[1]:.4f} / 0.2490 秒")
    x20, t10 = drain(V5S[1], t=.02), drain(V5S[1], to=1.)
    WL4 = (4.6770, 3.5558, .3323, 36.672, 2.6903)   # stop_line.wl（Q14 の比、Q13 の比、C63 の底 V）と delay.wl（5.25 V から 1.0 V までの ms、20 ms 後の V）の結果
    ok("掛け直しの値も Wolfram と合う（比 0.01、電圧 1 mV、時間 0.1 ms 以内）", abs(k14 - WL4[0]) < .01 and abs(into / i13 - WL4[1]) < .01 and abs(floor - WL4[2]) < 1e-3 and abs(t10 * 1e3 - WL4[3]) < .1 and abs(x20 - WL4[4]) < 1e-3,
       f"Q14 の比 {k14:.4f} / {WL4[0]}、Q13 の比 {into/i13:.4f} / {WL4[1]}、底 {floor:.4f} / {WL4[2]} V、5.25 V から 1.0 V まで {t10*1e3:.2f} / {WL4[3]} ms、20 ms 後 {x20:.4f} / {WL4[4]} V")
    # ---- 審査に残す 4 点（設計側の 2026-12-24 03:51・09:52 の指定。所有者の決定の条件）----
    print("  審査に残す 4 点の材料（計算だけ。合格は「この模型と仮定のもとで」の意味）")
    xok = min(clampx(V5S[1], VREF[0], -1, dv) for dv in DV)
    slow = V5S[1] - HFE * i13 * .02 / val("C63", 1); fast = 5. - HFE * (V12S[1] - .95) / val("R71", -1) * .02 / val("C63")
    print(f"  (1) 短い低下の繰り返し: 表示がすぐつながるのは、C63 が {xok:.2f} V 以上（D62 が監視の入力を離す電圧の下の端）残っているとき")
    print(f"    10 ms の低下 2 回（間に充電しない）のあとの C63: 入る電流を数えなければ {fast:.2f}〜{slow:.2f} V（設計側の 1.46〜2.68 V と同じ置き方。速い側は 5.0 V・100 µF・12 V の上限・ベース—エミッタ間 0.95 V、遅い側は 5.25 V・120 µF・12 V の下限、どちらも hFE {HFE}）。R66 と分圧から入る電流を数えると遅い側は {x20:.2f} V")
    out = (base.models()[0]["mA"] / 1e3 * base.MIN12) * boost.EFF / boost.HV - boost.HV / 446500
    r = val("R60", 1); st = {eff: bump((), eff, r, out) for eff in (.65, .75)}
    passed = lambda res: res["vo"] >= boost.HV - .5 and res["low"] >= boost.HV - 10
    for eff, spans in ((.65, (.005, .02, .04, .075, .3)), (.75, (.02, .075))):
        res = {T: bump(((T, 0.),), eff, r, out, st[eff], xok) for T in spans}
        ok(f"1 回の低下（15 kΩ、効率 {eff}）のあと、表示がつながっても 178 V を保つ", all(passed(x) for x in res.values()),
           "、".join(f"{T*1e3:.0f} ms: C63 {x['x']} V・待ち {x['wait']} ms・つながっている間の最小 {x['low']} V（止まっている間の底 {x['dip']} V）" for T, x in res.items()) + f"。終わりは全部 {min(x['vo'] for x in res.values())} V 以上")
    for name, dips in (("10 ms 止まり 10 ms 動く × 2", ((.01, .01),) * 2), ("5 ms 止まり 5 ms 動く × 10", ((.005, .005),) * 10), ("20 ms 止まり 200 ms 動く × 3", ((.02, .2),) * 3), ("2 ms 止まり 100 ms 動く × 6", ((.002, .1),) * 6)):
        x = bump(dips, .65, r, out, st[.65], xok)
        ok(f"低下の繰り返し（{name}。15 kΩ、効率 0.65）でも 178 V を保つ", passed(x), f"最後の低下のあとの C63 {x['x']} V、待ちの最小 {x['wait']} ms、つながっている間の最小 {x['low']} V（底 {x['dip']} V）、終わり {x['vo']} V・入力 {x['vi']} V")
    for name in corners():
        s0 = bump((), .65, r, out); res = {T: bump(((T, 0.),), .65, r, out, s0, xok) for T in (.02, .075)}
        ok(f"幅の端でも、低下のあと 178 V を保つ（15 kΩ、効率 0.65、{name}）", all(passed(x) for x in res.values()), "、".join(f"{T*1e3:.0f} ms: 最小 {x['low']} V・終わり {x['vo']} V" for T, x in res.items()))
    print(f"    止まっている間、C63 は {HFE*i13/val('C63',1):.0f} V/秒以上で下がり、動いている間の戻りは {(into)/val('C63',-1):.0f} V/秒以下。止まる割合が {into/val('C63',-1)/(HFE*i13/val('C63',1)+into/val('C63',-1))*100:.0f} % を超える繰り返しでは C63 は下がる一方で、{xok:.2f} V を割ったあとは続けて動くまで表示がつながらない")
    print("  (2) Q13 の開放（R70・R71 の開放、Q13 の B–E 短絡も同じ）: 放電が働かず、掛け直しが無い形（上の最初の行）に戻る。止める線・監視・道筋 2 には響かない。ふだんの動作には現れないので、確かめ方の 3 で見る")
    print("  (3) Q14 の固着: C–E 短絡は Q13 が入らず (2) と同じ。開放・B–E 短絡・R72 の開放は Q13 が入ったままで、C63 が上がらず点灯しない（窓が終わると道筋 2 が切る。止まる側）")
    print(f"      U18 か Q12 が通ったままの故障（粗い検出）と重なると、SD_C が H のままで Q14 が入り続け、掛け直しは働かない（二重の故障。掛け直しが無い形と同じ）")
    print("  (4) 二次側 12 V の低下: Q13 のベースの電流が減り、放電が遅くなる。5 V は 12 V を超えないと置き（7805 の低い入力での出力は未照合）、C63 のはじめは 5 V ＋ D63 の順電圧 0.7 V 以下")
    for v in (V12S[0], 9., 7., 5., 3., 2., 1.5, 1.2, 1.0, VBE_ON):
        v5 = min(V5S[1], v); x0 = min(V5S[1], v5 + .7) if v < 7 else V5S[1]; t = drain(x0, to=a, v12=v, v5=v5)
        print(f"    12 V が {v:.2f} V: Q13 のベース {max(0, v-VBE_ON)/val('R71',1)*1e6:.0f} µA、C63 は {x0:.2f} V から {a:.2f} V まで " + (f"{t*1e3:.0f} ms（その間の高圧の下がり {boost.HV*(1-exp(-t/(boost.COUT*446500))):.1f} V）" if t is not None else "下がらない（Q13 が入らない。残りは D63 が決める 5 V の底 ＋ 順電圧で、掛け直しが無い形と同じ）  ← 残る"))
    s = (base.MIN12, base.MIN12, boost.HV * exp(-2. / (boost.COUT * 446500)), VBE_ON + .7)
    x = bump((), .65, r, out, s, xok)
    print(f"    残る例: 12 V が {VBE_ON} V 前後に 2 秒とどまってから戻る。高圧 {s[2]:.0f} V・C63 {s[3]:.1f} V から動き出し、表示は {x['wait']} ms でつながって、終わりは {x['vo']} V（効率 0.65。" + ("178 V を保つ" if passed(x) else "178 V に届かない。暗く点く側") + "）")
    print("    この帯は掛け直しを入れる前からあり、入れても変わらない。PS1 が止まれば二次側は負荷で 0 V へ向かうので、とどまるのは別の故障があるときと見ている（計算していない）")


if __name__ == "__main__":
    sl = stop_line()
    win = hold()
    dark(win)
    again(sl, *fuse(sl["istop"]))
    rearm(sl, win)
    print("\n" + (f"不合格 {len(fails)} 件: {fails}" if fails else "全部合格（机上計算。型番未定の部品の値は仮定）"))
    raise SystemExit(bool(fails))
