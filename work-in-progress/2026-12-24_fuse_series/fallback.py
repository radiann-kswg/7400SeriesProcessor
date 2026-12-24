"""二次側のヒューズの次善の 2 案を比べる（2026-12-30 の二者 DR の議題 4 の材料）。
案 1 = 条件の前提の見直し（ヒューズを R60 が短絡したときの後備と割り切る）、案 2 = ヒューズ以外の保護方式（V12M の下がりを見て、今ある遮断と保持で切る）。
式と定数は ../2026-12-23_boost_stop/check_stop.py と fuse_series.py のもの。図・検査・部品表は変えない。机上の計算で審査前。

    python3 -B fallback.py > fallback.md
"""
import contextlib, io, itertools, shutil, subprocess, tempfile
from math import ceil, floor as fl, log
from pathlib import Path
import fuse_series as F
S = F.S; B = S.boost

R60 = (S.val("R60", -1), S.val("R60", 1)); V = S.V12S
W = [m["mA"] / 1e3 * S.base.MIN12 for m in S.base.models()][0]                  # 15 kΩ 案の昇圧の入力の電力（効率 75 %）
NORMAL = B.steady(R60[1], W)["mA"] / 1e3
RATED, LIMIT = .5, S.PS1_LIM * .5                                               # PS1 の定格の出力と、制限の代表値
E24 = {"R73": 10e3, "R74": 6.2e3}                                               # 案 2 の分圧（候補の値。±1 %）
V3, V9, VTEST = 3.0, 9.0, 4.3                                                   # 試験の点（V12M 2 つと 5 V）
LEAK = 1e-6                                                                     # D64 の逆向きの漏れ（置いた値。資料は未照合）
dn, up = (lambda x: fl(x * 100) / 100), (lambda x: ceil(x * 100) / 100)          # 「必ず」と書く境は外向きに丸める
floor = lambda rt: B.EFF * W * 4 * rt / S.base.MIN12 ** 2


def diode_v(i, dv): return S.NVT * log(i / S.IS + 1) + dv     # check_stop.py の D62 と同じ式


def trip(v5, vref, r51, r52, iref, rth, k, dv):
    """監視の入力がちょうど vref になる V12M。D64 が引く電流 = R51 から入る分 − R52 と U17 へ出る分。"""
    i = (v5 - vref) / r51 - vref / r52 - iref
    return None if i <= 0 else (vref - diode_v(i, dv) - i * rth) / k


def early(v5):
    """U17 が基準電圧の手前で流し始め、U14 が光り続けるかもしれない分（基準の足での V。check_stop.py の「早い導通」）。必ず切る側にだけ数える。"""
    i = S.VF[0] / S.val("R54", 1)
    return S.soft(i, v5 - S.VF[0] - i * S.val("R53", -1), S.VREF[0])


def band(ra, rb, soft=True):
    """正常から異常へ切り替わる V12M の幅。5 V は監視が正常と見る範囲（4.75〜5.25 V）の両端。rb = None なら分圧なし（ra だけ直列。ra = 0 なら直結）。"""
    out = []
    for v5, vref, s1, s2, iref, dv, sa, sb in itertools.product(S.V5S, S.VREF, (-1, 1), (-1, 1), (0, S.IREF), S.DV, (-1, 1), (-1, 1)):
        a = ra * (1 + sa * (.01 + S.TCR)); b = rb and rb * (1 + sb * (.01 + S.TCR))
        rth, k = (S.par(a, b), b / (a + b)) if b else (a, 1.)
        if soft and vref == S.VREF[0]: vref -= early(v5)
        x = trip(v5, vref, S.rr("R51", s1), S.rr("R52", s2), iref, rth, k, dv)
        if x is not None: out.append(x)
    return min(out), max(out)


