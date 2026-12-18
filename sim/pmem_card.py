"""pmem の端子モデル。入力は整定したレベル。遅延の大小と電圧は別に照合する。"""
from scripts.gen_card import check_card, load_card


class ProgramCard:
    """一呼出しは安定したモードと書込要求の一区間。未初期化 SRAM の代わりに試験値 0 を使う。"""

    def __init__(self):
        parts, _, warnings = check_card(load_card("pmem"))
        if warnings:
            raise ValueError(warnings)
        self.pin = {p["def"]["ref"]: p["def"]["pins"] for p in parts}
        expected = ("74x157", "74x157", "74x244", "74x244", "74x541", "74x240", "74x240",
                    "6264", "6264", "MAX691A", "74x132", "74x32", "74x74", "74x11")
        types = {p["def"]["ref"]: p["def"].get("part") for p in parts}
        if any(types[f"U{i}"] != part for i, part in enumerate(expected, 1)):
            raise ValueError("pmem のピンモデルと IC の組合せが異なる")
        self.words = [0] * 256
        self.armed = self.last_clk = 0

    def cycle(self, pc=0, la=0, run=0, t0_n=0, loe_n=1, pwe_n=1, data=0,
              ce2=1, power_good=1, rst_n=1):
        """ce2 は監視 IC の復帰待ち後の RESET_n。power_good は早期警報 PFO の端子値。"""
        n = dict(GND=0, VCC=1, RUN=run, T0_n=t0_n, LOE_n=loe_n, PWE_n=pwe_n, RST_n=rst_n)
        for name, value in (("PC", pc), ("LA", la)):
            for i in range(8):
                n[f"{name}{i}"] = value >> i & 1

        def read(u, pin):
            return n[self.pin[u][str(pin)]]

        def drive(u, pin, value):
            n[self.pin[u][str(pin)]] = value

        def gate(u, y, *inputs):
            values = [read(u, pin) for pin in inputs]
            if u == "U12":
                value = any(values)
            else:
                value = not all(values) if u == "U11" else all(values)
            drive(u, y, int(value))

        def number(name, width):
            return sum(n[f"{name}{i}"] << i for i in range(width))

        for u in ("U1", "U2"):
            for a, b, y in ((2, 3, 4), (5, 6, 7), (11, 10, 9), (14, 13, 12)):
                drive(u, y, 0 if read(u, 15) else read(u, b if read(u, 1) else a))
        drive("U10", 15, ce2)
        # RESET は RESET_n の反転。接点開放時、R11 と D26 を通して clk に伝える。
        drive("U10", 16, 1 - ce2)
        drive("D26", 1, read("D26", 2))
        drive("U10", 10, power_good)
        drive("U10", 12, read("U10", 13) | (1 - ce2))
        gate("U14", 12, 1, 2, 13)
        gate("U14", 6, 3, 4, 5)
        clk = read("U13", 3)
        if not read("U13", 1):
            self.armed = 0
        elif not read("U13", 4):
            self.armed = 1
        elif clk and not self.last_clk:
            self.armed = read("U13", 2)
        self.last_clk = clk
        drive("U13", 5, self.armed)
        gate("U12", 3, 1, 2)
        gate("U12", 8, 9, 10)
        gate("U11", 3, 1, 2)
        gate("U14", 8, 9, 10, 11)
        gate("U11", 11, 12, 13)

        # 両方の RC はまず未解放とし、相手が解放されてから許可を伝える。
        for r in ("R6", "R7"):
            drive(r, 2, 0)
        for _ in range(3):
            gate("U11", 6, 4, 5)
            gate("U11", 8, 9, 10)
            if not n["OE_n"] and not n["LBUF_n"]:
                raise ValueError("PD の駆動競合")
            for r in ("R6", "R7"):
                drive(r, 2, read(r, 1))
        for y, a, b in ((6, 4, 5), (11, 12, 13)):
            gate("U12", y, a, b)

        n["pa"] = number("PA", 8)
        n["loader_drive"] = not n["LBUF_n"]
        n["ram_drive"] = False
        for i in range(16):
            n[f"PD{i}"] = data >> i & 1 if n["loader_drive"] else 1
        for u, offset in (("U8", 0), ("U9", 8)):
            addr = sum(read(u, 10-i) << i for i in range(8))
            if read(u, 20) or not read(u, 26):
                continue
            dq = (11, 12, 13, 15, 16, 17, 18, 19)
            if not read(u, 27):
                if not n["loader_drive"] or not read(u, 22):
                    raise ValueError("書込中の PD が未確定")
                byte = sum(read(u, pin) << i for i, pin in enumerate(dq))
                self.words[addr] = self.words[addr] & ~(255 << offset) | byte << offset
            elif not read(u, 22):
                if n["loader_drive"]:
                    raise ValueError("SRAM とローダが同時に駆動")
                n["ram_drive"] = True
                for i, pin in enumerate(dq):
                    drive(u, pin, self.words[addr] >> (offset+i) & 1)
        for u in ("U3", "U4", "U5", "U6", "U7"):
            if read(u, 1) or read(u, 19):
                raise ValueError(f"{u} の出力が無効")
            for pin in (range(2, 10) if u == "U5" else (2, 4, 6, 8, 11, 13, 15, 17)):
                drive(u, 20-pin, read(u, pin) ^ int(u in ("U6", "U7")))
        n["ir"] = number("IR", 16)
        n["address_led"] = sum(read(f"D{i+1}", 2) << i for i in range(8))
        n["word_led"] = sum((1-read(f"D{i+9}", 1)) << i for i in range(16))
        return n
