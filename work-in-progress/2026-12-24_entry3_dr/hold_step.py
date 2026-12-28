"""第 3 案（../2026-12-23_power_entry3）で、降圧器が止まった後に J10 の負荷が立ち上がる場合の J10 の下がりを、J10 側の保持の値ごとに比べる（ngspice 42）。

    python -B hold_step.py            表の全部（4 コアで約 20 分）
    python -B hold_step.py quick      設計側の数字との突き合わせの 3 行だけ
    python -B hold_step.py 4 5        1 章と、挙げた章だけ（6 は EEPROM の案の合図 30.5 µs。約 8 分）

図（card.json）と check_entry3.py は変えない。配線表から作った回路の、J10 側のコンデンサ・負荷の行だけを書き換えて走らせる。
c・esr は J10 側の合成の「悪い側の値」（許容差・温度・電圧での目減りを引いた後の容量と、一番大きい直列抵抗）で、部品の資料の値ではない。部品を選ぶときの条件として読む。
降圧器の模型は簡単なもので（制御の速さ・リップル・内部のコンデンサ・温度なし）、実物の試験の代わりにはならない。
"""
import concurrent.futures as cf, importlib.util, os, re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("check_entry3", HERE.parent / "2026-12-23_power_entry3" / "check_entry3.py")
C = importlib.util.module_from_spec(spec); spec.loader.exec_module(C)
STOP = C.hold["STOP"]
AT = [x / 2 for x in range(1, 61)]                       # 止まってから 0.5〜30 µs
NOW = (352, 25)                                          # いまの図の悪い側: 220 µF × 2 の −20 %、50 mΩ の並列
MARGIN = (12.5, 40.0)                                    # mV。余りの起点 5.0125 V と、見直しの案 5.040 V（設計側の確認待ち）から 5.00 V まで
T_END = (0.83, 10.5)                                     # µs。PWR が L になってから書込みが終わるまで: 設計案 0.329 + 仮 0.5 と、前の仮定 10.5

def swap1(t, pat, new):
    t, n = re.subn(pat, new, t, flags=re.M); assert n == 1, (n, pat); return t

def patch(t, c, esr, right=None, far=False):
    """J10 側の 2 個を、合成で c [µF]・esr [mΩ] にする（等分）。right [A]: 右の母板の J10 以外の負荷。
    far: 図の模型のまま、コンデンサを J10 までの配線の抵抗（7.5 mΩ）の手前に置く。既定は J10 の端子の横（設計側の模型と同じ置き方）"""
    for r in ("C19", "C20"):
        t = swap1(t, rf"^R{r}e (\S+) (\S+) \S+$", rf"R{r}e {'\\1' if far else 'j10'} \2 {2*esr}m"); t = swap1(t, rf"^C{r} (\S+) (\S+) \S+$", rf"C{r} \1 \2 {c/2}u")
    return swap1(t, r"^Bright vcc 0 I=[\d.]+\*", f"Bright vcc 0 I={right:.4f}*") if right else t

def run(c, esr, i0=0.0, di=0.80, at=5.0, rise=0.01, right=None, v=None, low=False, far=False, ends=T_END):
    """降圧器だけが 40 ms で止まり、at [µs] 後に J10 の負荷が i0 から i0+di [A] へ rise [µs] で増える。部品は悪い側。"""
    us = AT if max(ends) < 20 else [x / 2 for x in range(1, 121)]
    meas = [".meas tran pre FIND V(j10) AT=39.99m", ".meas tran pb FIND V(pwr) AT=39.99m", ".meas tran tp WHEN V(pwr)=2.5 FALL=1 TD=40m",
            *[f".meas tran a{int(2*a)} FIND V(j10) AT={40 + a/1000:.5f}m" for a in us]]
    t = patch(C.net(C.ON + STOP, "40.1m", meas, step="0.1u", **C.BAD, **({"v": v} if v else {})), c, esr, right, far)
    t = swap1(t, r"^Bj10 j10 0 I=[\d.]+\*", f"Vstep step 0 PWL(0 0 {40 + at/1000:.6f}m 0 {40 + (at + rise)/1000:.6f}m {di})\nBj10 j10 0 I=({i0}+V(step))*")
    if low: t = C.lowest("")(t)
    g = C.sim(t); w = [g["pre"]] + [g[f"a{int(2*a)}"] for a in us]
    low_to = lambda us: min(w[:int(2 * us) + 1])          # 0.5 µs 刻みの標本で、その時刻までの最低
    out = {"pre": g["pre"], "on": g["pb"] > 2.5, "d": {u: 1e3 * (g["pre"] - low_to(u)) for u in (5, 10, 15)}}
    if "tp" in g:
        out["tp"] = 1e6 * (g["tp"] - .04)
        for e in ends:
            u = min(us[-1], out["tp"] + e); out[e] = (1e3 * (g["pre"] - low_to(u + .5)), low_to(u + .5))   # 次の標本まで含めて、悪い側に丸める
    return out

