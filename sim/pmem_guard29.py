"""審査用。pmem に既存の 3 ネットだけを見て WE_n 候補を返す。"""


class LocalWrite:
    """1 回は整定済みの 1 区間。記憶素子や遅延を実装したモデルではない。"""

    def __init__(self):
        self.qualified = False

    def sample(self, bus):
        """許可中に要求解除を一度見てから書く。許可喪失で履歴を消す。"""
        if bus["INHIBIT"] or bus["LBUF_n"]:
            self.qualified = False
        elif bus["PWE_n"]:
            self.qualified = True
        return int(not self.qualified or bus["PWE_n"])
