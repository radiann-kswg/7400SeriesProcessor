"""D133 試料周辺の計算。メーカーの制御回路を含まない。単位 V, A, Ω, µF, µs。"""
from math import exp
from pathlib import Path
import re
import sys


def ptn(rset):
    return 2.5 + 68625 / (6490 + rset)


def output(volts, before, after, esr, cap, time):
    """変換器の電流を切替前のまま固定した場合の端子電圧。"""
    final = volts / before * after
    decay = exp(-time / ((after + esr) * cap))
    return final + (volts - final) * after / (after + esr) * decay


def cases():
    # 名前、初期電圧、軽負荷 Ω、重負荷 Ω、ESR Ω、実効出力容量 µF。
    # 半導体の型番と ESR は未定。20 mΩ は MOSFET 経路の影響を見るための例。
    v = ptn(19500)
    yield "ptn_pair", v, 47, 1.5, .017, 470
    yield "ptn_bias", v, 47, 1 / (1/47 + 1/1.5), .017, 470
    yield "ptn_fet", v, 47, 1 / (1/47 + 1/1.52), .017, 470
    yield "ptn_min_c", v, 47, 1.5, .017, 376
    yield "ptn_esr", v, 47, 1.5, .050, 470
    yield "tsr", 5, 510, 82, .05, 10.2
    yield "tsr_50", 5, 510, 100, .05, 10.2


def steps():
    for name, volts, light, heavy, esr, cap in cases():
        yield name + "_up", volts, light, heavy, esr, cap
        yield name + "_down", volts, heavy, light, esr, cap


def deck():
    # 1 µs で抵抗負荷を切替。受動回路と初期電流のみを解き、制御応答は仮定しない。
    lines = ["D133 load fixtures, external components only",
             ".options reltol=1e-7 abstol=1e-12 vntol=1e-9",
             "Vgate g 0 PWL(0 0 1u 0 1.0001u 1)"]
    for name, v, r0, r1, esr, cap in steps():
        lines.extend([f"I{name} 0 {name} {v/r0:.14g}",
                      f"R{name} {name} c{name} {esr}",
                      f"C{name} c{name} 0 {cap}u",
                      f"B{name} {name} 0 I=V({name})*((1-V(g))/{r0}+V(g)/{r1})"])
        for us in (1, 5, 10):
            lines.append(f".measure tran {name}{us} FIND v({name}) AT={us+1}u")
    return "\n".join(lines + [".tran 0.005u 11.1u", ".end", ""])


def check(report):
    readings = dict(re.findall(r"(?m)^([a-z0-9_]+)\s*=\s*([0-9.+eE-]+)", report))
    errors = []
    for name, v, r0, r1, esr, cap in steps():
        for us in (1, 5, 10):
            key = f"{name}{us}"
            if key not in readings:
                raise ValueError(f"missing: {key}")
            error = abs(float(readings[key]) - output(v, r0, r1, esr, cap, us))
            if not error < 50e-6:
                raise ValueError(f"{key}: {error} V")
            errors.append(error)
    print(f"{len(errors)} readings, max difference {max(errors)*1e6:.2f} uV")


if __name__ == "__main__":
    if sys.argv[1:] == ["--deck"]:
        print(deck())
    elif len(sys.argv) == 3 and sys.argv[1] == "--check":
        check(Path(sys.argv[2]).read_text(encoding="utf-8-sig"))
    else:
        print("case,amps_before,amps_after,V_1us,V_5us,V_10us")
        for name, v, r0, r1, esr, cap in steps():
            row = [v/r0, v/r1] + [output(v, r0, r1, esr, cap, t) for t in (1, 5, 10)]
            print(name, *(f"{x:.6f}" for x in row), sep=",")
