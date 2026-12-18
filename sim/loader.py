"""ローダ機能案。整定した操作と制御の順序を検査する。端子モデルではない。"""


class Scanner:
    """一つのキーを押して離す。stable は押下または解放の整形完了を表す。"""

    def __init__(self):
        self.row = self.col = 0
        self.held = False

    def sample(self, *, hit, stable):
        code = 4 * self.row + self.col
        if stable and not hit:
            self.held = False
            self.row, self.col = divmod((code + 1) % 16, 4)
        elif stable and not self.held:
            self.held = True
            return code
        return None


class Loader:
    """ローダ制御。LA と LD の初期値は試験用。"""

    def __init__(self):
        self.la = self.ld = 0
        self.state = "LOCK"
        self.previous = None

    def tick(self, *, key=None, write=False, want_run=False, run=False,
             panel_ok=True, lbuf_n=1):
        """整形済みのキーと直前区間の応答から次の区間の出力を返す。"""
        if key not in (None, "AS", "RI", "RD", "WI", "MULTI") and key not in range(16):
            raise ValueError("16 進キーまたは機能キーを指定する")
        prev = self.previous
        self.previous = None if key is None else "MULTI"
        if run or not panel_ok:
            self.state = "LOCK"
        elif self.state in ("LOCK", "RETURN"):
            if not write and key is None and lbuf_n:
                self.state = "READ"
        elif self.state == "READ" and write and not want_run:
            self.state = "SELECT"
        elif self.state == "SELECT":
            if not write:
                self.state = "RETURN"
            elif not lbuf_n:
                self.state = "WRITE"
        elif self.state in ("WRITE", "PULSE", "HOLD") and lbuf_n:
            self.state = "LOCK"
        elif self.state == "PULSE":
            if key != "WI":
                self.state = "HOLD"
        elif self.state == "HOLD":
            # HOLD に入ったときの全キー解放だけが送りの根拠。競合時は同じ語を読む。
            if prev is None:
                self.la = (self.la + 1) & 255
            self.state = "WRITE" if prev is None and write else "RETURN"
        elif self.state == "WRITE" and not write:
            self.state = "RETURN"
        elif not want_run:
            if key is None:
                if prev in ("RI", "RD"):
                    self.la = (self.la + (1 if prev == "RI" else -1)) & 255
            elif prev is None:
                self.previous = key
                if key == "WI" and self.state == "WRITE":
                    self.state = "PULSE"
                elif key == "AS":
                    self.la = self.ld & 255
                elif key in range(16):
                    self.ld = ((self.ld << 4) | key) & 65535
            elif key == prev:
                self.previous = prev
        drive = self.state in ("SELECT", "WRITE", "PULSE", "HOLD")
        resume = self.state == "READ" and not write and key is None and lbuf_n
        return dict(la=self.la, data=self.ld, loe_n=int(not drive),
                    pwe_n=int(self.state != "PULSE"),
                    run_sw=int(want_run and (run or resume)))
