"""U1 を PTN78020WAH に替え、J10 の手前にコイルとコンデンサを置いたときの電圧を ngspice 42 で計算する（D134）。

    python -B check_hold.py

第 2 案（../2026-12-22_power_entry2/）の配線と模型を読み、違うところだけ書き換える。第 2 案のファイルは変えない。
部品の模型は簡単なもので、実物の試験の代わりにはならない。降圧器の制御の速さと、内部のコンデンサは入っていない。
"""
import re, shutil, subprocess
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent / "2026-12-22_power_entry2" / "check_power.py"
code = SRC.read_text(encoding="utf-8").split('print("\\n異常時の動き（ngspice）")')[0]   # 計算の関数だけ使い、第 2 案の検査は回さない
E = {"__file__": str(SRC), "__name__": "entry2"}
import contextlib, io
with contextlib.redirect_stdout(io.StringIO()): exec(compile(code, str(SRC), "exec"), E)
LOAD = "\nBiso vbulk 0 I=3.75/max(V(vbulk),7)\nBled left 0 I=.12*min(1,max(0,V(left))/4)\n"

def swap(t, a, b):
    assert t.count(a) == 1, (t.count(a), a)
    return t.replace(a, b)

def net(setup, stop, meas, step="5u", L=10, dcr=20, cj=470, ej=30, damp=None, c3=470, e3=30, eb=50, tol=1.0, ij=.5, wiper=None, sat=1.0, **k):
    """L [µH]・dcr [mΩ]: J10 の手前のコイル（0 なら無し）。cj [µF]・ej [mΩ]: J10 の側に足す電解。c3・e3: 降圧器の出口。eb: 基板の電解の合成 [mΩ]"""
    t = E["netlist"](setup + LOAD, stop, meas, wiper=E["W"] if wiper is None else wiper, **k)
    # PTN78020W（SLTS228C 3 頁）: 停止 5.2 V・開始 5.5 V、停止の端子は開放で約 1.5 V・吸い込み 0.25 mA、電流制限 8.5 A（どれも代表値）
    t = swap(t, "V(u)>0.5 ? 3.4 : 4.2", "V(u)>0.5 ? 5.2 : 5.5")
    t = swap(t, "Ren en p5 10k", "Ren en p15 6k\nBp15 p15 0 V=0.3*V(p5)")
    t = swap(t, "V(en)>0.9", "V(en)>0.65")
    t = t.replace("min(9.8,", "min(8.5,")
    t = re.sub(r"^RC3e (\S+) C3x \S+$", rf"RC3e \1 C3x {e3}m", t, flags=re.M)
    t = re.sub(r"^CC3 (\S+) (\S+) \S+$", rf"CC3 \1 \2 {c3*tol}u", t, flags=re.M)
    t = swap(t, "Rcr vcc crx 0.05\nCcr crx 0 282u", f"Rcr vcc crx {eb}m\nCcr crx 0 {282*tol}u")
    t = swap(t, "Rcl left clx 0.05\nCcl clx 0 235u", f"Rcl left clx {eb}m\nCcl clx 0 {235*tol}u\nRci vin_u1 cix 5m\nCci cix 0 2.2u")
    t = swap(t, "I=0.5*min(1,max(0,V(j10))/4)", f"I={ij}*min(1,max(0,V(j10))/4)")
    if L:
        t = swap(t, "Rj10 vcc j10 0.0075", f"Lj vcc jx {L*sat}u\nRj jx j10 {dcr+7.5}m\nCj cjx 0 {cj*tol}u\nRcj j10 cjx {ej}m" + (f"\nRdamp vcc j10 {damp}" if damp else ""))
    return re.sub(r"^\.tran .*$", f".tran {step} {stop} 0 {step} uic", t, flags=re.M)

def sim(t):
    cmd = ["ngspice", "-b"] if shutil.which("ngspice") else ["wsl.exe", "-e", "ngspice", "-b"]
    r = subprocess.run(cmd, input=t.encode("ascii", "replace"), capture_output=True, timeout=900)
    text = (r.stdout + r.stderr).decode(errors="replace")
    got = {m[1]: float(m[2]) for m in re.finditer(r"^(\w+)\s*=\s*([-+\d.eE]+)", text, re.M)}
    if not got: raise RuntimeError(text[-1500:])
    return got

AT = (1, 5, 10, 20, 30, 40, 50)
STOP = "\nSst en 0 stc 0 SWS\n.model SWS SW(RON=1 ROFF=1e9 VT=0.5 VH=0)\nVstc stc 0 PWL(0 0 40m 0 40.00001m 1)"
def halt(short=None, **k):
    """降圧器だけが止まる。J10 の下がり [mV] と、左が 4.75 V を切るまでの時間 [µs]。short [Ω]: 止まると同時に出口が短絡する場合"""
    m = [".meas tran v0 FIND V(j10) AT=39.99m", ".meas tran m0 FIND V(vcc) AT=39.99m", ".meas tran l0 FIND V(left) AT=39.99m",
         *[f".meas tran d{a} FIND V(j10) AT={40+a/1000}m" for a in AT], *[f".meas tran m{a} FIND V(vcc) AT={40+a/1000}m" for a in AT],
         ".meas tran tl WHEN V(left)=4.75 FALL=1 TD=40m"]
    setup = E["ON"] + STOP + (f"\nSsh vcc 0 stc 0 SWH\n.model SWH SW(RON={short} ROFF=1e9 VT=0.5 VH=0)" if short else "")
    g = sim(net(setup, "40.4m", m, step="0.2u", **k))
    return {"v0": g["v0"], "left0": g["l0"], "drop": {a: 1e3 * (g["v0"] - g[f"d{a}"]) for a in AT}, "main": {a: 1e3 * (g["m0"] - g[f"m{a}"]) for a in AT}, "tl": 1e6 * (g.get("tl", 9) - .04)}

