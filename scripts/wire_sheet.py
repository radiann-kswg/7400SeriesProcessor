"""別冊用 KiCad 配線。位置だけを指定し、接続は gen_card が展開した端子から得る。"""
from collections import defaultdict
from heapq import heappop, heappush
from itertools import count
from math import ceil
import re

PITCH = 2.54
POWER = {"VCC", "GND"}
# x は部品中心、y は一番上のピン。100 mil 単位。
# 後から部品が増えたときは欄外への自動配置を避け、必ず再点検する。
LAYOUT = {
    "pc": ("A3", (17, 23), [(86, 20), (86, 45), (47, 24)], {}),
    "acc": ("A3", (15, 25), [(47, 27), (80, 27)], {"RN1": (143, 26)}),
    "alu8": ("A3", (15, 16), [(52, 18), (52, 46), (101, 27)], {"R1": (133, 27)}),
    "mul": ("A3", (16, 20), [(57, 18), (57, 43)], {"RN1": (105, 31)}),
    "ram": ("A3", (14, 23), [(53, 17), (53, 46), (113, 31)], {"RN1": (82, 31)}),
    "bsel": ("A2", (16, 30), [(58, 24), (58, 59), (109, 41)], {"RN1": (186, 42)}),
    "rsel": ("A2", (16, 32), [(59, 26), (59, 69), (100, 43), (142, 44)],
             {"RN1": (99, 19), "RN2": (214, 43), "RN3": (153, 81)}),
    "nixie_141": ("A4", (16, 24), [(51, 24)], {"J2": (88, 22)}),
    "reg8_574": ("A4", (15, 19), [(64, 24)], {}),
    "clk": ("A2", (15, 48),
            [(54, 21), (86, 21), (77, 64), (123, 53), (122, 85),
             (163, 69), (198, 69), (85, 100)],
            {"SW1": (43, 42), "JP1": (121, 22), "D1": (155, 114),
             "C11": (64, 43), "C12": (64, 50), "C13": (30, 84),
             "C14": (30, 113), "C15": (17, 34)}),
    "ctrl": ("A1", (16, 53),
             [(59, 44), (63, 113), (111, 114), (161, 117), (112, 26), (158, 45),
              (111, 70), (110, 47), (204, 66), (158, 85), (244, 43),
              (244, 122), (203, 117)],
             {"RN1": (258, 90), "RN2": (307, 125), "RN3": (263, 162),
              "R1": (73, 148), "R2": (95, 148), "R3": (117, 148), "R4": (229, 157)}),
    "pmem": ("A1", (15, 37),
             [(61, 25), (61, 60), (189, 31), (189, 79), (99, 24), (233, 28),
              (233, 82), (142, 30), (142, 79), (105, 146), (188, 154),
              (229, 145), (237, 178), (146, 153)],
             {"RN1": (108, 110), "RN2": (309, 38), "RN3": (309, 89),
              "RN4": (164, 16), "RN5": (163, 111), "BT1": (25, 173),
              "D25": (65, 173), "D26": (69, 150), "C8": (137, 16),
              "C9": (133, 105), "C16": (107, 171), "C17": (279, 156), "C18": (279, 175)}),
    "io": ("A2", (14, 30), [(85, 31), (85, 62), (126, 31)],
           {"J2": (44, 30), "J3": (133, 73), "J4": (133, 103), "RN1": (206, 24),
            "RN2": (90, 100), "RN3": (76, 15), "R9": (86, 78), "SW9": (85, 86)}),
    "panel_port": ("A4", (19, 22), [], {"X1": (75, 24)}),
    "loader_port": ("A3", (25, 16), [], {"X1": (109, 32)}),
    "main": ("A1", (0, 0), [], {}),
}
# 外形の上限ではなく、配線に使える範囲。
LIMIT = {"A4": (107, 62), "A3": (155, 91), "A2": (224, 139), "A1": (322, 207)}


