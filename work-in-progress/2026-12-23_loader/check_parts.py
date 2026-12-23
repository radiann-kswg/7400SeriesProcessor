"""ローダの抵抗・コンデンサの値を、資料の入力の条件と照らす（机上）。`cold [種の数]` を付けると、
水晶が動き出す前に初期化が明ける場合を模型で試す（約 2 分）。実物は測っていない。"""
import copy, json, math, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import sim_loader
from sim_loader import CARD, PULL, Sim

# 資料の値（頁を目で見た。TI）。HCT 級の IC は型番が未定なので、同じ番号の TI の型で読んだ。
TT = {"74x153": (500, "CD74HCT153 SCHS151C p.3"), "74x08": (500, "SN74HCT08 SCLS063G p.4"), "74x138": (500, "SN74HCT138 SCLS171F p.4"),
      "74x393": (500, "CD74HCT393 SCHS186F p.4")}             # 入力の変化の時間の上限 [ns]（4.5 V）
ACT_RATE = (8, "SN74ACT08 SCAS535E p.4")                         # ACT の入力の変化の速さの上限 [ns/V]
OC = dict(iol=8e-3, vol=0.5, leak=100e-6, src="SN74LS156 SDLS057 p.7")   # 出力の L の電流の上限、そのときの L、切れているときの漏れ
VIH, VIL = 2.0, 0.8                                              # HCT の入力（SN74HCT138 p.4、SN74HCT08 p.4）
VTP, VTN = (1.55, 3.13), (0.9, 2.45)                             # SN74HC14 のしきい値、4.5 V（SCLS085L p.5）
VCC = (4.75, 5.25)
VF_MIN = 1.6                                                     # LED の順電圧の下の仮定（型番未定）
IOH_LED = 4e-3                                                   # SN74HCT273 が 3.84 V を保証する電流（SCLS068H p.5）
EXT = {"RUN": "本体の出力", "LBUF_n": "pmem の U11.8（CD74HCT132E）"}   # J12 の先が押し引きで出す線。引上げは抜けたときだけ効く

OHM = {"k": 1e3, "M": 1e6}
FARAD = {"p": 1e-12, "n": 1e-9, "u": 1e-6}


def val(s, unit):
    return float(s[:-1]) * unit[s[-1]] if s[-1] in unit else float(s)


def desk():
    two = [c for c in CARD["components"] if c.get("kind") in ("R", "C")]
    ics = [c for c in CARD["components"] if "part" in c]
    pull = {c["pins"]["2"]: val(c["value"], OHM) for c in two if c["kind"] == "R" and c["pins"]["1"] == "VCC"}
    cap = {c["pins"]["1"]: val(c["value"], FARAD) for c in two if c["kind"] == "C" and c["pins"]["2"] == "GND" and c["pins"]["1"] != "VCC"}
    recv = lambda net: [(c["ref"], c["part"], c["device"]) for c in ics for k, n in c["pins"].items() if n == net and c["part"] != "74x156"]
    bad = []

    print("1. 引上げで上がる線を受ける入力（10〜90% の時間 = 2.2 × R × C）")
    for net in sorted(PULL):
        r = pull[net]
        for ref, part, dev in sorted(set(recv(net))):
            if "ACT" in dev:
                # 0.8 V から 2.0 V まで上がる時間 ÷ 1.2 V が上限以下になる容量
                cmax = ACT_RATE[0] * 1.2 / (r * math.log((5 - VIL) / (5 - VIH))) * 1e3
                bad.append(f"{net} を {ref}（{dev}）が受けている")
                print(f"  外れ: {net}（{r/1e3:g} kΩ）→ {ref} {dev}。上限 {ACT_RATE[0]} ns/V（{ACT_RATE[1]}）には線の容量 {cmax:.1f} pF 以下が要る")
                continue
            lim, src = TT[part]
            print(f"  {net}（{r/1e3:g} kΩ）→ {ref} {part}: 上限 {lim} ns（{src}）。線の容量 {lim * 1e-9 / (2.2 * r) * 1e12:.0f} pF 以下で収まる")
    for net in sorted(cap.keys() & pull.keys()):
        other = [x for x in set(recv(net)) if x[1] != "74x14"]
        if other: bad.append(f"RC の線 {net} をシュミットでない入力が受けている: {other}")
    print(f"  抵抗とコンデンサで動く線 {sorted(cap.keys() & pull.keys())} は、どれも 74x14（シュミット入力）だけが受ける: {'はい' if not any('RC' in b for b in bad) else 'いいえ'}")
    for net, who in EXT.items():
        print(f"  {net}（引上げ {pull[net]/1e3:g} kΩ）は {who} が出す。引上げだけで上がるのは J12 が抜けたとき")

    print(f"2. 行の出力（{OC['src']}）と列の電圧")
    cols = [pull[f"COL{i}"] for i in range(4)]
    sink = sum(VCC[1] / r for r in cols)                      # 1 行の 4 個を同時に押したとき。ほかの行へ回り込んでも、流れ込むのは列の引上げ 4 本ぶんまで
    print(f"  選んだ行に流れ込む電流の上限 {sink*1e3:.2f} mA（列 4 本、{VCC[1]} V）。上限 {OC['iol']*1e3:g} mA")
    if sink > OC["iol"]: bad.append("行の出力の電流が上限を超える")
    for name, r, n in (("列（同じ列のほかのキー 4 個を押し、その行 4 本の漏れを受ける）", cols[0], 4), ("ROW6_n・ROW7_n", pull["ROW6_n"], 1)):
        vh = VCC[0] - n * OC["leak"] * r
        print(f"  {name}: H は {vh:.2f} V 以上（{VCC[0]} V − {n} × {OC['leak']*1e6:g} µA × {r/1e3:g} kΩ）。入力の H は {VIH} V 以上")
        if vh < VIH: bad.append(f"{name} の H が足りない")
    print(f"  L は {OC['vol']} V 以下（{OC['iol']*1e3:g} mA のとき）。入力の L は {VIL} V 以下")

    print("3. LED の電流")
    leds = [c for c in CARD["components"] if c.get("kind") in ("R", "RN") and "LED" in c["role"]]
    worst = max((VCC[1] - VF_MIN) / val(c["value"].split()[0], OHM) for c in leds)
    print(f"  1 灯の上限 {worst*1e3:.2f} mA（{VCC[1]} V、順電圧 {VF_MIN} V と仮定、抵抗 {sorted({c['value'] for c in leds})}）。出力の H を保証する電流は {IOH_LED*1e3:g} mA")
    if worst > IOH_LED: bad.append("LED の電流が、出力の H を保証する電流を超える")

    print("4. 初期化とスイッチの時間（しきい値は SN74HC14、4.5 V。値は公称。部品の幅は入れていない）")
    t = lambda tau, v: tau * math.log(4.5 / (4.5 - v)) * 1e3
    tau = pull["POR_RC"] * cap["POR_RC"]
    print(f"  初期化: {pull['POR_RC']/1e3:g} kΩ × {cap['POR_RC']*1e6:g} µF。電源が立ってから {t(tau, VTP[0]):.0f}〜{t(tau, VTP[1]):.0f} ms で明ける。「やり直し」を離した後も同じ")
    tau = pull["RUN_K"] * cap["RUN_K"]
    print(f"  スイッチ: {pull['RUN_K']/1e3:g} kΩ × {cap['RUN_K']*1e6:g} µF。閉じた側はすぐ効く。開いた側は {t(tau, VTP[0]):.1f}〜{t(tau, VTP[1]):.1f} ms 続けて開いてから効く")
    print(f"  閉じた直後に接点が {t(tau, VTP[0]):.1f} ms まで離れても、開いたとは見ない。閉じた接点に流れ続ける電流は {VCC[1]/pull['RUN_K']*1e3:.2f} mA")
    print(f"  接点は閉じるたびにコンデンサ（{cap['RUN_K']*1e6:g} µF）を直に放電する。1 回 {0.5*cap['RUN_K']*VCC[1]**2*1e6:.1f} µJ。電流を抑える抵抗は無い")
    print("机上の外れ", len(bad))
    for b in bad: print(" ", b)
    return len(bad)