def table(head, rows):
    print("\n|" + "|".join(head) + "|\n|" + "|".join("---" if i == 0 else "---:" for i in range(len(head))) + "|")
    for r in rows: print("|" + "|".join(r) + "|", flush=True)

def pmap(f, args):
    with cf.ThreadPoolExecutor(min(int(os.environ.get("JOBS", 4)), os.cpu_count() or 1)) as ex: return list(ex.map(lambda a: f(**a), args))

def main(quick=False, only=()):
    want = lambda n: not only or n in only
    bad = []
    print("## 1. 設計側の数字との突き合わせ（J10 の負荷 0 → 0.80 A、止まって 5 µs 後、10 ns で立ち上がる）")
    ref = pmap(run, [dict(c=376, esr=50), dict(c=NOW[0], esr=NOW[1]), dict(c=NOW[0], esr=NOW[1], far=True)])
    table(["J10 側（悪い側の値）", "5 µs まで mV", "10 µs まで mV", "15 µs まで mV", "設計側（2026-12-23_review/supply.md）"],
          [[n, *(f"{r['d'][u]:.1f}" for u in (5, 10, 15)), s] for n, r, s in (("376 µF・50 mΩ（470 µF 1 個）", ref[0], "4.7／59.6／76.2"), ("352 µF・25 mΩ（220 µF 2 個）", ref[1], "2.7／37.3／53.7"),
                                                                           ("同じ 2 個を、J10 までの配線 7.5 mΩ の手前に置く（第 3 案の検査の模型の置き方）", ref[2], "—"))])
    if abs(ref[1]["d"][15] - 53.7) > 3: bad.append(f"設計側の 53.7 mV と 3 mV より大きく違う（{ref[1]['d'][15]:.1f}）")
    if quick: return bad
    PICK = (NOW, (1000, 5))
    if want(2): bad += part2()
    if want(3): part3(PICK)
    if want(4): bad += part4(PICK)
    if want(5): bad += part5()
    if want(6): part6()
    return bad

def part2():
    bad = []
    print("\n## 2. J10 側の合成の値ごとの下がり（同じ負荷の立上り。15 µs まで／PWR が L になって 0.83 µs 後まで／同 10.5 µs 後まで）")
    CS, ES = (352, 500, 750, 1000, 1500, 2200), (25, 15, 10, 5, 2)
    grid = dict(zip([(c, e) for c in CS for e in ES], pmap(run, [dict(c=c, esr=e) for c in CS for e in ES])))
    cell = lambda r: f"{r['d'][15]:.1f}／{r[.83][0]:.1f}／{r[10.5][0]:.1f}"
    table(["合成の容量 µF ＼ 直列抵抗 mΩ", *map(str, ES)], [[str(c), *(cell(grid[c, e]) for e in ES)] for c in CS])
    tps = [r["tp"] for r in grid.values()]; print(f"\nPWR が L になるのは、止まってから {min(tps):.1f}〜{max(tps):.1f} µs 後（止まる直前の J10 {min(r['pre'] for r in grid.values()):.3f}〜{max(r['pre'] for r in grid.values()):.3f} V）")
    for m in MARGIN:
        ok = lambda k: [f"{c} µF・{e} mΩ" for c in CS for e in ES if grid[c, e][k] if (grid[c, e]["d"][15] if k == "d" else grid[c, e][k][0]) <= m]
        first = lambda k: "、".join(x for x in ok(k) if not any(y != x and int(y.split()[0]) <= int(x.split()[0]) and int(y.split("・")[1].split()[0]) >= int(x.split("・")[1].split()[0]) for y in ok(k))) or "なし"
        print(f"- 余り {m} mV に入る一番ゆるい組: 15 µs まで → {first('d')}。PWR が L になって 0.83 µs 後まで → {first(.83)}。10.5 µs 後まで → {first(10.5)}")
    if grid[NOW]["d"][15] <= MARGIN[0]: bad.append("説明と違う: いまの図の値で 12.5 mV に入る")
    return bad