def positions(card, comps):
    paper, j1, chips, extra = LAYOUT[card]
    layout = {"J1": j1, **extra}
    layout.update((f"U{i}", pair) for i, pair in enumerate(chips, 1))

    def strip(prefix, n, x, y, dx=0, dy=5, start=1):
        for i in range(n):
            layout[f"{prefix}{start+i}"] = (x + i * dx, y + i * dy)

    if card in ("acc", "bsel", "rsel"):
        x, y = {"acc": (114, 16), "bsel": (150, 27), "rsel": (181, 29)}[card]
        strip("D", 8, x, y)
    if card == "clk":
        coords = [(21, 18), (21, 26), (37, 12), (37, 30), (150, 20), (107, 42),
                  (103, 55), (63, 91), (30, 74), (30, 94), (30, 104), (30, 123),
                  (55, 111), (167, 41), (119, 113), (119, 121), (91, 118), (91, 126), (54, 80)]
        layout.update((f"R{i}", p) for i, p in enumerate(coords, 1))
    if card == "ctrl":
        strip("D", 8, 287, 28)
        strip("D", 5, 287, 114, start=9)
    if card == "pmem":
        strip("D", 8, 73, 91)
        strip("D", 8, 273, 19, start=9)
        strip("D", 8, 273, 72, start=17)
        coords = [(36, 134), (36, 143), (111, 126), (212, 123), (245, 123),
                  (279, 146), (279, 166), (161, 130), (146, 61), (44, 164), (69, 139)]
        layout.update((f"R{i}", p) for i, p in enumerate(coords, 1))
    if card == "io":
        strip("SW", 8, 170, 18)
        strip("R", 8, 198, 76)
        strip("D", 8, 166, 76)
    caps = [p["def"]["ref"] for p in comps if p["def"].get("kind") in ("C", "CP")
            and p["def"]["ref"] not in layout]
    _, h = LIMIT[paper]
    h = {"pc": 61, "acc": 55, "alu8": 61, "ram": 63, "mul": 56, "bsel": 88,
         "rsel": 100, "io": 116, "ctrl": 174, "pmem": 192}.get(card, h)
    for i, ref in enumerate(caps):
        layout[ref] = (16 + (i % 15) * 20, h + 8 + 6 * (i // 15))
    return paper, layout


def mm(z):
    return f"{z * PITCH:.4f}".rstrip("0").rstrip(".")


def distance(a, b):
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


class Tracks:
    """50 mil 格子の直交配線。異ネットとは辺の途中で直交だけを許す。"""

    def __init__(self, width, height):
        self.width, self.height = 2*width, 2*height
        self.exits = {}
        self.obstacles = set()
        self.straight = {}  # 点 → 通過線の向き。折れ・接続点・交差点は立入禁止。
        self.traces = defaultdict(lambda: defaultdict(set))

    def path(self, start, targets):
        # 目標は相手のピンだけでなく、先に配線した同一ネット上の分岐可能点も含む。
        x, y = start
        west, east = min(p[0] for p in targets), max(p[0] for p in targets)
        top, bottom = min(p[1] for p in targets), max(p[1] for p in targets)
        q = [(0, 0, x, y, 0)]
        cost, prev = {(x, y, 0): 0}, {}
        while q:
            _, d, x, y, axis = heappop(q)
            key = x, y, axis
            if d != cost[key]:
                continue
            if (x, y) in targets:
                result = [key[:2]]
                while key in prev:
                    key = prev[key]
                    result.append(key[:2])
                return result
            across = self.straight.get((x, y))
            for dx, dy, direction in ((1, 0, 1), (-1, 0, 1), (0, 1, 2), (0, -1, 2)):
                if across and axis != direction:
                    continue
                u, v = x + dx, y + dy
                if not (10 <= u <= self.width and 20 <= v <= self.height):
                    continue
                p = u, v
                if p in self.obstacles and p not in targets:
                    continue
                crossing = self.straight.get(p)
                if crossing == direction or (p in self.exits and self.exits[p] != start and self.exits[p] not in targets):
                    continue
                value = d + 1 + (9 if axis and axis != direction else 0) + (23 if crossing else 0)
                state = u, v, direction
                if value >= cost.get(state, 10**8):
                    continue
                cost[state], prev[state] = value, key
                h = max(west-u, 0, u-east) + max(top-v, 0, v-bottom)
                heappush(q, (value+1.4*h, value, u, v, direction))
        return []

    def join(self, net, path):
        graph = self.traces[net]
        for a, b in zip(path, path[1:]):
            graph[a].add(b)
            graph[b].add(a)

    def connect(self, net, points):
        tree = {points[0]}
        pending = set(points[1:])
        while pending:
            p = min(sorted(pending), key=lambda a: min(distance(a, b) for b in tree))
            pending.remove(p)
            route = self.path(p, tree)
            if not route:
                raise ValueError(f"{net}: no route to {p}")
            self.join(net, route)
            for node in route:
                self.obstacles.add(node)
                if self.straight.pop(node, None) is None:
                    tree.add(node)
        for node in tree.difference(points):
            adj = self.traces[net][node]
            if len(adj) == 2:
                a, b = adj
                if a[0] == b[0] or a[1] == b[1]:
                    self.obstacles.discard(node)
                    self.straight[node] = 1 if a[1] == b[1] else 2

    def segments(self):
        for net, graph in self.traces.items():
            ends = {p for p, adj in graph.items() if len(adj) != 2 or
                    (len({x for x, y in adj}) > 1 and len({y for x, y in adj}) > 1)}
            for p in sorted(ends):
                for n in sorted(graph[p]):
                    last = p
                    while n not in ends:
                        last, n = n, next(iter(graph[n] - {last}))
                    if p < n:
                        yield net, p, n



class WireSheet:
    def __init__(self, card, data, comps, body, uid, quote):
        self.card, self.data, self.body = card, data, body
        self.uid, self.quote, self.ids = uid, quote, count()
        self.paper, self.layout = positions(card, comps)
        self.paths = Tracks(*LIMIT[self.paper])
        self.pads = defaultdict(list)
        self.labels = []
        if card == "main":
            self.backplane([data["connector"], *data["extra_connectors"]])

    def tag(self):
        return f'(uuid "{self.uid(self.card, "wired", str(next(self.ids)))}")'

    def text(self, x, y, value, size=1.6):
        self.body.append(f'  (text {self.quote(value)} (exclude_from_sim no) (at {mm(x)} {mm(y)} 0) '
                         f'(effects (font (size {size} {size}))) {self.tag()})')

    def label(self, p, net, side=1):
        x, y = p
        angle, just = (0, "left") if side == 1 else (180, "right")
        self.body.append(f'  (label {self.quote(net)} (at {mm(x)} {mm(y)} {angle}) '
                         f'(effects (font (size 1.2 1.2)) (justify {just} bottom)) {self.tag()})')

    def wire(self, a, b):
        self.body.append(f'  (wire (pts (xy {mm(a[0])} {mm(a[1])}) (xy {mm(b[0])} {mm(b[1])})) '
                         f'(stroke (width 0.18) (type default)) {self.tag()})')

    def dot(self, p):
        self.body.append(f'  (junction (at {mm(p[0])} {mm(p[1])}) (diameter 1.016) '
                         f'(color 0 0 0 0) {self.tag()})')

    def nc(self, p):
        self.body.append(f'  (no_connect (at {mm(p[0])} {mm(p[1])}) {self.tag()})')

    def place(self, ref, pins, nets):
        if self.card == "main":
            return self.origins[ref]
        x, top = self.layout[ref]
        y = top + max(p[1] for p in pins.values()) / PITCH
        width = round(max(abs(pin[0]) for pin in pins.values()) / PITCH)
        bottom = round(y - min(p[1] for p in pins.values()) / PITCH)
        # 端子名・参照名・値の領域に通過線を引かない。
        rect = {(i, j) for i in range(2*(x-width), 2*(x+width)+1) for j in range(2*top-4, 2*bottom+5)}
        if rect & self.paths.obstacles:
            raise ValueError(f"{self.card}: {ref} overlaps at {min(rect & self.paths.obstacles)}")
        self.paths.obstacles.update(rect)
        for number, (px, py, side) in pins.items():
            net = nets[number]
            u, v = round(x + px/PITCH), round(y - py/PITCH)
            if net == "NC":
                self.nc((u, v))
                continue
            sign = -1 if side == "L" else 1
            length = max(3, ceil(len(net)*0.58) + 1)
            end = 2*(u + sign*length), 2*v
            route = [(2*u + sign*j, 2*v) for j in range(2*length+1)]
            self.labels.append(((u, v), end, net, sign))
            if self.paths.obstacles.intersection(route[1:]):
                raise ValueError(f"{self.card}: {ref}.{number} {net} blocked at {end}")
            self.paths.obstacles.update(route)
            self.paths.join(net, route)
            if net not in POWER:
                self.pads[net].append((ref, end))
                self.paths.exits[end[0]+sign, end[1]] = end
        return x*PITCH, y*PITCH

    def backplane(self, jacks):
        # 分散した J ピンの同じ行だけを結ぶ。各端子は一度だけ置く。
        self.origins, self.bus = {}, defaultdict(dict)
        rows = defaultdict(list)
        for col, jack in enumerate(jacks):
            ref = jack["ref"]
            self.origins[ref] = ((20 + col*10)*PITCH, 12*PITCH)
            self.text(173 + col*10, 11, ref)
            self.text(173 + col*10, 13, jack["mate"], 1.27)
            for num, net in enumerate(jack["signals"], 1):
                rows[net].append((col, ref, str(num)))
        nc = rows.pop("NC", [])
        groups = []
        for net in sorted(rows, key=lambda n: (n in POWER, re.sub(r"\d+", "", n),
                                                int(re.search(r"\d+", n)[0]) if re.search(r"\d+", n) else -1, n)):
            lanes = defaultdict(list)
            for col, ref, pin in rows[net]:
                lanes[col].append((col, ref, pin))
            for i in range(max(map(len, lanes.values()))):
                groups.append((net, [pins[i] for pins in lanes.values() if i < len(pins)]))
        groups.append(("NC", nc))
        for k, (net, entries) in enumerate(groups):
            bank, row = divmod(k, 82)
            x0, y = 20 + 153*bank, 17 + 2*row
            xs = []
            for col, ref, pin in entries:
                x = x0 + 10*col
                self.bus[ref][pin] = (x, y)
                self.text(x+2.1, y-0.54, f"{ref}.{pin}", 1.4)
                if net == "NC":
                    self.nc((x, y))
                else:
                    xs.append(x)
            if xs:
                self.label((x0-9, y), net)
                for left, right in zip([x0-9, *xs], xs):
                    self.wire((left, y), (right, y))
                    self.dot((right, y))
            else:
                self.text(x0-6, y, "NC")
        if len(groups) > 164:
            raise ValueError("本体の信号が紙面の上限を超過")

    def bus_symbol(self, name, jack):
        ref = jack["ref"]
        cx, cy = self.origins[ref]
        pins = {n: (x*PITCH - cx, cy - y*PITCH, "L") for n, (x, y) in self.bus[ref].items()}
        symbols = [f'    (symbol "card:{name}" (pin_numbers hide) (pin_names hide) '
                   f'(exclude_from_sim no) (in_bom yes) (on_board yes)',
                   '      (property "Reference" "J" (at 0 2.54 0) (effects (font (size 1.27 1.27))))',
                   f'      (property "Value" "{name}" (at 0 -2.54 0) (effects (font (size 1.27 1.27))))',
                   f'      (symbol "{name}_1_1"']
        for n, (px, py, _) in pins.items():
            symbols.append(f'        (pin passive line (at {px:.4f} {py:.4f} 0) (length 0) '
                           f'(name "~" (effects (font (size 1.27 1.27)))) (number "{n}" (effects (font (size 1.27 1.27)))))')
        return "\n".join(symbols + ["      ))"]), pins, PITCH/2

    def finish(self):
        width, _ = LIMIT[self.paper]
        self.text(24, 6, f"7400sCCP8   /   {self.card.upper()}", 2.1)
        note = "DIP TOP VIEW    /    DOT = JOIN    /    CROSSING WITHOUT DOT = NO JOIN"
        if self.card == "main":
            note = "J1 - J13    /    DOT + NUMBER = CONNECTOR PIN    /    READ EACH BANK ACROSS    /    NC = OPEN"
        elif self.card.endswith("_port"):
            note = "J1 TO X1    /    X1 = LOGICAL PORT ONLY"
        self.text((width+38)/2, 6, note, 1.23)
        if self.card in {"main", "io", "loader_port"}:
            self.text(width-25, 6, "REV A    /    GND* = GND", 1.35)
        jobs = []
        for net, pads in self.pads.items():
            # 密なカードでは外部接続だけはラベル。IC 間は同名線を省略しない。
            if self.card in ("ctrl", "pmem", "clk", "io"):
                if self.card == "io":
                    pair = [p for ref, p in pads if ref in ("J1", "J2")]
                    if len(pair) == 2:
                        jobs.append((-1, 0, net, pair))
                pads = [(r, p) for r, p in pads if r not in ("J1", "J2")]
            if len(pads) > 1:
                pads.sort(key=lambda a: (not a[0].startswith("U"), a[0], a[1]))
                points = [p for r, p in pads]
                priority = 0 if sum(r.startswith("U") for r, p in pads) > 1 else 1
                jobs.append((priority, max(distance(points[0], p) for p in points), net, points))
        for _, _, net, points in sorted(jobs):
            self.paths.connect(net, points)
        for pin, end, net, sign in self.labels:
            if len(self.paths.traces[net][end]) == 1:
                self.label((end[0]/2, end[1]/2), net, -sign)
            else:
                self.label(pin, net, sign)
        for graph in self.paths.traces.values():
            for p, neighbors in graph.items():
                if len(neighbors) > 2:
                    self.dot((p[0]/2, p[1]/2))
        for _, a, b in self.paths.segments():
            self.wire((a[0]/2, a[1]/2), (b[0]/2, b[1]/2))
        return self.paper