class Cold(Sim):
    """初期化は 3 ms で明け、時計は 10 ms から動く（水晶の起動が初期化より遅い場合）。"""
    seen = None

    def after(s, d, job):
        if job[0] == "osc" and s.t == 0: d += 10_000_000
        super().after(d, job)

    def put(s, net, x, who):
        super().put(net, x, who)
        if s.t > 10_000 and (net in ("PWE_n", "LOE_n", "WOE_n", "MOE_n") and not s.v[net] or net == "RUN_SW" and s.v[net]):
            s.__dict__.setdefault("seen", set()).add(net)


def cold(n):
    def run(mems):
        out = []
        for seed in range(n):
            for name, old in mems:
                s = Cold(seed, old=old); s.go(20_000_000)
                got = dict(番地=s.num("LC", 8), 入力語=s.num("LD", 16), LOCK=s.v["LOCK"], ERR=s.v["ERR"], 書込み=s.we_seen, 出た線=sorted(s.seen or ()))
                if any(got.values()): out.append((seed, name, {k: v for k, v in got.items() if v}))
        return out
    t0 = time.time()
    now = run((("0000", lambda i: 0), ("FFFF", None)))
    print(f"いまの配線: 種 {n} × 記憶 2 通り。番地・入力語・LOCK・ERR が 0 でない、または書込み・出力・RUN の線が動いた: {len(now)}")
    for x in now[:10]: print(" ", x)
    keep = sim_loader.CARD
    old = copy.deepcopy(keep)
    for c in old["components"]:
        if c["ref"] == "U21": c["part"] = "74x163"; c["pins"]["1"] = "VCC"
    sim_loader.CARD = old
    try: was = run((("0000", lambda i: 0),))
    finally: sim_loader.CARD = keep
    print(f"対照（U21 を 74x163、1 番を VCC に戻す）: 種 {n} × 記憶 0000。同じ判定で {len(was)}")
    for x in was[:3]: print(" ", x)
    print(f"{time.time() - t0:.0f} 秒")
    return len(now) + (0 if was else 1)       # 対照で 1 件も出ないなら、試験が効いていない


if __name__ == "__main__":
    if sys.argv[1:2] == ["cold"]: raise SystemExit(bool(cold(int(sys.argv[2]) if len(sys.argv) > 2 else 150)))
    raise SystemExit(bool(desk()))
