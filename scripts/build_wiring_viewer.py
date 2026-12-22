"""KiCad 10 の別冊 SVG に信号選択を付けたローカル HTML を組む。"""
import json
import re
from collections import defaultdict
from pathlib import Path

from . import gen_card as g


def circuit(sch):
    """gen_card の直線端点だけで連結する。点のない交差や同名の離れたラベルは別経路。"""
    graph = defaultdict(set)
    labels = {}
    for line in sch.splitlines():
        if line.startswith('  (label '):
            net, x, y = re.match(r'  \(label "([^"]+)" \(at ([\d.]+) ([\d.]+) ', line).groups()
            labels[float(x), float(y)] = net
        if line.startswith('  (wire '):
            x, y, u, v = map(float, re.findall(r'[\d.]+', line.split('(stroke')[0]))
            graph[x, y].add((u, v))
            graph[u, v].add((x, y))
    if labels.keys() - graph.keys():
        raise ValueError("配線から外れたラベル")
    visited, segments, groups = set(), {}, defaultdict(list)
    for start in graph:
        if start in visited:
            continue
        nodes, todo = set(), [start]
        while todo:
            p = todo.pop()
            nodes.add(p)
            todo.extend(graph[p] - nodes)
        names = {labels[p] for p in nodes if p in labels}
        if len(names) != 1:
            raise ValueError(f"端点 {start} の信号が一意でない {names}")
        net = names.pop()
        visited.update(nodes)
        groups[net].append(nodes)
        for p in nodes:
            for other in graph[p]:
                segments[tuple(sorted((p, other)))] = net
    return segments, groups


def pin_points(sch, nets, groups):
    """gen_card の回転なしの配置とライブラリから端子座標を読み、実線との一致を確認。"""
    library, points = {}, {}
    for block in sch.split('    (symbol "card:')[1:]:
        symbol = block.split('"', 1)[0]
        library[symbol] = re.findall(r'\(pin \w+ line \(at ([-\d.]+) ([-\d.]+) .*?\(number "(\d+)"', block)
    for block in sch.split('  (symbol (lib_id "card:')[1:]:
        symbol, x, y = re.match(r'([^"]+)"\) \(at ([\d.]+) ([\d.]+) 0\)', block).groups()
        ref = re.search(r'\(property "Reference" "([^"]+)"', block)[1]
        for dx, dy, num in library[symbol]:
            points[f"{ref}.{num}"] = round(float(x)+float(dx), 4), round(float(y)-float(dy), 4)
    connected = {}
    for net, pins in nets.items():
        for pin, _, _ in pins:
            p = points[pin]
            if not any(p in group for group in groups[net]):
                raise ValueError(f"{pin} が {net} の線上にない")
            connected[pin] = p
    nc = {(float(x), float(y)) for x, y in re.findall(r'\(no_connect \(at ([\d.]+) ([\d.]+)\)', sch)}
    if {points[k] for k in points.keys() - connected.keys()} != nc:
        raise ValueError("未接続端子と × 印が不一致")
    return connected


def mark_svg(src, segments):
    """既存の線にだけ識別子を付ける。記号や文字のパスは変更しない。"""
    svg = src[src.index("<svg"):]
    if re.search(r"<(?:script|foreignObject|image)\b|\son\w+\s*=|(?:xlink:)?href=", svg, re.I):
        raise ValueError("想定外の SVG 要素")
    remaining = segments.copy()

    def tag(m):
        x, y, u, v = map(float, m.groups())
        key = tuple(sorted(((x, y), (u, v))))
        net = remaining.pop(key, None)
        if net is None:
            return m[0]
        if not re.fullmatch(r"[a-zA-Z0-9_]+", net):
            raise ValueError(net)
        return f'<path data-net="{net}"' + m[0][5:]

    svg = re.sub(r'<path d="M([\d.]+) ([\d.]+)\s+L([\d.]+) ([\d.]+)\s*"\s*/>', tag, svg)
    if remaining:
        raise ValueError(f"SVG の線と KiCad が不一致 {len(remaining)} 本")
    return svg