def monitor(ra, rb, vm, shorted, soft=True):
    """V12M を決めたとき、5 V の監視が切れる 5 V の幅。shorted = D64 の短絡。False は D64 が開放か、逆向きで切れている（漏れは数えない）。"""
    out = []
    for vref, s1, s2, iref, sa, sb in itertools.product(S.VREF, (-1, 1), (-1, 1), (0, S.IREF), (-1, 1), (-1, 1)):
        a, b = ra * (1 + sa * (.01 + S.TCR)), rb * (1 + sb * (.01 + S.TCR)); r51, r52 = S.rr("R51", s1), S.rr("R52", s2)
        if soft and vref == S.VREF[0]: vref -= early(S.V5S[1])
        out.append(vref + r51 * (vref / r52 + iref + ((vref - vm * b / (a + b)) / S.par(a, b) if shorted else 0)))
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
    print(f"ふだん {NORMAL*1e3:.0f} mA。R60 が短絡したときに流せる電流は、PS1 の定格 {RATED*1e3:.0f} mA までは確か、制限は代表値で {LIMIT*1e3:.0f} mA。2.1 倍（GMC・GMD は 2.0 倍）以上で 2 分以内。抵抗は「冷えた値／定格電流での代表／定格電流での最大」。\n")
    print("|系列・定格|ふだん|抵抗 Ω|効率の下限（0.65 以下）|R60 が短絡して 500 mA|同 750 mA|モジュールの入力の短絡（R60 は正常）|")
    print("|---|---:|---:|---:|---:|---:|---:|")
    show = lambda xs, f: "／".join("—" if x is None else f(x) for x in xs)
    for name, rows in F.SERIES.items():
        for f in (.160, .200, .250, .315):
            if f not in rows: continue                    # GMC・GMD には 315 mA、GMD には 160 mA を入れていない
            c, t, m = rows[f]; xs = [c, t and t / f, m and m / f]
            sh = lambda x: V[0] / (R60[1] * (1 + S.R60_HOT) + S.HOLDER + x) / f
            print(f"|{name.split('（')[0]} T{f*1e3:.0f} mA|{NORMAL/f*100:.0f} %|{show(xs, lambda x: f'{x:.2f}')}|{show(xs, lambda x: f'{floor(R60[1]+x):.3f}' + ('' if floor(R60[1]+x) <= S.FLOOR else ' ✗'))}"
                  f"|{RATED/f:.2f} 倍" + ("" if RATED / f >= F.blow_of(name) else " ✗") + f"|{LIMIT/f:.2f} 倍|{show(xs, lambda x: f'{sh(x):.2f} 倍')}|")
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
        print(f"|{name}|{parts}|{dn(lo):.2f} V 以下|{up(hi):.2f} V 以上|{'切る' if lo > 0 else '切れない'}|{'切る' if lo >= typ else '切るとは言えない'}|{dn(low[.65]-hi):.2f} V|")
        assert hi < low[.65], name
    raw = band(E24["R73"], E24["R74"], soft=False)
    print(f"\n「必ず」の境は外向きに丸めた。2b の丸める前の交点は {raw[0]:.6f}〜{raw[1]:.6f} V。下の境はさらに、U17 が基準電圧の手前で流し始める分（基準の足で最大 {early(S.V5S[1])*1e3:.3f} mV。check_stop.py の「早い導通」と同じ式）を引いて {band(E24['R73'], E24['R74'])[0]:.4f} V。直流の模型の値で、実物の保証ではない。")
    load = S.base.models()[0]["mA"] / 1e3 * S.base.MIN12 * B.EFF / B.HV - B.HV / 446500; hi = band(E24["R73"], E24["R74"])[1]; tr = {}
    for e in (.75, .65):
        tr[("代表", e)] = dip(.27, e, load)
        for n in S.corners(): tr[(n, e)] = dip(.27, e, load)
    n, x = min(tr.items(), key=lambda y: y[1])
    print(f"\n点灯の遅れの下限 0.27 秒で表示（{load*1e3:.2f} mA）をつないだあとの V12M の最小は {x:.2f} V（{n[0]}、効率 {n[1]*100:.0f} %。時間の幅 3 組 × 効率 2 通りのうち一番低いもの）で、2b が切らない {up(hi):.2f} V より {dn(x-hi):.2f} V 上。")
    a, b = E24["R73"], E24["R74"]
    mine = [trip(v5, 2.495, 10e3, 12.1e3, 0, S.par(a, b), b / (a + b), dv) for v5 in S.V5S for dv in S.DV]
    if shutil.which("ngspice"):
        spc = [spice(a, b, v5, dv) for v5 in S.V5S for dv in S.DV]; d = max(abs(x - y) for x, y in zip(mine, spc))
        print(f"\n2b の代表の部品で、同じ節点を ngspice で解いた値との差は最大 {d*1e3:.1f} mV（5 V の両端 × ダイオードのずれの両端の 4 通り: " + "・".join(f"{x:.3f}" for x in spc) + " V）。")
        assert d < .02
    ls = band(a, b)[0]; print(f"\n- 2b で必ず切る短絡の抵抗: モジュールの入力が {fl(ls*R60[0]/(V[1]-ls)*10)/10:.1f} Ω 以下（R60 の下限・電源の上限）。")
    print(f"- D64 の逆向きの漏れを {LEAK*1e6:.0f} µA と置くと、5 V の監視の下限は {LEAK*S.rr('R51',1)*1e3:.0f} mV 下がる（{sl['trip'][0]:.3f} V → {sl['trip'][0]-LEAK*S.rr('R51',1):.3f} V。止める線を必ず引く {sl['on']:.3f} V より上）。" if isinstance(sl['trip'], tuple) else "")
    print(f"- 分圧が V12M から取る電流: 最大 {V[1]/(a+b)*1e3:.2f} mA。")
    # D64 が短絡したとき、5 V の監視が切れる電圧
    def mon(vm, vref): rth, k = S.par(a, b), b / (a + b); return vref + 10e3 * (vref / 12.1e3 + (vref - vm * k) / rth)
    print("- D64 が短絡したときに 5 V の監視が切れる電圧（代表の部品）: " + "、".join(f"V12M {vm} V で {max(0, mon(vm, 2.495)):.2f} V" for vm in (8.43, 9.78, 12.23)) + "（0 は、5 V が無くなっても切れないという意味）。")
    print("\n### 足した部品が壊れたときの境と、2 軸の試験\n\n|故障|切り替わる V12M（5 V は正常）|3 V の試験（切れるはず）|\n|---|---:|---|")
    for name, x in (("正常", band(a, b)), ("R73 の短絡", band(1e-6, b)), ("R74 の開放", band(a, None))):
        print(f"|{name}|{dn(x[0]):.2f}〜{up(x[1]):.2f} V|{'切れる' if x[0] > V3 else '切れない → 異常と分かる' if x[1] < V3 else '分からない'}|")
    print("|D64 の開放|交点なし（V12M が 0 V でも切れない）|切れない → 異常と分かる|\n|R73 の開放、R74 の短絡|交点なし（いつも引き下げる）|起動しない|\n\n|V12M|監視が切れる 5 V: D64 が正常か開放|D64 の短絡|\n|---:|---:|---:|")
    for vm in (low[.65], V9, V[1]):
        n, z = monitor(a, b, vm, False), monitor(a, b, vm, True)
        print(f"|{vm:.2f} V|{dn(n[0]):.2f}〜{up(n[1]):.2f} V|" + (f"{max(0, dn(z[0])):.2f}〜{up(z[1]):.2f} V|" if z[1] > 0 else "0 V まで下げても切れない|"))
        assert z[1] < VTEST < n[0], (vm, n, z)
    print(f"\n- V12M が {low[.65]:.2f} V 以上のまま 5 V だけを {VTEST} V に下げると、D64 が短絡していなければ必ず切れ、短絡していれば必ず切れない。D64 の開放はこの試験では分からず、3 V の試験で分かる。両方が要る。")
    print(f"- D64 が短絡したときに基準の足へ入りうる定常の電流は、R51 と R73 から来る分の単純な和で最大 {(S.V5S[1]/S.rr('R51',-1)+V[1]/(a*(1-.01-S.TCR)))*1e3:.3f} mA（ほかの経路と過渡は入れていない）。")
    pw = lambda vm: (V[1] - vm) ** 2 / R60[0]
    print(f"- R60 の損失: 短絡 {pw(0):.1f} W、代表の「吸い続ける状態」 {pw(typ):.1f} W。起動の窓（最大 4.60 秒）の間は切れないので、短絡のまま電源を入れると R60 に最大 {pw(0)*4.6:.0f} J。窓の後は、切れるまでに Q21 のゲートの 53 µs と U14 の時間（未照合）。ヒューズは 2.1 倍で 2 分以内（最大 {pw(0)*120:.0f} J）。")
    print(f"- R60 が短絡し、モジュールが {.200*S.BLOW*1e3:.0f} mA（T200 mA の 2.1 倍）を吸うとき、モジュールに入る電力は {.2*S.BLOW*V[1]:.1f} W。これより小さい電流では、T200 mA も案 2 も切れるとは言えない。")


if __name__ == "__main__":
    main()
