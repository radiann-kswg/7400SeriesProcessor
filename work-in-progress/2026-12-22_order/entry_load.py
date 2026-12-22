"""D118〜120・D123 の結合試算。check_power.py と同じ ngspice と部品模型を使う。"""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path


def model():
    path = Path(__file__).resolve().parent.parent / "2026-12-22_power_entry/check_power.py"
    spec = spec_from_file_location("power_entry", path)
    entry = module_from_spec(spec)
    # 元の全試験を通った同じ模型だけを使う。
    try:
        spec.loader.exec_module(entry)
    except SystemExit as end:
        if end.code != 0:
            raise
    return entry


def examine(entry):
    # 3.32 A にさらに 120 mA を左で負荷。PS1 の入力は定電力と仮定。
    # 未定のドライバ・表示分を含む最大値ではない。電源断側は入力電圧で打切り。
    for ps in (0, 1.72/.8, 3/.8):
        load = f"""
Bisol vbulk 0 I={ps}/max(V(vbulk),7)
Bdisplay left 0 I={.12 if ps else 0}*min(1,max(0,V(left))/4)
"""
        meas = [
            ".meas tran tp WHEN v(pwr)=2.0 RISE=1",
            ".meas tran tu WHEN v(j10)=5 RISE=1",
            ".meas tran vstart FIND v(j10) WHEN v(pwr)=2.0 RISE=1",
            ".meas tran imain AVG i(vf1) FROM=70m TO=90m",
            ".meas tran tf WHEN v(pwr)=2.0 FALL=1 TD=100m",
            ".meas tran tj WHEN v(j10)=5 FALL=1 TD=100m",
            ".meas tran tv WHEN v(vbulk)=7.14 FALL=1 TD=100m",
        ]
        g = entry.run("複合負荷", entry.OFF + load, "110m", meas)
        print(f"PS1 in={ps:.2f} W, F1={g['imain']:.3f} A, "
              f"J10 at PWR={g['vstart']:.4f} V, startup gap={(g['tu']-g['tp'])*1e6:.1f} us, "
              f"off to dropout={(g['tv']-g['tf'])*1e6:.1f} us, off to 5V={(g['tj']-g['tf'])*1e6:.1f} us")
        assert g["tf"] < min(g["tv"], g["tj"])
    # 接触不良・調整ずれなどで許可を出せる 5 V 未満の定常点があるか。
    g = entry.run("調整差", entry.ON, "40m", entry.end("39m", "pwr", "j10", "left"), wiper=entry_wiper(entry, 4.99))
    print("trim fault", g)
    assert g["pwrend"] > 2 and g["j10end"] < 5, "反例が変わったため禁止条件を再審査"


def entry_wiper(entry, target):
    return min(range(10001), key=lambda r: abs(entry.vo(r) - target))


if __name__ == "__main__":
    examine(model())