def part3(PICK):
    cell = lambda r: f"{r['d'][15]:.1f}／{r[.83][0]:.1f}／{r[10.5][0]:.1f}"
    print("\n## 3. 立上りの条件を変える（J10 側は 2 通り）")
    var = [("0 → 0.80 A、5 µs 後（上と同じ）", {}), ("止まると同時", dict(at=0.01)), ("2 µs 後", dict(at=2)), ("10 µs 後", dict(at=10)), ("立上り 1 µs", dict(rise=1)), ("立上り 5 µs", dict(rise=5)),
           ("0.545 A のまま（増えない）", dict(i0=.545, di=0)), ("0.42 → 0.80 A", dict(i0=.42, di=.38)), ("0.545 → 0.80 A", dict(i0=.545, di=.255)), ("0 → 0.40 A", dict(di=.4)), ("0 → 0.20 A", dict(di=.2)),
           ("ローダ 627 mA（5 V の合計 4.14 A）、0.545 A のまま", dict(i0=.545, di=0, right=C.LOADS["right"] + .127)), ("同、0 → 0.80 A", dict(right=C.LOADS["right"] + .127)),
           ("しきい値が一番低い個体、0 → 0.80 A", dict(low=True)), ("コンデンサを配線 7.5 mΩ の手前に置く、0 → 0.80 A", dict(far=True))]
    res = pmap(run, [dict(c=c, esr=e, **k) for _, k in var for c, e in PICK])
    table(["立上りの条件", *[f"{c} µF・{e} mΩ: 15 µs まで／L の 0.83 µs 後まで／10.5 µs 後まで mV（L になる時刻 µs）" for c, e in PICK]],
          [[n, *(f"{cell(res[2*i+j])}（{res[2*i+j]['tp']:.1f}）" for j in range(2))] for i, (n, _) in enumerate(var)])

def part4(PICK):
    bad = []
    print("\n## 4. 絶対の電圧で見る（0 → 0.80 A。出力の設定と立上りの時刻を振り、許可が出ている個体で、書込みの終わりまでの J10 の最低を見る）")
    VS, ATS = (5.140, 5.110, 5.090, 5.080, 5.070, 5.060, 5.055, 5.050), (0.01, 1, 2, 3, 5, 8, 12)
    res = pmap(run, [dict(c=c, esr=e, v=v, low=lo, at=at) for lo in (False, True) for v in VS for c, e in PICK for at in ATS]); rows = []; it = iter(res)
    for lo in (False, True):
        for v in VS:
            row = [f"{v:.3f} V" + ("、手前の監視のしきい値が一番低い個体" if lo else "")]
            for c, e in PICK:
                rs = [(at, next(it)) for at in ATS]; on = [(at, x) for at, x in rs if x["on"] and "tp" in x]
                if not on: row.append(f"J10 {rs[0][1]['pre']:.3f} V: 許可が出ない"); continue
                w = {k: min(on, key=lambda q: q[1][k][1]) for k in T_END}
                row.append(f"J10 {on[0][1]['pre']:.3f} V: " + "／".join(f"{w[k][1][k][1]:.3f} V（{w[k][0]:g} µs 後の立上り）" for k in T_END) + f"、L は {min(x['tp'] for _, x in on):.1f}〜{max(x['tp'] for _, x in on):.1f} µs 後")
                for k in T_END:
                    if (c, e) != NOW and w[k][1][k][1] < 5.0: bad.append(f"{c} µF・{e} mΩ、設定 {v} V{'、低い個体' if lo else ''}: L の {k} µs 後までに {w[k][1][k][1]:.3f} V")
            rows.append(row)
    table(["出力の設定", *[f"{c} µF・{e} mΩ: 止まる直前、L の 0.83 µs 後まで／10.5 µs 後までの最低（一番低くなる立上りの時刻）" for c, e in PICK]], rows)
    return bad

