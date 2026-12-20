#!/usr/bin/env python3
"""カード定義（hw/cards/<card>/card.json）から配線表と KiCad 回路図を生成する。

    python scripts/gen_card.py <card> [<card> ...]   指定カードだけ
    python scripts/gen_card.py --all [--svg] [--erc]
    python scripts/gen_card.py --all --wired --svg  別冊 hw/wiring/ のみ

生成物（手で編集しない）:
    hw/cards/<card>/WIRING.md          IC ごとのピン配線表とネット一覧
    hw/cards/<card>/<card>.kicad_sch   実ピン配置どおりの DIP 箱シンボル + ネットラベルの回路図
    hw/cards/<card>/svg/<card>.svg     --svg 指定時（kicad-cli が必要）

ピン情報は pinspec（一次資料を目視照合した JSON）からだけ取る。pinspec が無い型番を含む
カードは生成しない。探す順は hw/pinspec/ → collection/pcb-demo/_carrier/pinspec/。
受動部品（kind が R / C / CP / LED）は 2 端子の部品として扱い、pinspec は要らない。集合抵抗（kind が RN）は
共通端子型（1 番が共通端子、2 番以降が各素子）として扱い、ピン数は card.json の pins の数で決まる。
Python 標準ライブラリのみで動く。
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CARDS = ROOT / "hw" / "cards"
PINSPEC_DIRS = [ROOT / "hw" / "pinspec", ROOT / "collection" / "pcb-demo" / "_carrier" / "pinspec"]
NC = "NC"
POWER_NETS = {"power": "VCC", "ground": "GND"}
KICAD_PIN_TYPE = {
    "input": "input", "output": "output", "tri_state": "tri_state",
    "open_collector": "open_collector", "bidirectional": "bidirectional",
    "nc": "no_connect", "power": "power_in", "power_out": "power_out",
    "ground": "power_in", "passive": "passive",
}
# 受動部品の種類 → (1 番の名前, 2 番の名前)。CP は有極性コンデンサで 1 番が +
PASSIVES = {"R": ("1", "2"), "C": ("1", "2"), "CP": ("+", "-"), "LED": ("K", "A"),
            "SW": ("1", "2"), "BT": ("+", "-"), "DIODE": ("K", "A")}
MULTIPIN = {"RGB": ("A", "R", "G", "B"), "TAP": ("2", "OUT", "16", "OUT", "64", "OUT", "256", "OUT")}
NETWORKS = {"RN"}  # 共通端子型の集合抵抗。1 番が共通端子
DEFAULT_CLI = r"C:\Program Files\KiCad\10.0\bin\kicad-cli.exe"
_NS = uuid.UUID("7400c0de-0000-4000-8000-000000000000")


class CardError(Exception):
    pass


def rel(path: Path) -> str:
    return path.relative_to(ROOT).as_posix()


def load_pinspec(part: str) -> tuple[dict, Path]:
    for d in PINSPEC_DIRS:
        p = d / f"{part}.json"
        if p.is_file():
            return json.loads(p.read_text(encoding="utf-8")), p
    raise CardError(f"{part}: pinspec が無い（一次資料の照合が済むまで生成しない）")


def load_card(card: str) -> dict:
    path = CARDS / card / "card.json"
    if not path.is_file():
        raise CardError(f"{rel(path)} が無い")
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("card") != card:
        raise CardError(f"{card}: card.json の card がフォルダ名と一致しない")
    if data.get("interconnect") or any("port" in c for c in connectors(data)):
        system = json.loads((ROOT / "hw/system.json").read_text(encoding="utf-8"))
        if data.get("interconnect") == "motherboard":
            jacks = system["motherboard"]
            for j in jacks:
                if "port" not in j:
                    if j["mate"] == card:
                        raise CardError("本体を本体に挿すことはできない")
                    face = load_card(j["mate"])["connector"]
                    j["signals"] = face["signals"]
                    if "nc" in face:
                        j["nc"] = face["nc"]
                j["value"] = j["mate"]
                j["note"] = j["mate"] + " J1 と同番"
            data["connector"], data["extra_connectors"] = jacks[0], jacks[1:]
        for conn in connectors(data):
            if "port" not in conn:
                continue
            port = system.get("ports", {}).get(conn["port"])
            if {"signals", "nc", "reserve"} & conn.keys() or not port or not port.get("signals"):
                raise CardError(f"{conn['ref']}: port は system.json の定義だけを参照する")
            for key in ("signals", "nc", "reserve"):
                if key in port:
                    conn[key] = port[key].copy()
        if data.get("interconnect"):
            used = {n for j in connectors(data) for n in j["signals"]}
            groups = {s["name"]: s["desc"] for s in system["signals"]
                      if s["scope"] == "カード間" and expand_bus(s["name"]) & used}
            data["nets"] = {n: desc for bus, desc in groups.items() for n in sorted(expand_bus(bus) & used)}
            data["net_groups"] = groups
    return data


def connectors(data: dict) -> list[dict]:
    return ([data["connector"]] if data.get("connector") else []) + data.get("extra_connectors", [])


def passive_spec(kind: str, n_pins: int = 2) -> dict:
    if kind in NETWORKS:
        if n_pins < 3:
            raise CardError("集合抵抗は 3 ピン以上（共通端子 + 素子 2 個以上）")
        names = ["COM"] + [str(i) for i in range(2, n_pins + 1)]
    elif kind in PASSIVES:
        names = PASSIVES[kind]
    elif kind in MULTIPIN:
        names = MULTIPIN[kind]
    else:
        raise CardError(f"受動部品の種類 {kind} は未対応（{' / '.join([*PASSIVES, *NETWORKS, *MULTIPIN])}）")
    return {"package_pins": len(names), "pins": {str(i): {"name": n, "dir": "passive"}
                                                 for i, n in enumerate(names, 1)}}


def net_purposes(data: dict) -> dict[str, str]:
    """card.json の nets（ネット → 用途）。"A0..7"・"RQ0..7_n" のような範囲は 1 本ずつに展開する。"""
    out = {}
    for key, text in data.get("nets", {}).items():
        m = re.fullmatch(r"(.*?)(\d+)\.\.(\d+)(.*)", key)
        out.update(dict.fromkeys([f"{m[1]}{i}{m[4]}" for i in range(int(m[2]), int(m[3]) + 1)] if m else [key], text))
    return out


def expand_bus(bus: str) -> set[str]:
    if bus == "CSWIN":
        return {"MAN", "STEP_SW", "FREQ"}
    return set(net_purposes({"nets": dict.fromkeys(bus.split(" / "), "")}))


def interface_pins(data: dict) -> dict[str, str]:
    """境界図の内部ブロック X1。信号ごとに J1 の最初の同名端子番号を使う。"""
    pins = {}
    for i, name in enumerate(data["connector"]["signals"], 1):
        if name != NC and name not in pins.values():
            pins[str(i)] = name
    return pins


def check_card(data: dict) -> tuple[list[dict], dict[str, list[str]], list[str]]:
    """定義を検証し、(部品リスト, ネット→接続先, 警告) を返す。"""
    comps, nets, dirs, warnings = [], {}, {}, []
    supplies = set()
    refs = [c["ref"] for c in data["components"]]
    refs.extend(c["ref"] for c in connectors(data))
    dup = sorted({r for r in refs if refs.count(r) > 1})
    if dup:
        raise CardError(f"参照名が重複している: {dup}")
    for comp in data["components"]:
        spec, spec_path = ((passive_spec(comp["kind"], len(comp["pins"])), None) if "kind" in comp
                           else load_pinspec(comp["part"]))
        pins, why = spec["pins"], comp.get("nc", {})
        missing = sorted(set(pins) - set(comp["pins"]), key=int)
        extra = sorted(set(comp["pins"]) - set(pins), key=int)
        if missing or extra:
            raise CardError(f"{comp['ref']}: 未割当ピン {missing} / pinspec に無いピン {extra}")
        # 573 の OE を L 固定すると全 Q が常時駆動。競合も通常の出力と同様に検査する。
        always_on = comp.get("part") == "74x573" and any(
            pin["name"] == "OE" and "active_low" in pin.get("attr", []) and comp["pins"][num] == "GND"
            for num, pin in pins.items())
        for num, pin in pins.items():
            net, at = comp["pins"][num], f"{comp['ref']} ピン {num}（{pin['name']}）"
            want = POWER_NETS.get(pin["dir"])
            if pin["dir"] == "power" and "supply" in comp:
                want = comp["supply"]
                if not want or want in (*POWER_NETS.values(), NC):
                    raise CardError(f"{at}の専用電源名が不正")
                supplies.add(want)
            if pin["dir"] == "power_out" and net == NC:
                raise CardError(f"{at}の電源出力が未接続")
            if want and net != want:
                raise CardError(f"{at}は {want} に接続する")
            if not want and net in POWER_NETS.values() and pin["dir"] not in ("input", "passive"):
                raise CardError(f"{at}・{pin['dir']} を {net} に直結している")
            if net == NC:
                if pin["dir"] == "input" and "float_disables_watchdog" not in pin.get("attr", []):
                    warnings.append(f"{at}は入力なのに未接続")
                if not why.get(num):
                    warnings.append(f"{at}の未接続に理由（nc）が無い")
                continue
            nets.setdefault(net, []).append(f"{comp['ref']}.{num}（{pin['name']}）")
            dirs.setdefault(net, []).append("output" if always_on and pin["dir"] == "tri_state" else pin["dir"])
        comps.append({"def": comp, "spec": spec, "spec_path": spec_path})
    onboard = set(nets)
    through = set(data.get("pass_through", []))
    link = data.get("interconnect")
    if link and (link not in ("motherboard", "boundary") or comps or through
                 or (link == "boundary" and len(connectors(data)) != 1)):
        raise CardError("本体配線・境界図は接続口専用")
    for conn in connectors(data):
        nc = conn.get("nc", {})
        if set(nc) != {str(i) for i, s in enumerate(conn["signals"], 1) if s == NC} or not all(nc.values()):
            raise CardError(f"{conn['ref']}: NC と未接続理由の対応が不正")
        for pin, reason in conn.get("reserve", {}).items():
            if not reason or not 1 <= int(pin) <= len(conn["signals"]) or conn["signals"][int(pin)-1] != "GND":
                raise CardError(f"{conn['ref']}.{pin}: 版 A の予約帰路は GND に直結する")
        for i, sig in enumerate(conn["signals"], 1):
            if sig == NC:
                continue
            if not link and sig not in onboard and sig not in through:
                warnings.append(f"コネクタ信号 {sig} はどの部品にも接続されていない")
            pin = f".{i}" if data.get("extra_connectors") or link else ""
            nets.setdefault(sig, []).append(f"{conn['ref']}{pin}（コネクタ）")
            dirs.setdefault(sig, []).append("connector")
    if link == "boundary":
        for pin, sig in interface_pins(data).items():
            nets[sig].append(f"X1.{pin}（内部回路との境界）")
    for sig in sorted(through):
        if sig in onboard or sum(sig in c["signals"] for c in connectors(data)) != 2:
            raise CardError(f"{sig}: 通過線は二つのコネクタ間だけに接続する")
    for net in supplies | {n for n, d in dirs.items() if "power_out" in d}:
        d = dirs[net]
        if net not in supplies or d.count("power_out") != 1 or any(
                t in d for t in ("connector", "output", "tri_state", "bidirectional", "open_collector")):
            raise CardError(f"専用電源 {net} の供給元・負荷が不正")
    resistor_paths = {}
    for c in comps:
        d = c["def"]
        if d.get("kind") in ("R", *NETWORKS):  # 抵抗は 1 番と、2 番以降のそれぞれの間をつなぐ
            a = d["pins"]["1"]
            for num, b in d["pins"].items():
                if num == "1" or NC in (a, b):
                    continue
                resistor_paths.setdefault(a, set()).add(b)
                resistor_paths.setdefault(b, set()).add(a)
    driven = set(POWER_NETS.values()) | supplies
    driven.update(net for net, d in dirs.items() if any(x in ("output", "connector") for x in d))
    purpose = net_purposes(data)
    for net, ends in sorted(nets.items()):
        if len(ends) == 1:
            warnings.append(f"ネット {net} の接続先が 1 か所だけ（{ends[0]}）")
        if net in POWER_NETS.values():
            continue
        if not purpose.get(net):
            warnings.append(f"ネット {net} に用途（nets）が書かれていない")
        d = dirs[net]
        if d.count("output") > 1:
            warnings.append(f"ネット {net} にトーテムポール出力が {d.count('output')} 個つながっている")
        if "input" in d:
            reached, pending = set(), [net]
            while pending:
                current = pending.pop()
                if current in reached:
                    continue
                reached.add(current)
                if current in driven:
                    break
                pending.extend(resistor_paths.get(current, set()) - reached)
            if not reached & driven:
                warnings.append(f"ネット {net} に駆動元が無い（直流経路なし）")
    warnings += [f"用途だけ書かれたネット {n}（どこにもつながっていない）" for n in purpose if n not in nets]
    return comps, nets, warnings


# --- 配線表 -----------------------------------------------------------
def write_wiring(card: str, data: dict, comps, nets, warnings) -> Path:
    out = [f"# {card} 配線表", "",
           "> `scripts/gen_card.py` による生成物。手で編集せず `card.json` を直して再生成する。", "",
           f"- 名称: {data.get('title', '')}",
           f"- 実装する役割: {', '.join(data.get('roles', [])) or '接続口のみ（役割カード外）'}",
           f"- 状態: {data.get('status', 'draft')}"]
    out += [f"- 回路図: [`{card}.kicad_sch`]({card}.kicad_sch) / [`svg/{card}.svg`](svg/{card}.svg)"]
    if data.get("notes"):
        out += ["", *[f"- 補足: {n}" for n in data["notes"]]]
    for c in comps:
        d, spec = c["def"], c["spec"]
        if "kind" in d:
            continue
        src = spec.get("device_sources", {}).get(d.get("device"), spec.get("source", {}))
        out += ["", f"## {d['ref']} — {d['part']}（{d.get('device', '実型番未定')}）", "",
                f"- 役割: {d.get('role', '')}",
                f"- pinspec: `{rel(c['spec_path'])}`（{src.get('doc_id') or 'DocID の記載なし'} / 照合日 {src.get('checked', '?')}"
                f" / 読み取り信頼度 {src.get('confidence', '?')}%）", "",
                "| ピン | 名称 | 方向 | 接続ネット |", "|---:|---|---|---|"]
        for num in sorted(spec["pins"], key=int):
            pin = spec["pins"][num]
            name = pin["name"] + ("（L アクティブ）" if "active_low" in pin.get("attr", []) else "")
            net = d["pins"][num]
            shown = f"（未接続: {d.get('nc', {}).get(num, '理由なし')}）" if net == NC else f"`{net}`"
            out.append(f"| {num} | {name} | {pin['dir']} | {shown} |")
    passives = [c["def"] for c in comps if c["def"].get("kind") in PASSIVES]
    if passives:
        out += ["", "## 受動部品", "", "| 参照名 | 種類 | 値 | 1 番 | 2 番 | 役割 |", "|---|---|---|---|---|---|"]
        out += [f"| {p['ref']} | {p['kind']} | {p.get('value', '')} | `{p['pins']['1']}` | `{p['pins']['2']}` | "
                f"{p.get('role', '')} |" for p in passives]
    for c in comps:
        d = c["def"]
        if d.get("kind") in MULTIPIN:
            out += ["", f"## {d['ref']} — {d['value']}", "", d["role"], "",
                    "| 端子 | 機能 | 接続 |", "|---:|---|---|"]
            for num, pin in c["spec"]["pins"].items():
                shown = d.get("nc", {}).get(num, d["pins"][num])
                out.append(f"| {num} | {pin['name']} | {shown} |")
    networks = [c["def"] for c in comps if c["def"].get("kind") in NETWORKS]
    if networks:
        out += ["", "## 集合抵抗（共通端子型）", "", "| 参照名 | 値 | 1 番（共通） | 2 番〜（素子） | 役割 |",
                "|---|---|---|---|---|"]
        out += [f"| {p['ref']} | {p.get('value', '')} | `{p['pins']['1']}` | "
                f"{'、'.join(f'{k}: `{v}`' for k, v in sorted(p['pins'].items(), key=lambda kv: int(kv[0])) if k != '1')} | "
                f"{p.get('role', '')} |" for p in networks]
    for conn in connectors(data):
        out += ["", f"## {conn['ref']} — カードコネクタ（{conn.get('note', '')}）", "",
                "| 端子 | 信号 |", "|---:|---|"]
        for i, s in enumerate(conn["signals"], 1):
            note = conn.get("nc", {}).get(str(i), "")
            if str(i) in conn.get("reserve", {}):
                note = "版 A は直結。改版時の候補 " + conn["reserve"][str(i)]
            out.append(f"| {i} | `{s}`{' ' + note if note else ''} |")
    purpose = {"VCC": "5 V 電源", "GND": "グラウンド", **net_purposes(data)}
    out += ["", "## ネット一覧", "", "| ネット | 用途 | 接続先 |", "|---|---|---|"]
    out += [f"| `{n}` | {purpose.get(n, '')} | {'、'.join(ends)} |" for n, ends in sorted(nets.items())]
    out += ["", "## 検査結果", ""]
    out += [f"- 警告: {w}" for w in warnings] or ["- 警告なし"]
    path = CARDS / card / "WIRING.md"
    path.write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n")
    return path


# --- KiCad 回路図 -----------------------------------------------------
PITCH, HALF_W, PIN_LEN, STUB = 2.54, 10.16, 5.08, 2.54
FONT = "(effects (font (size 1.27 1.27)))"


def _uid(*key: str) -> str:
    return str(uuid.uuid5(_NS, "/".join(key)))


def _f(v: float) -> str:
    return f"{round(v, 4):g}"


def _q(text: str) -> str:
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'


def _lib_symbol(name: str, ref_prefix: str, left: list, right: list,
                half_w: float = HALF_W) -> tuple[str, dict, float]:
    """left / right は上から順の (番号, 名称, 種別)。戻り値は (S 式, ピン座標, 半高)。"""
    rows = max(len(left), len(right), 1)
    half_h = rows * PITCH / 2 + PITCH / 2
    top = (rows - 1) * PITCH / 2
    pos, pins = {}, []
    for side, plist in (("L", left), ("R", right)):
        for i, (num, pname, ptype) in enumerate(plist):
            x = -(half_w + PIN_LEN) if side == "L" else half_w + PIN_LEN
            y = top - i * PITCH
            pos[num] = (x, y, side)
            pins.append(f'        (pin {ptype} line (at {_f(x)} {_f(y)} {0 if side == "L" else 180}) '
                        f'(length {_f(PIN_LEN)}) (name {_q(pname)} {FONT}) (number {_q(num)} {FONT}))')
    body = "\n".join([
        f'    (symbol {_q("card:" + name)} (pin_names (offset 1.016)) (exclude_from_sim no) (in_bom yes) (on_board yes)',
        f'      (property "Reference" {_q(ref_prefix)} (at 0 {_f(half_h + 1.27)} 0) {FONT})',
        f'      (property "Value" {_q(name)} (at 0 {_f(-half_h - 1.27)} 0) {FONT})',
        '      (property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))',
        '      (property "Datasheet" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))',
        f'      (symbol {_q(name + "_0_1")}',
        f'        (rectangle (start {_f(-half_w)} {_f(half_h)}) (end {_f(half_w)} {_f(-half_h)}) '
        '(stroke (width 0.254) (type default)) (fill (type background))))',
        f'      (symbol {_q(name + "_1_1")}', *pins, "      ))"])
    return body, pos, half_h


def write_schematic(card: str, data: dict, comps, *, wiring: Path | None = None) -> Path:
    root_uuid = _uid(card, "root")
    libs, body = [], []
    sheet = None
    if wiring is not None:
        if __package__:
            from .wire_sheet import WireSheet
        else:
            from wire_sheet import WireSheet
        sheet = WireSheet(card, data, comps, body, _uid, _q)
    conn = data.get("connector")
    link = data.get("interconnect")
    lamps = [c for c in comps if c["def"].get("kind") == "LED"]
    tall = bool(conn and len(conn["signals"]) > 48)
    big = bool(lamps) or sum("kind" not in c["def"] for c in comps) > 2
    paper, col_w, row_h, per_row = ("A3", 88.9, 114.3, 4) if big else ("A4", 88.9, 114.3, 2)
    x0 = 127.0 if conn else 63.5

    def place(lib_name, ref, value, pos, half_h, cx, cy, nets_by_pin, datasheet="", mpn="", virtual=False):
        if sheet:
            cx, cy = sheet.place(ref, pos, nets_by_pin)
        hide = f'(at {_f(cx)} {_f(cy)} 0) (effects (font (size 1.27 1.27)) hide)'
        fit = "no" if virtual else "yes"
        body.append("\n".join([
            f'  (symbol (lib_id {_q("card:" + lib_name)}) (at {_f(cx)} {_f(cy)} 0) (unit 1)',
            f'    (exclude_from_sim {"yes" if virtual else "no"}) (in_bom {fit}) (on_board {fit}) (dnp no)',
            f'    (uuid {_q(_uid(card, ref))})',
            f'    (property "Reference" {_q(ref)} (at {_f(cx)} {_f(cy - half_h - 1.27)} 0) {FONT})',
            f'    (property "Value" {_q(value)} (at {_f(cx)} {_f(cy + half_h + 1.27)} 0) {FONT})',
            f'    (property "Footprint" "" {hide})',
            f'    (property "Datasheet" {_q(datasheet)} {hide})',
            *([f'    (property "MPN" {_q(mpn)} {hide})'] if mpn else []),
            *[f'    (pin {_q(n)} (uuid {_q(_uid(card, ref, "pin", n))}))' for n in pos],
            f'    (instances (project {_q(card)} (path {_q("/" + root_uuid)} (reference {_q(ref)}) (unit 1))))',
            '  )']))
        if sheet:
            return
        for num, (px, py, side) in pos.items():
            net = nets_by_pin[num]
            x, y = cx + px, cy - py
            if net == NC:
                body.append(f'  (no_connect (at {_f(x)} {_f(y)}) (uuid {_q(_uid(card, ref, "nc", num))}))')
                continue
            x2 = x - STUB if side == "L" else x + STUB
            body.append(f'  (wire (pts (xy {_f(x)} {_f(y)}) (xy {_f(x2)} {_f(y)})) '
                        f'(stroke (width 0) (type default)) (uuid {_q(_uid(card, ref, "w", num))}))')
            angle, just = (180, "right") if side == "L" else (0, "left")
            body.append(f'  (label {_q(net)} (at {_f(x2)} {_f(y)} {angle}) '
                        f'(effects (font (size 1.27 1.27)) (justify {just} bottom)) '
                        f'(uuid {_q(_uid(card, ref, "l", num))}))')

    seen = set()
    conns = connectors(data)
    for index, jack in enumerate(conns):
        right = []
        for i, sig in enumerate(jack["signals"], 1):
            ptype = "power_out" if not link and index == 0 and sig in POWER_NETS.values() and sig not in seen else "passive"
            seen.add(sig)
            pname = "GND*" if str(i) in jack.get("reserve", {}) else sig
            right.append((str(i), pname, ptype))
        name = f"CONN_{len(right)}" + ("_" + jack["ref"] if index else "")
        if sheet and link == "motherboard":
            sym, pos, half_h = sheet.bus_symbol(name, jack)
        elif sheet and card == "io" and jack["ref"] == "J2":
            sym, pos, half_h = _lib_symbol(name, "J", right, [])
        else:
            sym, pos, half_h = _lib_symbol(name, "J", [], right)
        libs.append(sym)
        x, y = 50.8 + index * 68.58, 107.95 if tall else 101.6
        if link == "motherboard":
            # 版 A 上段 J1〜7、下段 J8〜13。下段最大 76 極。
            x, y = 50.8 + index % 7 * 78.74, 76.2 if index < 7 else 251.46
        elif len(right) == 76:
            y = 113.03
        place(name, jack["ref"], jack.get("value", name), pos, half_h, x, y,
              {str(i): s for i, s in enumerate(jack["signals"], 1)})

    if link == "boundary":
        inside = interface_pins(data)
        sym, pos, half_h = _lib_symbol("INTERFACE", "X", [(k, n, "passive") for k, n in inside.items()], [])
        libs.append(sym)
        place("INTERFACE", "X1", "INTERNAL (NOT FITTED)", pos, half_h, 177.8, 101.6, inside, virtual=True)

    done = set()
    ics = [c for c in comps if "kind" not in c["def"]]
    # 4 列目のラベルと多段の受動部品も A3 の枠内に収める。
    compact = len(ics) >= 4 or len(conns) > 1
    if compact:
        x0, col_w, row_h = 111.76, 83.82, 55.88
    # 3 段以上の IC と 2 段の表示器・注記を同じ紙面に置く。
    large = len(ics) > 8 or tall or len(conns) > 1
    if large:
        paper, per_row, col_w = "A2", 5, 96.52
    top_y = 45.72 if compact else 101.6
    if len(conns) > 1:
        x0 = 50.8 + len(conns) * 68.58
        per_row = max(1, int((554 - x0) / col_w) + 1)
        top_y = 101.6
    for idx, c in enumerate(ics):
        d, spec = c["def"], c["spec"]
        n = int(spec["package_pins"])
        nums = [str(i) for i in range(1, n + 1)]
        info = lambda k: (k, spec["pins"][k]["name"], KICAD_PIN_TYPE[spec["pins"][k]["dir"]])  # noqa: E731
        left = [info(k) for k in nums[: n // 2]]
        right = [info(k) for k in reversed(nums[n // 2:])]
        sym, pos, half_h = _lib_symbol(d["part"], "U", left, right)
        if d["part"] not in done:
            libs.append(sym)
            done.add(d["part"])
        cx = x0 + (idx % per_row) * col_w
        cy = top_y + (idx // per_row) * row_h
        place(d["part"], d["ref"], d.get("device", d["part"]), pos, half_h, cx, cy, d["pins"],
              d.get("datasheet") or c["spec"].get("source", {}).get("doc_id", ""), d.get("device", ""))

    # 受動部品は IC の下。LED はその下の独立した行にビット順で置く。
    y = top_y + ((len(ics) - 1) // per_row) * row_h + (38.1 if compact else 50.8)
    if tall:
        # コネクタの下端と集合抵抗の上端の間に、双方の値・参照名の余白を取る。
        y = max(y, 228.6 if len(conn["signals"]) == 76 else 218.44)
    others = [c for c in comps if "kind" in c["def"] and c["def"]["kind"] != "LED"]
    for i, c in enumerate(others + lamps):
        d, pins = c["def"], c["spec"]["pins"]
        name = f"{d['kind']}{len(pins)}" if d["kind"] in NETWORKS else d["kind"]
        prefix = {"LED": "D", "RN": "RN", "RGB": "D", "TAP": "JP", "SW": "SW", "BT": "BT"}.get(d["kind"], name[0])
        right = [(k, pins[k]["name"], "passive") for k in sorted(pins, key=int) if k != "1"]
        left = [("1", pins["1"]["name"], "passive")]
        if name == "TAP":
            left, right = left + right[1::2], right[::2]
        half_w = 5.08 if len(pins) > 2 else 2.54
        sym, pos, half_h = _lib_symbol(name, prefix, left, right, half_w)
        if name not in done:
            libs.append(sym)
            done.add(name)
        if name == "LED":
            j = i - len(others)
            if j % 8 == 0:
                y = max(y + (20.32 if tall else 30.48), 172.72) if compact else y + 30.48
            x = 50.8 + (j % 8) * (66.04 if large else 43.18)
        elif tall:
            if i and i % 11 == 0:
                y += 20.32
            x = 38.1 + (i % 11) * 50.8
        elif compact:
            if i and i % 8 == 0:
                y += 22.86
            if large:
                x = 38.1 + (i % 8) * 66.04
            else:
                x = 38.1 + (i % 8) * 48.26 if y >= 139.7 else x0 + (i % 8) * 38.1
        else:
            x = x0 + i * 38.1
        place(name, d["ref"], d.get("value", ""), pos, half_h, x, y, d["pins"])

    purpose = data.get("net_groups", data.get("nets", {}))
    if sheet:
        paper = sheet.finish()
        purpose = {}
    elif link or any(c.get("reserve") for c in conns):
        note = "REV A   " + ("PORT ONLY   " if link == "boundary" else "")
        if any(c.get("reserve") for c in conns):
            note += "GND* = GND (even 28-44). No external drive.   "
        if link:
            note += "NC = keep open. See J1.md."
        x, y_note = (25.4, 139.7) if link == "motherboard" else (86.36, 30.48) if link else (25.4, 195.58)
        body.append(f'  (text {_q(note)} (exclude_from_sim no) (at {_f(x)} {_f(y_note)} 0) '
                    f'(effects (font (size 1.5 1.5)) (justify left top)) (uuid {_q(_uid(card, "revA"))}))')
    rows = 16 if compact else max(len(purpose), 1)
    if link == "motherboard":
        rows = 12
    for start in range(0, len(purpose), rows):
        names = sorted(purpose)[start:start + rows]
        note = "Nets:\n" + "\n".join(f"{n}: {purpose[n]}" for n in names)
        uid = _uid(card, "nets", str(start)) if start else _uid(card, "nets")
        nx = 12.7 + (start // rows) * (139.7 if large else 111.76)
        ny = y + (15.24 if compact else 25.4)
        if link == "motherboard":
            nx, ny = 19.05 + (start // rows) * 187.96, 354.33
        elif link == "boundary":
            nx, ny = 88.9, 152.4 if tall else 132.08
        body.append(f'  (text {_q(note).replace(chr(10), chr(92) + "n")} (exclude_from_sim no) '
                    f'(at {_f(nx)} {_f(ny)} 0) (effects (font (face "Yu Gothic") (size 1.27 1.27)) '
                    f'(justify left top)) (uuid {_q(uid)}))')

    text = "\n".join([
        '(kicad_sch (version 20231120) (generator "gen_card") (generator_version "0.1")',
        f'  (uuid {_q(root_uuid)})', f'  (paper {_q(paper)})',
        f'  (title_block (title {_q(card)}) (rev {_q(str(data.get("status", "draft")))}) '
        '(comment 1 "Generated by scripts/gen_card.py from card.json - do not edit by hand"))',
        '  (lib_symbols', *libs, '  )', *body,
        '  (sheet_instances (path "/" (page "1")))', ')', ''])
    path = (wiring or CARDS / card) / f"{card}.kicad_sch"
    if wiring is not None:
        wiring.mkdir(parents=True, exist_ok=True)
        project = path.with_suffix(".kicad_pro")
        if not project.exists():
            project.write_text(json.dumps({"meta": {"filename": project.name, "version": 3}},
                                          indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
        (wiring / "sym-lib-table").write_text(
            '(sym_lib_table\n  (version 7)\n  (lib (name "card")(type "KiCad")'
            '(uri "${KIPRJMOD}/card.generated.kicad_sym")(options "")(descr "Generated by scripts/gen_card.py"))\n)\n',
            encoding="utf-8", newline="\n")
    path.write_text(text, encoding="utf-8", newline="\n")
    # プロジェクトが生成専用のライブラリを参照するときだけ、埋め込み定義と同期する。
    table = path.parent / "sym-lib-table"
    if table.exists() and "${KIPRJMOD}/card.generated.kicad_sym" in table.read_text(encoding="utf-8"):
        lib = "\n".join(libs).replace('(symbol "card:', '(symbol "')
        (path.parent / "card.generated.kicad_sym").write_text(
            f'(kicad_symbol_lib (version 20231120) (generator "gen_card") (generator_version "0.1")\n{lib}\n)\n',
            encoding="utf-8", newline="\n")
    return path


# --- kicad-cli --------------------------------------------------------
def find_cli() -> str | None:
    for c in (os.environ.get("KICAD_CLI"), shutil.which("kicad-cli"), DEFAULT_CLI):
        if c and Path(c).is_file():
            return c
    return None


def export_svg(cli: str, sch: Path) -> None:
    out = sch.parent / "svg"
    out.mkdir(exist_ok=True)
    subprocess.run([cli, "sch", "export", "svg", "--exclude-drawing-sheet", "--no-background-color",
                    "--output", str(out), str(sch)], check=True, stdout=subprocess.DEVNULL)


def run_erc(cli: str, sch: Path) -> int:
    tmp = ROOT / ".temp" / "erc"
    tmp.mkdir(parents=True, exist_ok=True)
    rpt = tmp / f"{sch.stem}.json"
    subprocess.run([cli, "sch", "erc", "--severity-all", "--format", "json", "--output", str(rpt), str(sch)],
                   check=True, stdout=subprocess.DEVNULL)
    report = json.loads(rpt.read_text(encoding="utf-8"))
    # 従来の埋め込み専用カードに限り、ライブラリ表が無い通知を除く。
    embedded_only = not (sch.parent / "sym-lib-table").exists()
    items = [v for sheet in report.get("sheets", []) for v in sheet.get("violations", [])
             if not (embedded_only and v.get("type") == "lib_symbol_issues")]
    for v in items:
        print(f"    ERC {v.get('severity')}: {v.get('type')} - {v.get('description')}")
    return len(items)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cards", nargs="*")
    ap.add_argument("--all", action="store_true", help="hw/cards/ 以下のすべて")
    ap.add_argument("--wired", action="store_true", help="配線図の別冊だけを hw/wiring/ に生成する")
    ap.add_argument("--svg", action="store_true", help="kicad-cli で SVG を書き出す")
    ap.add_argument("--erc", action="store_true", help="kicad-cli で ERC を実行する")
    args = ap.parse_args()
    names = sorted(p.parent.name for p in CARDS.glob("*/card.json")) if args.all else args.cards
    if not names:
        ap.error("カード名か --all を指定する")
    cli = find_cli() if (args.svg or args.erc) else None
    if (args.svg or args.erc) and not cli:
        print("kicad-cli が見つからない（KICAD_CLI を設定する）", file=sys.stderr)
        return 2
    failed = 0
    for card in names:
        try:
            data = load_card(card)
            comps, nets, warnings = check_card(data)
        except CardError as e:
            print(f"[skip] {card}: {e}")
            failed += 1
            continue
        if args.wired:
            sch = write_schematic(card, data, comps, wiring=ROOT / "hw" / "wiring" / card)
        else:
            write_wiring(card, data, comps, nets, warnings)
            sch = write_schematic(card, data, comps)
        n_ic = sum("kind" not in c["def"] for c in comps)
        print(f"[ok]   {card}: IC {n_ic} 個 / 受動部品 {len(comps) - n_ic} 個 / ネット {len(nets)} 本 / 警告 {len(warnings)} 件")
        if args.svg:
            export_svg(cli, sch)
        if args.erc:
            n = run_erc(cli, sch)
            print(f"    ERC 違反 {n} 件")
            failed += 1 if n else 0
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
