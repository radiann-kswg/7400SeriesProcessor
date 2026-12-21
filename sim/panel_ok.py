"""PANEL_OK 審査案。整定後のゲートと解除同期。RC 過渡・電源域外は含めない。"""

from sim.loader import Loader


def nand(a, b=1):
    return int(not (a and b))


def transmit(ready, arm, t0_n):
    inhibit = nand(ready, arm)  # 既存の pmem U11.11
    return nand(nand(nand(inhibit), nand(t0_n)))


def receive(line, run):
    """None は断線後に受端のプルダウンで L まで放電した状態。"""
    clean = nand(nand(0 if line is None else line))
    return nand(nand(clean, nand(run)))


class Permit:
    def __init__(self):
        self.first = self.second = 0

    def clear_if_lost(self, line, run):
        if not receive(line, run):
            self.first = self.second = 0
        return self.second

    def falling(self, line, run):
        """パネル時計の下降。許可が連続したときだけ次の正縁で状態更新可。"""
        if receive(line, run):
            self.first, self.second = 1, self.first
        return self.clear_if_lost(line, run)


class RecheckedLoader(Loader):
    """審査専用。新規 WI と PWE_n の間に、駆動を保ったまま 1 区間置く。"""

    def tick(self, *, key=None, write=False, want_run=False, run=False,
             panel_ok=True, lbuf_n=1):
        before = self.state
        if before == "CHECK":
            # LBUF_n の異常も LOCK。未書込の取消しは HOLD・計数を経由しない。
            panel_ok = panel_ok and not lbuf_n
            self.state = "PULSE" if write and key == "WI" and not want_run else "RETURN"
        pins = super().tick(key=key, write=write, want_run=want_run, run=run,
                            panel_ok=panel_ok, lbuf_n=lbuf_n)
        if before == "WRITE" and self.state == "PULSE":
            # 174 の 1Q〜3Q は 110。4Q だけを 0 に保つ。出力は区間ごとに一度返す。
            self.state = "CHECK"
            pins["pwe_n"] = 1
        return pins
