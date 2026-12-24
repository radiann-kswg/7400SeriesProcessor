"""二次側のヒューズの次善の 2 案を比べる（2026-12-30 の二者 DR の議題 4 の材料）。
案 1 = 条件の前提の見直し（ヒューズを R60 が短絡したときの後備と割り切る）、案 2 = ヒューズ以外の保護方式（V12M の下がりを見て、今ある遮断と保持で切る）。
式と定数は ../2026-12-23_boost_stop/check_stop.py と fuse_series.py のもの。図・検査・部品表は変えない。机上の計算で審査前。

    python3 -B fallback.py > fallback.md
"""
import contextlib, io, itertools, shutil, subprocess, tempfile
from math import log
from pathlib import Path
import fuse_series as F
S = F.S; B = S.boost

R60 = (S.val("R60", -1), S.val("R60", 1)); V = S.V12S
W = [m["mA"] / 1e3 * S.base.MIN12 for m in S.base.models()][0]                  # 15 kΩ 案の昇圧の入力の電力（効率 75 %）
NORMAL = B.steady(R60[1], W)["mA"] / 1e3
RATED, LIMIT = .5, S.PS1_LIM * .5                                               # PS1 の定格の出力と、制限の代表値
E24 = {"R73": 10e3, "R74": 6.2e3}                                               # 案 2 の分圧（候補の値。±1 %）
LEAK = 1e-6                                                                     # D64 の逆向きの漏れ（置いた値。資料は未照合）
floor = lambda rt: B.EFF * W * 4 * rt / S.base.MIN12 ** 2


def diode_v(i, dv): return S.NVT * log(i / S.IS + 1) + dv     # check_stop.py の D62 と同じ式


def trip(v5, vref, r51, r52, iref, rth, k, dv):
    """監視の入力がちょうど vref になる V12M。D64 が引く電流 = R51 から入る分 − R52 と U17 へ出る分。"""
    i = (v5 - vref) / r51 - vref / r52 - iref
    return None if i <= 0 else (vref - diode_v(i, dv) - i * rth) / k


def band(ra, rb):
    """正常から異常へ切り替わる V12M の幅。5 V は監視が正常と見る範囲（4.75〜5.25 V）の両端。rb = None なら分圧なし（ra だけ直列）。"""
    out = []
    for v5, vref, s1, s2, iref, dv, sa, sb in itertools.product(S.V5S, S.VREF, (-1, 1), (-1, 1), (0, S.IREF), S.DV, (-1, 1), (-1, 1)):
        a = ra * (1 + sa * (.01 + S.TCR)); b = rb and rb * (1 + sb * (.01 + S.TCR))
        rth, k = (S.par(a, b), b / (a + b)) if b else (a, 1.)
        x = trip(v5, vref, S.rr("R51", s1), S.rr("R52", s2), iref, rth, k, dv)
        if x is not None: out.append(x)
    return min(out), max(out)


def spice(ra, rb, v5, dv):
    """同じ節点を ngspice で解き、OKR が基準電圧の代表 2.495 V を切る V12M を読む（ダイオードの式の係数は同じ。ずれ dv は電圧源で入れる）。"""
    net = f"""* D64
V5 v5 0 {v5}
VM vm 0 0
R51 v5 okr 10k
R52 okr 0 12.1k
Ra vm x {ra}
Rb x 0 {rb}
VD okr a {dv}
D1 a x D4148
.model D4148 D(IS={S.IS} N=1.752)
.options TEMP=26.8 TNOM=26.8
.control
dc VM 0 12 0.001
meas dc vt when v(okr)=2.495
.endc
.end
"""
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "n.cir"; p.write_text(net)
        t = subprocess.run(["ngspice", "-b", str(p)], capture_output=True, text=True).stdout
    return float(next(l for l in t.splitlines() if l.startswith("vt")).split("=")[1].split()[0])


