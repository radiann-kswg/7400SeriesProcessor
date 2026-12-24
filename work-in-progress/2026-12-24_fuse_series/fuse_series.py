"""昇圧を止める回路（../2026-12-23_boost_stop/）の二次側のヒューズ: 系列を替えた場合に、型番を決める 3 つの条件に入るかを数える。
式と定数は ../2026-12-23_boost_stop/check_stop.py の 4 章のもの（R60・電源の幅・R60 が熱くなる分・ホルダの抵抗・2.1 倍・効率の下限 0.65）をそのまま使う。図と検査は変えない。

    python3 -B fuse_series.py > fuse_series.md

机上の計算で、審査前。型番は決めていない。資料の値は 2026-12-24 にブラウザで頁を目視したもの（保存はしていない）。
"""
import importlib.util
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("check_stop", HERE.parent / "2026-12-23_boost_stop" / "check_stop.py"); S = importlib.util.module_from_spec(spec); spec.loader.exec_module(S)

# 系列: {定格 A: (冷えた抵抗 Ω か None、定格電流での電圧降下の代表 V か None、同じく最大 V か None)}
SERIES = {
    "Littelfuse 218（遅断。Revised 04/09/25 p.1・p.2）": {.125: (4.2, None, 1.9), .160: (3.7, None, 1.5), .200: (1.6, None, 1.3), .250: (1.0495, None, 1.1), .315: (.8475, None, 1.0)},
    "Schurter FST 5x20（遅断。データシート p.3 の Variants の表）": {.125: (None, .400, 2.0), .160: (None, .415, 1.9), .200: (None, .270, 1.5), .250: (None, .210, 1.3), .315: (None, .170, 1.1)},
    "Eaton Bussmann GDC（遅断。Technical Data 2016、Effective March 2026、p.2）": {.125: (1.97, .390, None), .160: (1.27, .320, None), .200: (1.0, .340, None), .250: (.640, .270, None), .315: (.450, .250, None)},
    "Eaton Bussmann GMC（中間の遅断、北米の規格。Technical Data 4395、February 2018）": {.125: (3.400, None, 1.0), .150: (2.555, None, .800), .160: (2.295, None, .730), .200: (1.395, None, .650), .250: (.965, None, .490)},
    "Eaton Bussmann GMD（遅断、北米の規格。Technical Data 2019、April 2020）": {.125: (9.91, 1.8, None), .150: (6.065, 1.2, None), .200: (3.215, 1.1, None), .250: (2.400, .950, None)},
}
BLOW = {"Eaton Bussmann GMC": 2.0, "Eaton Bussmann GMD": 2.0}      # 2 分以内に切れる電流の倍率。書いていない系列は check_stop.py の 2.1 倍
NOTE = {
    "Littelfuse 218": "冷えた抵抗は代表値。電圧降下は最大だけ載っている。切れる時間: 150 % は 60 分以上切れない、210 % は 120 秒以内。遮断 35 A・交流 250 V（直流の定格なし）",
    "Schurter FST": "冷えた抵抗は載っていない。電圧降下は定格電流での代表と最大。定格の 1.5 倍での損失は代表 185 mW（T160 mA）・最大 1600 mW。遮断の定格は p.1（35 A〜、交流 250 V）",
    "Eaton Bussmann GDC": "冷えた抵抗は代表値（定格の 10 % 未満で測る）。電圧降下は代表値（20 ℃、定格電流）で、最大は載っていない。切れる時間: 2.1 倍で 2.0 分以内、2.75 倍で 0.6〜10 秒、4 倍で 0.15〜3 秒。遮断 35 A・交流 250 V（直流の定格なし）",
    "Eaton Bussmann GMC": "冷えた抵抗は代表値（定格の 10 % 未満で測る）。電圧降下は欄の名前が最大（20 ℃、定格電流）。切れる時間: 1.35 倍で 60 分以内、**2.0 倍で 2 分以内**（ほかの系列の 2.1 倍でなく 2.0 倍で数えた）。遮断 35 A・交流 250 V（直流の定格なし）。資料の文字の抽出で読んだ値で、頁の目視はまだ",
    "Eaton Bussmann GMD": "冷えた抵抗と電圧降下は代表値。切れる時間: 1.35 倍で 60 分以内、**2.0 倍で 5 秒〜2 分**（2.0 倍で数えた）。遮断 35 A・交流 250 V（直流の定格なし）。資料の文字の抽出で読んだ値で、頁の目視はまだ",
}

blow_of = lambda name: next((b for k, b in BLOW.items() if name.startswith(k)), S.BLOW)


