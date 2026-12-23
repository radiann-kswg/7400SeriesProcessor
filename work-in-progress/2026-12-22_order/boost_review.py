"""D124・125・131 昇圧器の比較。仮定の違いによる反例。機器の動作予測ではない。"""
from math import exp

import nch6300 as base

LOCAL, MODULE = 10.33, 220
C_UF = LOCAL + MODULE


def switching(model, level, pull_up=False):
    """制御線の断線は None。停止中の出力電圧を意味しない。"""
    if level is None and pull_up:
        level = 1
    if model == "NCH6300HV":
        return base.enabled(level)
    if model == "MAX1771":
        return None if level is None else level == 0
    raise ValueError(model)


def limits():
    # ステップ時の要求電流と、定電力負荷で定常解があるための必要条件。
    rows = []
    for m in base.models():
        p = m["mA"] * base.MIN12 / 1000
        i = m["logic_A"]
        rows.append(dict(step=base.MAX12/22 + i, W=p,
                         r_min=base.MAX12/(.250-i), r_max=base.MIN12**2/(4*p)))
    return rows


def ramp(seconds, trip=.375, r=22, scale=1.2):
    """放電済みから直線立上り、昇圧は停止。要求値が trip を超すと電源停止と仮定。
    最大要求はランプ終端直前。logic_A は全期間加算。実機の過負荷曲線は未知。
    """
    c = MODULE * scale * 1e-6
    slope = base.MAX12 / seconds
    peak = slope * (LOCAL*scale*1e-6 + c*(1-exp(-seconds/(r*c))))
    return peak + base.models()[0]["logic_A"] <= trip


if __name__ == "__main__":
    print(limits())
    print("unloaded ramp only", [(ms, ramp(ms/1000)) for ms in (3, 30)])