def book():
    chapters = json.loads((g.ROOT / "docs/handouts/7400sCCP8_wiring.json").read_text(encoding="utf-8"))
    pages = {}
    for ch in chapters["chapters"] + chapters.get("review_chapters", []):
        svg = g.ROOT / ch["schematic"]
        card = svg.stem
        data = g.load_card(card)
        parts, _, warnings = g.check_card(data)
        if warnings:
            raise ValueError(warnings)
        nets, jacks = defaultdict(list), {}
        for part in parts:
            d = part["def"]
            for k, n in d["pins"].items():
                if n != g.NC:
                    nets[n].append([d["ref"]+"."+k, part["spec"]["pins"][k]["name"], d.get("device", d.get("value"))])
        for jack in g.connectors(data):
            jacks[jack["ref"]] = jack["signals"]
            for i, net in enumerate(jack["signals"], 1):
                if net != g.NC:
                    nets[net].append([f'{jack["ref"]}.{i}', "", jack.get("mate", "接続口")])
        if data.get("interconnect") == "boundary":
            for k, net in g.interface_pins(data).items():
                nets[net].append(["X1."+k, "", "仮想端子"])
        sch = svg.parents[1] / f"{card}.kicad_sch"
        text = sch.read_text(encoding="utf-8")
        segments, groups = circuit(text)
        if groups.keys() != nets.keys() or ch["example"] not in nets:
            raise ValueError(f"{card} のネット名・参照例を要確認")
        pages[card] = dict(title=ch["title"], number=ch["num"], note=ch["note"], example=ch["example"],
                           svg=mark_svg(svg.read_text(encoding="utf-8"), segments),
                           pins=nets, points=pin_points(text, nets, groups), jacks=jacks, links=defaultdict(list))
    # カード内の同名線を別カードへ暗黙に延長しない。実際に向かい合う端子だけで結ぶ。
    pairs = [("main", j["ref"], {"loader": "loader_port", "panel": "panel_port"}.get(j["mate"], j["mate"]))
             for j in g.connectors(g.load_card("main"))] + [("io", "J3", "reg8_574")]
    for a, jack, b in pairs:
        for i, (n, m) in enumerate(zip(pages[a]["jacks"][jack], pages[b]["jacks"]["J1"], strict=True), 1):
            if a == "main" and n != m:
                raise ValueError(f"{jack}.{i} の信号不一致")
            if n == g.NC or m == g.NC:
                continue
            for x, y, u, v, port in ((a, b, n, m, "J1"), (b, a, m, n, jack)):
                group = pages[x]["links"][u]
                if not any(dest[0] == y and dest[1] == v for dest in group):
                    group.append([y, v, f"{port}.{i}"])
    return pages


def register_view(pages):
    """同じ信号を io の J3 と reg8_574 の J1 の両側で強調する。"""
    template = Path(__file__).with_name("register_wiring.html").read_text(encoding="utf-8")
    pair = {name: {key: pages[name][key] for key in ("svg", "links", "pins", "jacks")}
            for name in ("io", "reg8_574")}
    return template.replace("/*SHEETS*/", json.dumps(pair, ensure_ascii=False).replace("<", "\\u003c"))


def main():
    pages = book()
    html = Path(__file__).with_name("wiring_viewer.html").read_text(encoding="utf-8")
    target = g.ROOT / ".private/docs-PDF/7400sCCP8_wiring.html"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(html.replace("/*SHEETS*/", json.dumps(pages, ensure_ascii=False).replace("<", "\\u003c")),
                      encoding="utf-8")
    print(target)
    register = target.with_name("reg8_574_DR.html")
    register.write_text(register_view(pages), encoding="utf-8")
    print(register)


if __name__ == "__main__":
    main()