def main():
    r = (S.val("R60", -1), S.val("R60", 1)); V = S.V12S; watts = [m["mA"] / 1e3 * S.base.MIN12 for m in S.base.models()]
    normal = S.boost.steady(r[1], watts[0])["mA"] / 1e3
    floor = lambda rt: S.boost.EFF * watts[0] * 4 * rt / S.base.MIN12 ** 2
    short = lambda rf: V[0] / (r[1] * (1 + S.R60_HOT) + S.HOLDER + rf)                 # 短絡の最小（R60 の上限が熱くなった値・電源の下限）
    print("# 二次側のヒューズ: 系列を替えた場合（fuse_series.py の出力）\n")
    print(f"机上の計算で審査前。条件は check_stop.py と同じ: ふだん（{normal*1e3:.0f} mA）は定格の 75 % 以下、効率の下限は {S.FLOOR} 以下、モジュールの入力の短絡の最小は定格の {S.BLOW} 倍以上（資料の決まりが 2.0 倍の GMC・GMD は 2.0 倍以上）。")
    print(f"R60 は {r[0]:.1f}〜{r[1]:.1f} Ω、短絡のとき +{S.R60_HOT*100:.0f} %（置いた値）、ホルダと線 {S.HOLDER} Ω（置いた値）、電源 {V[0]:.3f}〜{V[1]:.3f} V。✗ は条件の外。「—」は資料に値が無い。\n")
    best = {}
    for name, rows in SERIES.items():
        print(f"## {name}\n\n{NOTE[next(k for k in NOTE if name.startswith(k))]}\n")
        print("|定格|ふだん|冷えた抵抗 Ω|効率の下限|短絡の最小|定格での抵抗（代表）Ω|効率の下限|短絡の最小|定格での抵抗（最大）Ω|効率の下限|短絡の最小|切れる直前に許される抵抗 Ω（定格での代表の何倍か）|R60 が短絡したとき|")
        print("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
        blow = blow_of(name)
        for f, (cold, typ, mx) in rows.items():
            room = V[0] / (blow * f) - r[1] * (1 + S.R60_HOT) - S.HOLDER               # 短絡で 2.1 倍（系列によっては 2.0 倍）を流せる、ヒューズ自身の抵抗の上限
            def cell(x):
                if x is None: return ["—", "—", "—"], None
                a, b = floor(r[1] + x) <= S.FLOOR, short(x) >= blow * f
                return [f"{x:.2f}", f"{floor(r[1] + x):.2f}" + ("" if a else " ✗"), f"{short(x)*1e3:.0f} mA = {short(x)/f:.2f} 倍" + ("" if b else " ✗")], a and b
            cs = [cell(cold), cell(typ / f if typ else None), cell(mx / f if mx else None)]; use = normal <= f * .75
            best[(name, f)] = (use, [c[1] for c in cs])
            print(f"|T{f*1e3:.0f} mA|{normal/f*100:.0f} %" + ("" if use else " ✗") + "|" + "|".join("|".join(c[0]) for c in cs)
                  + f"|{room:.2f}" + (f"（{room / (typ / f):.2f} 倍）" if typ and room > 0 else "") + f"|{S.PS1_LIM * .5 / f:.1f} 倍|")
        print()
    print("## 3 つの条件に全部入る組\n")
    print("|系列・定格|冷えた抵抗で|定格での抵抗（代表）で|定格での抵抗（最大）で|")
    print("|---|---|---|---|")
    mark = lambda use, x: "—" if x is None else "入る" if use and x else "入らない"
    for (name, f), (use, c) in best.items():
        if use and any(x for x in c): print(f"|{name.split('（')[0]} T{f*1e3:.0f} mA|{mark(use, c[0])}|{mark(use, c[1])}|{mark(use, c[2])}|")
    # R60 を下げる手との組み合わせ（boost_stop の README の手 (1)。E96 で PS1 の定格を守れる最小は 29.4 Ω ±1 %）
    import contextlib, io
    with contextlib.redirect_stdout(io.StringIO()): istop = S.stop_line()["istop"]
    led = lambda x: (S.V5S[1] - S.VF[0] - 1.9) / (x * .95)
    logic = S.boost.LOGIC + istop + led(S.val("R53")) - led(130) + V[1] / S.val("R71", -1)     # check_stop.py の fuse() と同じ式
    print("\n## R60 の値との組み合わせ（Eaton Bussmann GDC T160 mA）\n")
    print("|R60|ふだん|効率の下限（冷えた抵抗／定格での代表）|短絡の最小（同）|切れる直前に許される抵抗 Ω（定格での代表の何倍か）|急な接続・短絡のときの PS1 の電流（定格 500 mA。ヒューズ 0 Ω）|")
    print("|---|---:|---:|---:|---:|---:|")
    cold, typ = 1.27, .320 / .160
    for nom in (30.0, 29.4):
        q = (nom * .99, nom * 1.01); n = S.boost.steady(q[1], watts[0])["mA"] / 1e3
        sh = lambda rf: V[0] / (q[1] * (1 + S.R60_HOT) + S.HOLDER + rf); room = V[0] / (S.BLOW * .160) - q[1] * (1 + S.R60_HOT) - S.HOLDER
        fl = [floor(q[1] + x) for x in (cold, typ)]; ps1 = logic + V[1] / q[0]
        print(f"|{nom} Ω ±1 %|{n/.160*100:.0f} %|{fl[0]:.4f}／{fl[1]:.4f}" + ("" if fl[1] <= S.FLOOR else " ✗") + f"|{sh(cold)/.160:.2f} 倍／{sh(typ)/.160:.2f} 倍|{room:.2f}（{room/typ:.2f} 倍）|{ps1*1e3:.1f} mA（余り {(.5-ps1)*1e3:.1f} mA）" + ("" if ps1 <= .5 else " ✗") + "|")
    return best


if __name__ == "__main__":
    main()
