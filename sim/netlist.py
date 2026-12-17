"""カード定義（hw/cards/<card>/card.json）の配線どおりに IC モデルをつないで評価する（信号レベルのモデル）。

ピン番号 → ピン名は pinspec から引き、IC モデルにはピン名で値を渡す。1 回の評価では全体を組み合わせ回路として
扱い、入力がそろった IC から順に評価する。VCC へのプルアップ抵抗（集合抵抗は共通端子が VCC のもの）がつながる
ネットは、どの出力もつながらなければ H とする。オープンコレクタ出力の 1 と 3 ステート出力の Hi-Z（None）は
解放として扱い、外部駆動を優先し、無駆動でプルアップがあれば H、両方無ければ誤りとする。出力のつながるネットは、その IC を
評価してから値が決まる。記憶は部品ごとに持つ。RAM は WE が L の評価で書き込み、
74x374 は連続する評価で CLK が 0 → 1 になったときだけ取り込む。74x161 同士は更新前の RCO を使う。
"""
from __future__ import annotations

import json
from pathlib import Path

from .ic74 import Ic7489, Ic74189, ic74181, ic74182, ic74284, ic74285

ROOT = Path(__file__).resolve().parents[1]
PINSPEC_DIRS = [ROOT / "hw" / "pinspec", ROOT / "collection" / "pcb-demo" / "_carrier" / "pinspec"]


def _bus(v: dict, prefix: str, n: int = 4) -> int:
    return sum(v[f"{prefix}{i}"] << i for i in range(n))


def _m181(v: dict) -> dict:
    o = ic74181(_bus(v, "A"), _bus(v, "B"), _bus(v, "S"), v["M"], v["Cn"])
    return {**{f"F{i}": (o.f >> i) & 1 for i in range(4)}, "Cn+4": o.cn4, "X": o.p, "Y": o.g, "A=B": o.aeqb}


def _m182(v: dict) -> dict:
    o = ic74182(v["Cn"], [v[f"P{i}"] for i in range(4)], [v[f"G{i}"] for i in range(4)])
    return {"Cn+x": o.cnx, "Cn+y": o.cny, "Cn+z": o.cnz, "P": o.p, "G": o.g}


def _word(v: dict, w: str) -> int:
    return sum(v[f"{w}{c}"] << i for i, c in enumerate("ABCD"))


def _m284(v: dict) -> dict:
    y = ic74284(_word(v, "1"), _word(v, "2"), v["GA"], v["GB"])
    return {f"Y{4 + i}": (y >> i) & 1 for i in range(4)}


def _m285(v: dict) -> dict:
    y = ic74285(_word(v, "1"), _word(v, "2"), v["GA"], v["GB"])
    return {f"Y{i}": (y >> i) & 1 for i in range(4)}


def _m157(v: dict) -> dict:
    src = "B" if v["SEL"] else "A"
    return {f"{i}Y": 0 if v["G"] else v[f"{i}{src}"] for i in range(1, 5)}


def _m257(v: dict) -> dict:
    src = "B" if v["SEL"] else "A"
    return {f"{i}Y": None if v["OE"] else v[f"{i}{src}"] for i in range(1, 5)}


def _m521(v: dict) -> dict:
    return {"EQ": int(v["G"] or _bus(v, "P", 8) != _bus(v, "Q", 8))}


def _m244(v: dict) -> dict:
    return {f"{g}Y{i}": None if v[f"{g}OE"] else v[f"{g}A{i}"] for g in "12" for i in range(1, 5)}


def _m240(v: dict) -> dict:
    return {f"~{{{g}Y{i}}}": None if v[f"~{{{g}G}}"] else 1 - v[f"{g}A{i}"] for g in "12" for i in range(1, 5)}


def _ram(ram: Ic7489):
    """74x89（ME・WE）と 74x189（S・RW）。ピン名の違いだけを吸収する。"""
    def model(v: dict) -> dict:
        me, we = (v["ME"], v["WE"]) if "ME" in v else (v["S"], v["RW"])
        q = ram.eval(_bus(v, "A"), sum(v[f"D{i + 1}"] << i for i in range(4)), me, we)
        return {f"Q{i + 1}": None if q is None else (q >> i) & 1 for i in range(4)}
    return model


def _reg374():
    """TI SDAS167C p.1。OE は保持内容に影響しない。"""
    last_clk = None
    q = [0] * 8  # Structural と同じ代表初期値。D34 により最初の書き込み前の値は保証しない。

    def model(v: dict) -> dict:
        nonlocal last_clk, q
        clk, oe = v["CLK"], v["OE"]
        data = [v[f"{i}D"] for i in range(1, 9)]
        if last_clk == 0 and clk == 1:
            q = data
        last_clk = clk
        return {f"{i}Q": None if oe else bit for i, bit in enumerate(q, 1)}
    return model


