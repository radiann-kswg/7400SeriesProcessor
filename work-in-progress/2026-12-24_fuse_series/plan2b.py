"""案 2（2b）を止める回路の図に入れて、時間の流れで確かめる。あわせて、ヒューズの抵抗を案 A の定常・起動の計算へ入れる。机上の計算で審査前・未採用。
もとの ../2026-12-23_boost_stop/ の図・検査・部品表は変えない（build_stop.card() が返す写しに部品を足す）。

    python3 -B plan2b.py > plan2b.md          # ngspice が要る。約 20 秒
    python3 -B plan2b.py card 出力先          # 足した図の生成器の検査と、kicad-cli があれば ERC
"""
import contextlib, io, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import fallback as F
S, B = F.S, F.B
C64 = 100e-9                                         # 分圧の中点のコンデンサ（昇圧の 1 回ごとの波打ちをならす）
OUT = (S.base.models()[0]["mA"] / 1e3 * S.base.MIN12) * B.EFF / B.HV - B.HV / 446500


def card():
    sys.path[:0] = [str(Path(S.__file__).parent)]
    import build_stop as T
    d = T.card(); two = T.two
    d["components"] += [two("DIODE", "D64", "1N4148", "V12M が下がったら監視の入力を下げる（K = VM_DIV）", "VM_DIV", "OKR"),
                        two("R", "R73", "10k 1%", "V12M の分圧（上）", "V12M", "VM_DIV"), two("R", "R74", "6.2k 1%", "V12M の分圧（下）", "VM_DIV", "GNDS"),
                        two("C", "C64", "100n 50V", "昇圧の 1 回ごとの波打ちで監視を切らない", "VM_DIV", "GNDS")]
    d["nets"]["VM_DIV"] = "V12M の分圧の中点。下がると D64 が監視の入力を下げる"
    d.update(card="nixie_iso_stop_2b", title=d["title"] + "（V12M の下がりも見る）")
    return T, d


def draw_card(out):
    T, d = card(); G = T.gen_card
    G.PINSPEC_DIRS[:0] = [T.HERE / "pinspec", T.ISO / "pinspec"]
    comps, nets, w = G.check_card(d); w = [x for x in w if "コネクタ信号 K" not in x]
    print(f"部品 {len(comps)}、ネット {len(nets)}、警告 {len(w)}（陰極の既知の 10 件を除く）", *w, sep="\n  ")
    print("  VM_DIV:", nets.get("VM_DIV"), "\n  OKR:", nets.get("OKR"))
    G.CARDS = Path(out).resolve(); (G.CARDS / d["card"]).mkdir(parents=True, exist_ok=True)
    G.write_wiring(d["card"], d, comps, nets, w); sch = G.write_schematic(d["card"], d, comps); cli = G.find_cli()
    print(f"ERC 違反 {G.run_erc(cli, sch)} 件" if cli else "kicad-cli が無いので ERC は未実施")


def sim(side, k, eff, event="", v12=None, d64=True, c64=C64, rf=0., end=2.5, meas=""):
    """side = +1 は切れやすい側、−1 は切れにくい側の端（部品の誤差・温度・ダイオードのずれを全部同じ向きに寄せる）。"""
    s = side; v12 = v12 or S.V12S[0 if s > 0 else 1]; v5 = S.V5S[0 if s > 0 else 1]; vref = S.VREF[1] if s > 0 else S.VREF[0] - F.early(S.V5S[1])
    r = lambda ref: S.rr(ref, s if ref in ("R51",) else -s); a = 10e3 * (1 + s * (.01 + S.TCR)); b = 6.2e3 * (1 - s * (.01 + S.TCR)); dv = S.DV[0 if s > 0 else 1]
    net = f"""* 2b
Vs v12 0 PWL(0 0 30m {v12})
B5 v5 0 V=min({v5}, max(0, V(v12)-2))
R60 v12 vm {S.val('R60', s) + rf}
Cin vm 0 {B.CIN}
Bd vm 0 I=(0.5+0.5*tanh((V(vm)-3)/0.02))*max(0, min({k}*V(vm), (V(vo)*V(vo)/446500 + V(on)*{OUT}*V(vo)*V(vo)/{B.HV})/{eff}/max(V(vm),1) + 0.05*({B.HV}-V(vo))))
Bo 0 vo I={eff}*V(vm)*I(Bd)/max(V(vo),5) - V(vo)/446500 - V(on)*{OUT}*V(vo)/{B.HV} + 0.1*max(0, V(v12)-V(vo))
Co vo 0 {B.COUT}
Ro vo 0 1e9
R51 v5 okr {r('R51')}
R52 okr 0 {r('R52')}
Ii okr 0 {S.IREF if s > 0 else 0}
Vd okr oka {dv}
D62 oka dly DS
D63 dly v5 DS
C63 dly 0 {S.val('C63', -s)}
R66 v5 dly {S.val('R66', s)}
{'D64 oka mid DS' if d64 else ''}
R73 vm mid {a}
R74 mid 0 {b}
C64 mid 0 {c64}
Bk ok0 0 V=0.5+0.5*tanh((V(okr)-{vref})/1e-3)
Rk ok0 on 1k
Ck on 0 1n
{event}
.model DS D(IS={S.IS} N=1.752)
.options TEMP=26.8 TNOM=26.8 method=gear
.tran 20u {end} 0 100u uic
.meas tran lit WHEN V(on)=0.5 RISE=1
.meas tran drop WHEN V(on)=0.5 FALL=1
.meas tran vend FIND V(vo) AT={end*.999}
{meas}
.end
"""
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "n.cir"; p.write_text(net); o = subprocess.run(["ngspice", "-b", str(p)], capture_output=True, text=True); t = o.stdout + o.stderr
    g = {}
    for l in t.splitlines():
        w = l.split()
        if len(w) > 2 and w[1] == "=" and w[0] in ("lit", "drop", "vend", "low", "imax", "vm"):
            with contextlib.suppress(ValueError): g[w[0]] = float(w[2])
    assert "vend" in g, t[-800:]
    return g


