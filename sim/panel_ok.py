"""PANEL_OK 審査案。整定後のゲートと解除同期。RC 過渡・電源域外は含めない。"""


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