def _m573(v: dict) -> dict:
    # ponytail: pc の常時透過に限る。保持にも使うカードを足すときに状態を持たせる。
    if not v["LE"]:
        raise ValueError("74x573 の保持動作は未対応")
    return {f"Q{i}": None if v["OE"] else v[f"D{i}"] for i in range(8)}


class _Counter161:
    """SCLS297D / SDFS056B。RCO は ENP に依存しない。"""
    def __init__(self):
        self.clk = None
        self.q = 0  # 使用前に CLR を L にする（D34）

    def __call__(self, v: dict) -> dict:
        out = {f"Q{pin}": (self.q >> i) & 1 for i, pin in enumerate("ABCD")}
        out["RCO"] = v["ENT"] & int(self.q == 15)
        return out

    def advance(self, v: dict) -> None:
        if not v["CLR"]:
            self.q = 0
        elif self.clk == 0 and v["CLK"]:
            if not v["LOAD"]:
                self.q = _word(v, "")
            elif v["ENP"] and v["ENT"]:
                self.q = (self.q + 1) & 15
        self.clk = v["CLK"]


MODELS = {"74x181": _m181, "74x182": _m182, "74x284": _m284, "74x285": _m285,
          "74x157": _m157, "74x240": _m240, "74x244": _m244, "74x573": _m573,
          "74x257": _m257, "74x521": _m521, "74x760": _m244}  # 760 の開放は oc で扱う
STATEFUL = {"74x89": lambda: _ram(Ic7489()), "74x189": lambda: _ram(Ic74189()),
            "74x374": _reg374, "74x161": _Counter161}


def _pinspec(part: str) -> dict:
    for d in PINSPEC_DIRS:
        p = d / f"{part}.json"
        if p.is_file():
            return json.loads(p.read_text(encoding="utf-8"))
    raise FileNotFoundError(f"{part} の pinspec が無い")


class Card:
    def __init__(self, name: str):
        data = json.loads((ROOT / "hw" / "cards" / name / "card.json").read_text(encoding="utf-8"))
        self.ics, self.pullups, self.driven = [], set(), set()
        for c in data["components"]:
            if "kind" in c:
                pins = c["pins"]  # R はどちらかの端子、RN（集合抵抗）は 1 番の共通端子が VCC のときプルアップ
                if (c["kind"] == "R" and "VCC" in pins.values()) or (c["kind"] == "RN" and pins["1"] == "VCC"):
                    self.pullups |= set(pins.values()) - {"VCC"}
                continue
            spec = _pinspec(c["part"])["pins"]
            pins = {spec[num]["name"]: net for num, net in c["pins"].items()}
            oc = {spec[num]["name"] for num in c["pins"] if spec[num]["dir"] == "open_collector"}
            self.driven |= {pins[spec[num]["name"]] for num in c["pins"]
                            if spec[num]["dir"] in ("output", "open_collector", "tri_state")} - {"NC"}
            model = STATEFUL[c["part"]]() if c["part"] in STATEFUL else MODELS[c["part"]]
            self.ics.append((model, pins, oc))
        self.counters = [(ic, pins) for ic, pins, _ in self.ics if isinstance(ic, _Counter161)]

    def eval(self, inputs: dict[str, int]) -> dict[str, int]:
        """inputs（ネット名 → 0/1）を与え、全ネットの値を返す。"""
        if self.counters:
            # 同一の CLK↑ で上位が見るのは下位の計数前の RCO。部品の記載順に依存させない。
            before = self._settle(inputs)
            for counter, pins in self.counters:
                counter.advance({p: before[n] for p, n in pins.items() if n != "NC"})
        return self._settle(inputs)

    def _settle(self, inputs: dict[str, int]) -> dict[str, int]:
        # 出力のつながらないプルアップのネットだけを先に H と置く（出力のつながるネットは駆動元の評価を待つ）
        # ponytail: 1 本のネットを複数のオープンコレクタ出力で共有する（ワイヤード AND）のは未対応
        nets = {"VCC": 1, "GND": 0, **dict.fromkeys(self.pullups - self.driven, 1), **inputs}
        todo = self.ics
        while todo:
            left = []
            for ic in todo:
                model, pins, oc = ic
                try:
                    out = model({p: nets[n] for p, n in pins.items() if n in nets})
                except KeyError:  # 入力がまだそろっていない
                    left.append(ic)
                    continue
                for p, v in out.items():
                    n = pins.get(p, "NC")
                    if n == "NC":
                        continue
                    if v is None or (p in oc and v):   # 解放（Hi-Z、オープンコレクタの 1）
                        if n in inputs:
                            continue
                        if n not in self.pullups:
                            raise ValueError(f"出力 {p} が解放されたネット {n} にプルアップが無い")
                        v = 1
                    elif n in inputs:
                        raise ValueError(f"外部とカードの出力が競合: {n}")
                    nets[n] = v
            if len(left) == len(todo):
                raise ValueError("入力のそろわない IC が残った（未駆動のネットかループがある）")
            todo = left
        return nets