# 12 V 側のスイッチを 100 ms で切る（第 2 案の check_power.py の後半と同じ波形）
OFF = "Vadp adp0 0 PWL(0 0 0.1m 12 1 12)\nSadp adp0 adp ctl 0 SWM\n.model SWM SW(RON=0.01 ROFF=1e7 VT=0.5 VH=0)\nVctl ctl 0 PWL(0 1 100m 1 100.001m 0)"

if __name__ == "__main__":
    print("## 降圧器だけが止まったときの J10 の下がり [mV]\n")
    print("|条件|" + "|".join(f"{a} µs" for a in AT) + "|左が 4.75 V を切るまで|\n|---|" + "---:|" * (len(AT) + 1))
    worst = dict(tol=.8, sat=.7, ij=.6)
    cases = [("コイル無し（C3 470 µF・30 mΩ）", dict(L=0)), ("コイル無し、悪い側", dict(L=0, tol=.8, e3=50, eb=200, ij=.6)),
             *[(f"L {L} µH・{cj} µF・30 mΩ、公称", dict(L=L, cj=cj)) for L, cj in ((4.7, 470), (10, 220), (10, 470), (22, 470))],
             *[(f"L {L} µH・{cj} µF、悪い側", dict(L=L, cj=cj, ej=50, e3=50, eb=200, **worst)) for L, cj in ((4.7, 470), (10, 220), (10, 470), (22, 470))],
             ("L 10 µH・470 µF、悪い側、出口が 50 mΩ で短絡", dict(L=10, cj=470, ej=50, e3=50, eb=200, short=.05, **worst))]
    keep = {}
    for name, k in cases:
        g = keep[name] = halt(**k)
        print(f"|{name}|" + "|".join(f"{g['drop'][a]:.1f}" for a in AT) + f"|{g['tl']:.0f} µs（始め {g['left0']:.3f} V）|", flush=True)
    print("\n## 起動、J10 の負荷の段差、上側の短絡\n")
    FET = E["ON"] + "\nLf vin_u1 fx 0.2u\nSf fx vcc fc 0 SWF\n.model SWF SW(RON=0.02 ROFF=1e8 VT=0.5 VH=0)\nVfc fc 0 PWL(0 0 100m 0 100.001m 1)"
    STEP = E["ON"] + "\nIst j10 0 PWL(0 0 40m 0 40.001m .2 45m .2 45.001m 0)"
    print("|J10 の手前|起動の山（VCC／J10）|PWR が H になるまで|J10 で 0.2 A 増えたとき・減ったとき|上側の短絡の山（VCC／J10）|\n|---|---|---:|---|---|")
    for name, k in (("コイル無し", dict(L=0)), ("L 10 µH・220 µF・30 mΩ", dict(L=10, cj=220)), ("L 10 µH・470 µF・30 mΩ", dict(L=10, cj=470)), ("L 10 µH・470 µF・30 mΩ、並列 0.47 Ω", dict(L=10, cj=470, damp=.47)), ("L 22 µH・470 µF・30 mΩ", dict(L=22, cj=470))):
        a = sim(net(E["ON"], "120m", [".meas tran vm MAX V(vcc)", ".meas tran jm MAX V(j10)", ".meas tran tp WHEN V(pwr)=2.5 RISE=1"], **k))
        b = sim(net(STEP, "50m", [".meas tran v0 FIND V(j10) AT=39.9m", ".meas tran lo MIN V(j10) FROM=40m TO=45m", ".meas tran v1 FIND V(j10) AT=44.9m", ".meas tran hi MAX V(j10) FROM=45m TO=50m"], step="1u", **k))
        c = sim(net(FET, "110m", [".meas tran vm MAX V(vcc) FROM=99m", ".meas tran jm MAX V(j10) FROM=99m"], **k))
        print(f"|{name}|{a['vm']:.3f}／{a['jm']:.3f} V|{a['tp']*1e3:.1f} ms|−{1e3*(b['v0']-b['lo']):.1f}／+{1e3*(b['hi']-b['v0']):.1f} mV|{c['vm']:.2f}／{c['jm']:.2f} V|", flush=True)
    c = sim(net(OFF, "110m", [".meas tran tp WHEN V(pwr)=1 FALL=1 TD=100m", ".meas tran tj WHEN V(j10)=5.0 FALL=1 TD=100m", ".meas tran tv WHEN V(vbulk)=7.25 FALL=1 TD=100m"]))
    print(f"\n12 V の遮断: PWR が L になってから、VBULK 7.25 V まで {1e6*(c['tv']-c['tp']):.0f} µs、J10 5.00 V まで {1e6*(c['tj']-c['tp']):.0f} µs（公称値）")