def main():
    print("# 案 2（2b）を図に入れた確かめと、ヒューズの抵抗を入れた案 A（plan2b.py の出力）\n\n机上の計算で審査前・未採用。\n")
    # ---- ヒューズの抵抗 ----
    with contextlib.redirect_stdout(io.StringIO()): win = S.hold()
    t0 = min(S.delay(S.V5S[1], S.VREF[0], S.val("C63", -1), -1, dv, x0=.6 + max(dv, 0)) for dv in S.DV); r60 = S.val("R60", 1); hi = F.band(10e3, 6.2e3)[1]
    print(f"## 案 A の定常と起動に、ヒューズの抵抗を足す\n\nR60 は上限 {r60:.1f} Ω、15 kΩ 案。表示は遅れの下限 {t0:.2f} 秒でつなぐ。「届く時刻」は表示をつながない起動で 178 V に届く時刻（スイッチの時間とコイルの幅の端・効率 0.61 までのうち一番遅いもの）。遅れの下限の 1.5 分の 1（{t0/1.5*1e3:.0f} ms）以内が条件。「2b の余り」は、V12M の終わりから、2b が必ず切らない境 {F.up(hi):.2f} V を引いた値（正常なのに切れるかどうか）。最後の 3 行は R60 を 29.4 Ω ±1 % に下げた場合。\n")
    print("|ヒューズ|抵抗|効率の下限（0.65 以下）|届く時刻|つないだあとの高圧の終わり（効率 0.65、代表／幅の端の小さいほう）|入力 V12M の終わり|2b の余り|\n|---|---:|---:|---:|---|---:|---:|")
    lowr = 29.4 * 1.01; rows = [("なし", r60, 0.), ("GDC T200 mA（冷えた代表）", r60, 1.0), ("GDC T200 mA（定格での代表）", r60, 1.7), ("GMC 250 mA（最大の欄）", r60, 1.96), ("GDC T160 mA（定格での代表）", r60, 2.0),
                                ("GMC 200 mA（最大の欄）", r60, 3.25), ("218 T200 mA（最大）", r60, 6.5), ("GDC T200 mA（定格での代表）、R60 29.4 Ω", lowr, 1.7), ("GMC 250 mA（最大の欄）、R60 29.4 Ω", lowr, 1.96), ("GMC 200 mA（最大の欄）、R60 29.4 Ω", lowr, 3.25)]
    for name, r60, rf in rows:
        bare, edge = S.reach(r60 + rf); vals = [*bare.values(), *edge.values()]; slow = None if None in vals else max(vals)
        x = S.late(t0, OUT, .65, r60 + rf); y = [S.late(t0, OUT, .65, r60 + rf)["vo"] for _ in S.corners()]; fl = F.floor(r60 + rf)
        print(f"|{name}|{rf:.2f} Ω|{fl:.3f}{'' if fl <= S.FLOOR else ' ✗'}|" + (f"{slow} ms{'' if slow <= t0/1.5*1e3 else ' ✗'}" if slow else "届かない ✗") + f"|{x['vo']}／{min(y)} V{'' if min(x['vo'], *y) >= B.HV-.5 else ' ✗'}|{x['vi']} V|{x['vi']-hi:.2f} V{'' if x['vi'] > hi else ' ✗'}|", flush=True)
    # ---- 2b を時間で ----
    k = lambda: B.TON / (2 * B.L) * B.TON / (B.TON + B.TOFF)
    ks = {"代表": k()} | {n: k() for n in S.corners()}; pw = {"代表": (B.TON, B.L)} | {n: (B.TON, B.L) for n in S.corners()}
    print(f"\n## 2b を入れた図を時間で追う\n\n中点のコンデンサ C64 = {C64*1e9:.0f} nF を足した形。「切れやすい側」「切れにくい側」は、部品の誤差・温度・電源を全部その向きへ寄せた端。U14 から先の遅れ（切れる時間は資料と未照合）は入れていない。\n")
    jobs = []
    for eff in (.75, .65):
        for rf in (0., 1.7):
            for n, kk in ks.items(): jobs.append((f"ふつうの起動と点灯（切れやすい側、{n}、効率 {eff}、ヒューズ {rf} Ω）", "on", dict(side=1, k=kk, eff=eff, rf=rf, meas=".meas tran low MIN V(vm) FROM=0.25 TO=2.4")))
    for r in (0.01, 3., 10.): jobs.append((f"点灯中にモジュールの入力が {r} Ω で短絡（切れにくい側）", "cut", dict(side=-1, k=ks["代表"], eff=.75, event=f"Ssh vm shx cs 0 SW\nRsh shx 0 {r}\nVcs cs 0 PWL(0 0 2.0 0 2.000001 1)\n.model SW SW(VT=0.5 RON=1m ROFF=1e9)")))
    jobs.append(("同じ、0.01 Ω、C64 なし", "cut", {**jobs[-3][2], "c64": 1e-15}))
    jobs.append(("同じ、0.01 Ω、D64 の開放", "no", {**jobs[-4][2], "d64": False}))
    for r in (0.01, 10.): jobs.append((f"{r} Ω で短絡したまま電源を入れる（切れにくい側）", "dark", dict(side=-1, k=0., eff=.75, end=5., event=f"Rsh vm 0 {r}")))
    with ThreadPoolExecutor(2) as ex: res = list(ex.map(lambda j: sim(**j[2]), jobs))
    print("|場面|求めること|結果|\n|---|---|---|"); bad = 0
    for (name, want, a), g in zip(jobs, res):
        lit, drop = g.get("lit"), g.get("drop")
        if want == "on": ok = lit and not drop and g["vend"] > B.HV - 1.5; t = f"{lit:.2f} 秒で点灯、そのあと切れない。V12M の最小 {g['low']:.2f} V、高圧の終わり {g['vend']:.0f} V" if ok else f"{g}"
        elif want == "cut": ok = drop and 2 <= drop < 2.1; t = f"短絡から {(drop-2)*1e3:.2f} ms で監視が切れる" if ok else f"{g}"
        elif want == "no": ok = not drop; t = "切れない（R60 が受け続ける）" if ok else f"{g}"
        else: ok = not lit; t = "5 秒たっても正常の合図が出ない（起動の窓の終わりに道筋 2 が切る）" if ok else f"{g}"
        bad += not ok; print(f"|{name}|{dict(on='点いたまま', cut='切れる', no='（対照）切れない', dark='正常と見ない')[want]}|{'' if ok else '**不合格** '}{t}|")
    # ---- 波打ち ----
    room = F.B.steady(F.R60[1], F.W * B.EFF / .65)["vi"] - F.band(10e3, 6.2e3)[1]; lim = .115 / B.RS
    print(f"\n## 昇圧の 1 回ごとの波打ち\n\n昇圧は 1 回ごとに最大 {lim:.1f} A まで流す（電流の検出の上限を 115 mV と置いた値。資料の表の最大は未確認）。入力の電解（{B.CIN*1e6:.0f} µF）の ESR の分だけ V12M がその間下がる。"
          f"平均の V12M と「切らない」境の空き {room:.2f} V から、電荷の分 {max(lim*t/2/B.CIN for t, _ in pw.values())*1e3:.0f} mV を引いて割ると、**C64 が無いときに許せる ESR は {(room-max(lim*t/2/B.CIN for t, _ in pw.values()))/lim:.2f} Ω まで**。"
          f"電解の ESR は低温で増え、モジュールの品の値も分からないので、C64 を足す。中点の抵抗 {F.S.par(10e3, 6.2e3)/1e3:.2f} kΩ と {C64*1e9:.0f} nF の時定数は {F.S.par(10e3, 6.2e3)*C64*1e3:.2f} ms で、最大 20 µs の下がりは {20e-6/(F.S.par(10e3, 6.2e3)*C64)*100:.0f} % に減る。")
    print(f"\n{'不合格 ' + str(bad) + ' 件' if bad else '2b の場面は全部、求めたとおり'}（起動の窓は {win[0]:.2f}〜{win[1]:.2f} 秒）")
    return bad


if __name__ == "__main__":
    if sys.argv[1:2] == ["card"]: draw_card(sys.argv[2])
    else: raise SystemExit(bool(main()))