def dip(t_on, eff, load, r=R60[1], dt=4e-6, end=1.0):
    """check_stop.py の late() と同じ式で、表示をつなぐ直前からあとの V12M の最小を見る（late() は終わりの値しか返さない）。"""
    vin, c12 = S.base.MIN12, 10.33e-6; k = B.TON / (2 * B.L) * B.TON / (B.TON + B.TOFF); v12 = vi = vo = t = 0.; low = 1e9
    while t < end:
        i = (v12 - vi) / r; lg = B.LOGIC * (v12 > 7); v12 += dt / c12 * (min(.75, max(0, lg + i + c12 * (vin * min(1, t / .03) - v12) / dt)) - lg - i)
        ld = load if t >= t_on else 0.; need = (vo * vo / 446500 + ld * vo * vo / B.HV) / eff / max(vi, 1e-9)
        draw = 0. if vi <= 3 else min(k * vi, need) if vo >= B.HV else k * vi
        vi += dt / B.CIN * (i - draw); vo = max(vo, v12); vo += dt * (eff * vi * draw / max(vo, 5) - vo / 446500 - ld * vo / B.HV) / B.COUT; t += dt
        if t >= t_on: low = min(low, vi)
    return low


def main():
    with contextlib.redirect_stdout(io.StringIO()): sl = S.stop_line()
    print("# 二次側のヒューズ: 次善の 2 案（fallback.py の出力）\n\n机上の計算で審査前。✗ は条件の外。\n")
    # ---- 案 1 ----
    print("## 案 1: 条件の前提を見直す（ヒューズは R60 が短絡したときの後備）\n")
    print(f"ふだん {NORMAL*1e3:.0f} mA。R60 が短絡したときに流せる電流は、PS1 の定格 {RATED*1e3:.0f} mA までは確か、制限は代表値で {LIMIT*1e3:.0f} mA。2.1 倍以上で 2 分以内。抵抗は「冷えた値／定格電流での代表／定格電流での最大」。\n")
    print("|系列・定格|ふだん|抵抗 Ω|効率の下限（0.65 以下）|R60 が短絡して 500 mA|同 750 mA|モジュールの入力の短絡（R60 は正常）|")
    print("|---|---:|---:|---:|---:|---:|---:|")
    show = lambda xs, f: "／".join("—" if x is None else f(x) for x in xs)
    for name, rows in F.SERIES.items():
        for f in (.160, .200, .250, .315):
            c, t, m = rows[f]; xs = [c, t and t / f, m and m / f]
            sh = lambda x: V[0] / (R60[1] * (1 + S.R60_HOT) + S.HOLDER + x) / f
            print(f"|{name.split('（')[0]} T{f*1e3:.0f} mA|{NORMAL/f*100:.0f} %|{show(xs, lambda x: f'{x:.2f}')}|{show(xs, lambda x: f'{floor(R60[1]+x):.3f}' + ('' if floor(R60[1]+x) <= S.FLOOR else ' ✗'))}"
                  f"|{RATED/f:.2f} 倍" + ("" if RATED / f >= S.BLOW else " ✗") + f"|{LIMIT/f:.2f} 倍|{show(xs, lambda x: f'{sh(x):.2f} 倍')}|")
    # ---- 案 2 ----
    print("\n## 案 2: V12M の下がりを見て、今ある遮断と保持（道筋 2）で切る\n")
    fold = (V[0] / 2, V[1] / 2); bad = {}
    typ = V[0] / (1 + R60[1] * B.TON / (2 * B.L) * B.TON / (B.TON + B.TOFF)); bad["代表"] = typ
    for n in S.corners(): bad[n] = V[1] / (1 + R60[0] * B.TON / (2 * B.L) * B.TON / (B.TON + B.TOFF))
    low = {e: B.steady(R60[1], W * B.EFF / e)["vi"] for e in (.75, .65)}
    print(f"V12M の値: ふだん {low[.75]:.2f} V（効率 75 %）・{low[.65]:.2f} V（65 %）、定常の解が残る限界 {fold[0]:.2f}〜{fold[1]:.2f} V、短絡 約 0 V。高圧が上がらずに昇圧が吸い続ける状態（昇圧の式の見込み）は " + "、".join(f"{v:.2f} V（{n}）" for n, v in bad.items()) + "。\n")
    print("|形|足す部品|必ず切る V12M|必ず切らない V12M|短絡|吸い続ける状態（代表）|ふだん（効率 65 %）との余り|")
    print("|---|---|---:|---:|---|---|---:|")
    for name, ra, rb, parts in (("2a", 4.7e3, None, "D64・R73（2 個）"), ("2b", E24["R73"], E24["R74"], "D64・R73・R74（3 個）")):
        lo, hi = band(ra, rb)
        print(f"|{name}|{parts}|{lo:.2f} V 以下|{hi:.2f} V 以上|{'切る' if lo > 0 else '切れない'}|{'切る' if lo >= typ else '切るとは言えない'}|{low[.65]-hi:.2f} V|")
        assert hi < low[.65], name
    load = S.base.models()[0]["mA"] / 1e3 * S.base.MIN12 * B.EFF / B.HV - B.HV / 446500; hi = band(E24["R73"], E24["R74"])[1]; tr = {}
    for e in (.75, .65):
        tr[("代表", e)] = dip(.27, e, load)
        for n in S.corners(): tr[(n, e)] = dip(.27, e, load)
    n, x = min(tr.items(), key=lambda y: y[1])
    print(f"\n点灯の遅れの下限 0.27 秒で表示（{load*1e3:.2f} mA）をつないだあとの V12M の最小は {x:.2f} V（{n[0]}、効率 {n[1]*100:.0f} %。時間の幅 3 組 × 効率 2 通りのうち一番低いもの）で、2b が切らない {hi:.2f} V より {x-hi:.2f} V 上。")
    a, b = E24["R73"], E24["R74"]
    mine = [trip(v5, 2.495, 10e3, 12.1e3, 0, S.par(a, b), b / (a + b), dv) for v5 in S.V5S for dv in S.DV]
    if shutil.which("ngspice"):
        spc = [spice(a, b, v5, dv) for v5 in S.V5S for dv in S.DV]; d = max(abs(x - y) for x, y in zip(mine, spc))
        print(f"\n2b の代表の部品で、同じ節点を ngspice で解いた値との差は最大 {d*1e3:.1f} mV（5 V の両端 × ダイオードのずれの両端の 4 通り: " + "・".join(f"{x:.3f}" for x in spc) + " V）。")
        assert d < .02
    ls = band(a, b)[0]; print(f"\n- 2b で必ず切る短絡の抵抗: モジュールの入力が {ls*R60[0]/(V[1]-ls):.1f} Ω 以下（R60 の下限・電源の上限）。")
    print(f"- D64 の逆向きの漏れを {LEAK*1e6:.0f} µA と置くと、5 V の監視の下限は {LEAK*S.rr('R51',1)*1e3:.0f} mV 下がる（{sl['trip'][0]:.3f} V → {sl['trip'][0]-LEAK*S.rr('R51',1):.3f} V。止める線を必ず引く {sl['on']:.3f} V より上）。" if isinstance(sl['trip'], tuple) else "")
    print(f"- 分圧が V12M から取る電流: 最大 {V[1]/(a+b)*1e3:.2f} mA。")
    # D64 が短絡したとき、5 V の監視が切れる電圧
    def mon(vm, vref): rth, k = S.par(a, b), b / (a + b); return vref + 10e3 * (vref / 12.1e3 + (vref - vm * k) / rth)
    print("- D64 が短絡したときに 5 V の監視が切れる電圧（代表の部品）: " + "、".join(f"V12M {vm} V で {max(0, mon(vm, 2.495)):.2f} V" for vm in (8.43, 9.78, 12.23)) + "（0 は、5 V が無くなっても切れないという意味）。")
    pw = lambda vm: (V[1] - vm) ** 2 / R60[0]
    print(f"- R60 の損失: 短絡 {pw(0):.1f} W、代表の「吸い続ける状態」 {pw(typ):.1f} W。起動の窓（最大 4.60 秒）の間は切れないので、短絡のまま電源を入れると R60 に最大 {pw(0)*4.6:.0f} J。窓の後は、切れるまでに Q21 のゲートの 53 µs と U14 の時間（未照合）。ヒューズは 2.1 倍で 2 分以内（最大 {pw(0)*120:.0f} J）。")
    print(f"- R60 が短絡し、モジュールが {.200*S.BLOW*1e3:.0f} mA（T200 mA の 2.1 倍）を吸うとき、モジュールに入る電力は {.2*S.BLOW*V[1]:.1f} W。これより小さい電流では、T200 mA も案 2 も切れるとは言えない。")


if __name__ == "__main__":
    main()