def part5():
    bad = []
    print("\n## 5. J10 側を替えたときの、ほかの検査（check_entry3.py と同じ波形。悪い側）")
    def other(c, esr):
        n = lambda *a, **k: patch(C.net(*a, **C.BAD, **k), c, esr); s = C.sim
        a = s(n(C.ON, "60m", [".meas tran vm MAX V(vcc)", ".meas tran jm MAX V(j10)", ".meas tran pe FIND V(pwr) AT=59m", ".meas tran ipk MAX i(vf1)", ".meas tran i2t INTEG par('i(vf1)*i(vf1)') FROM=0 TO=20m"], step="2u"))
        f = s(n(C.ON + C.FET, "60m", [".meas tran vm MAX V(vcc) FROM=39m", ".meas tran jm MAX V(j10) FROM=39m"], step="0.5u"))
        q = s(n(C.ON + C.SHORT, "45m", [".meas tran dm MAX par('V(vj10)-V(vcc)') FROM=40m"], step="0.2u"))
        k = s(n(C.D["BACK"], "48m", [".meas tran tp WHEN V(pwr)=2.5 FALL=1 TD=40m", ".meas tran tj WHEN V(j10)=5.0 FALL=1 TD=40m"], step="1u"))
        st = s(patch(swap1(C.net(C.ON, "50m", [".meas tran v0 FIND V(j10) AT=39.9m", ".meas tran lo MIN V(j10) FROM=40m TO=45m", ".meas tran pm MIN V(pwr) FROM=40m TO=45m"], step="1u", **C.BAD), r"^Bj10 j10 0 I=[\d.]+\*", "Vstep step 0 PWL(0 0 40m 0 40.00001m 0.8)\nBj10 j10 0 I=V(step)*"), c, esr))
        return a, f, q, k, st
    PICK5 = (NOW, (750, 10), (1000, 5), (1500, 5), (2200, 2)); res = pmap(other, [dict(c=c, esr=e) for c, e in PICK5]); rows = []
    for (c, e), (a, f, q, k, st) in zip(PICK5, res):
        rows.append([f"{c} µF・{e} mΩ", f"{a['vm']:.3f}／{a['jm']:.3f} V" + ("" if a["pe"] > 4 else "、許可が出ない"), f"{a['ipk']:.0f} A・{a['i2t']:.2f} A²s", f"{f['vm']:.2f}／{f['jm']:.2f} V",
                     f"{q['dm']:.2f} V", f"{1e6*(k['tj']-k['tp']):.0f} µs", f"{1e3*(st['v0']-st['lo']):.0f} mV" + ("、許可が切れる" if st["pm"] < 2.5 else "")])
        if (c, e) != NOW and (max(a["vm"], a["jm"]) >= 5.25 or a["pe"] < 4 or max(f["vm"], f["jm"]) >= 6.5 or q["dm"] >= 1.5 or k["tj"] - k["tp"] < 200e-6): bad.append(f"{c} µF・{e} mΩ: ほかの検査の合格の線を外れる")
    table(["J10 側", "起動の山（VCC／J10。5.25 V 以下）", "突入", "U1 の上側の短絡の山（6.5 V 未満）", "出口の短絡 50 mΩ（差 1.5 V 未満）", "12 V の遮断から J10 5.00 V まで（200 µs 以上）", "動作中に 0 → 0.80 A（降圧器は動いたまま）の谷"], rows)
    return bad

def part6():
    W = 31.0                                             # µs。EEPROM の案の書込みの合図 1 回 30.5 µs と、遅れの分 0.5
    print("\n## 6. EEPROM の案: 許可が落ちた後も、始まっている合図 1 回（30.5 µs）を最後まで出す場合の J10（L の 31 µs 後まで）")
    CE, LD = (NOW, (750, 10), (1000, 5), (1500, 5), (2200, 2)), ((.445, 0), (.288, .157), (0, .445)); VAR = [dict(v=v, low=lo) for v in (5.140, 5.055, 5.065, 5.075) for lo in (False, True)]
    it = iter(pmap(run, [dict(c=c, esr=e, i0=a, di=d, ends=(W,), **k) for c, e in CE for a, d in LD for k in VAR])); rows = []
    for c, e in CE:
        for a, d in LD:
            on = [(k, x) for k in VAR for x in (next(it),) if x["on"] and W in x]; hi = [x for k, x in on if k["v"] == 5.140]; lo = min(on, key=lambda q: q[1][W][1])
            rows.append([f"{c} µF・{e} mΩ", f"{a:.3f} A のまま" if not d else f"{a:g} → {a + d:.3f} A", "／".join(f"{x[W][0]:.1f}" for x in hi), f"{max(x[W][0] for _, x in on):.1f}", f"{lo[1][W][1]:.3f} V（設定 {lo[0]['v']:.3f} V{'、低い個体' if lo[0]['low'] else ''}）", f"{len(on)}/{len(VAR)}"])
    table(["J10 側", "J10 の負荷", "設定 5.140 V の下がり mV（監視のしきい値が中心／一番低い個体）", "全部の中で最大の下がり mV", "最低の電圧", "許可が出ている組"], rows)

if __name__ == "__main__":
    bad = main(sys.argv[1:] == ["quick"], {int(a) for a in sys.argv[1:] if a.isdigit()}); print(f"\n外れ {len(bad)} 件"); [print("-", x) for x in bad]; raise SystemExit(bool(bad))
