"""J10（pmem）・右の母板・左の母板の 5 V が、異常のときにどれだけ離れるかを ngspice 42 で計算する（D119・D134）。

    python -B check_rails.py

回路と模型は ../2026-12-22_power_buck/check_hold.py（コイル 10 µH ＋ J10 側 470 µF）をそのまま使う。
信号線を通って回り込む電流は入れていない。離れた電圧がそのまま信号線に掛かる、として signals.py で扱う。
"""
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "2026-12-22_power_buck"))
import check_hold as h

E = h.E
WORST = dict(L=10, cj=470, ej=50, e3=50, eb=200, tol=.8, sat=.7, ij=.6)
DIFF = "\nBdj dj 0 V=V(j10)-V(vcc)\nBdl dl 0 V=V(j10)-V(left)\nBdr dr 0 V=V(vcc)-V(left)"

def meas(t0, t1):
    m = []
    for d in ("dj", "dl", "dr"):
        m += [f".meas tran {d}hi MAX V({d}) FROM={t0} TO={t1}", f".meas tran {d}lo MIN V({d}) FROM={t0} TO={t1}"]
    for v in (.3, .5):
        m += [f".meas tran a{int(v*10)} WHEN V(dj)={v} RISE=1 TD={t0}", f".meas tran b{int(v*10)} WHEN V(dj)={v} FALL=LAST TD={t0}"]
    return m + [f".meas tran jend FIND V(j10) AT={t1}", f".meas tran vend FIND V(vcc) AT={t1}", f".meas tran lend FIND V(left) AT={t1}"]

DIODE = "\nVjv j10 jd 0\nDjv jd vcc DS"
def short(r): return f"\nSsh vcc 0 stc 0 SWH\n.model SWH SW(RON={r} ROFF=1e9 VT=0.5 VH=0)"
FET = "\nLf vin_u1 fx 0.2u\nSf fx vcc fc 0 SWF\n.model SWF SW(RON=0.02 ROFF=1e8 VT=0.5 VH=0)\nVfc fc 0 PWL(0 0 40m 0 40.001m 1)"
# J21 の 5 V が運転中に外れる。0.055 Ω の線（左への配線と接点）を、40 ms で開く
CASES = [
    ("起動（12 V を入れる）", "0", "60m", E["ON"], {}),
    ("降圧器だけが止まる", "39.99m", "60m", E["ON"] + h.STOP, {}),
    ("降圧器の出口が 50 mΩ で短絡", "39.99m", "60m", E["ON"] + h.STOP + short(.05), {}),
    ("降圧器の出口が 1 mΩ で短絡", "39.99m", "60m", E["ON"] + h.STOP + short(.001), {}),
    ("上側の短絡で過電圧の保護が働く", "39.9m", "60m", E["ON"] + FET, {}),
    ("12 V の遮断", "99.9m", "115m", h.OFF, {}),
    ("J21 の 5 V だけが初めから開放", "0", "130m", E["ON"], dict(contact={"VCC"})),
    ("J21 の 5 V が運転中に外れる", "39.99m", "150m", E["ON"] + "\nVo21 o21 0 PWL(0 1 40m 1 40.001m 0)", dict(open21=True)),
]

def one(case, k, diode):
    """diode: コイルと並列に、J10 → 右の向きのショットキー（第 2 案の D1 と同じ模型、IS 2 µA・40 mΩ）を足す"""
    name, t0, t1, setup, x = case; x = dict(x); cut = x.pop("open21", False)
    t = h.net(setup + DIFF + (DIODE if diode else ""), t1, meas(t0, t1) + ([f".meas tran ipk MAX i(vjv) FROM={t0} TO={t1}"] if diode else []), step="1u", **k, **x)
    if cut:
        t = h.swap(t, "Rj21 vcc left 0.055", "Sj21 vcc left o21 0 SWJ\n.model SWJ SW(RON=0.055 ROFF=1e9 VT=0.5 VH=0)")
    return h.sim(t)

def drop(diode):
    """降圧器だけが止まったとき、J10 の下がり [mV]（悪い側）"""
    g = h.sim(h.net(E["ON"] + h.STOP + (DIODE if diode else ""), "40.1m", [".meas tran v0 FIND V(j10) AT=39.99m"] + [f".meas tran d{a} FIND V(j10) AT={40+a/1000}m" for a in (10, 20)], step="0.2u", **WORST))
    return [1e3 * (g["v0"] - g[f"d{a}"]) for a in (10, 20)]

if __name__ == "__main__":
    jobs = [(c, n, k, d) for d in (0, 1) for c in CASES for n, k in (("公称", {}), ("悪い側", WORST))]
    with ThreadPoolExecutor(4) as pool:
        got = list(pool.map(lambda j: one(j[0], j[2], j[3]), jobs)); hold = list(pool.map(drop, (0, 1)))
    for d in (0, 1):
        print(f"\n## {'コイルと並列にショットキー' if d else 'コイルだけ'}　降圧器が止まったときの J10 の下がり（悪い側）10 µs {hold[d][0]:.1f} mV、20 µs {hold[d][1]:.1f} mV\n")
        print("|出来事|部品|J10 − 右 [V]（最大／最小）|J10 が 0.3 V・0.5 V 以上高い時間|J10 − 左 [V]|右 − 左 [V]|ダイオードの山 [A]|\n|---|---|---|---|---|---|---|")
        for (c, n, _, x), g in zip(jobs, got):
            if x != d: continue
            w = "、".join(f"{1e6*(g[f'b{v}']-g[f'a{v}']):.0f} µs" if f"a{v}" in g and f"b{v}" in g else "なし" for v in (3, 5))
            print(f"|{c[0]}|{n}|+{g['djhi']:.3f}／{g['djlo']:.3f}|{w}|+{g['dlhi']:.3f}／{g['dllo']:.3f}|+{g['drhi']:.3f}／{g['drlo']:.3f}|{g.get('ipk', 0):.2f}|")
