"""D140〜145。試験 U2 の出力を別クロックで監視する 1 取引。"""
from aux_guard import Trial


def late_starts(lead, lag, launch):
    """先行接点を時刻 0 とする。禁止到達と TICK が同時なら開始側を先に試す。"""
    failures = []
    for edge in range(lead-launch, max(lead, lag)+2):
        t = Trial()
        t.grant()
        t.ask()
        if lag < edge:
            t.link(right=False)
        if not t.tick() and edge+launch >= lead:
            failures.append((edge, edge+launch))
    return failures


class Watched(Trial):
    """電源投入、自己試験、初期照合済みを前提とする。WATCH は TICK と独立。"""
    def __init__(self, **inputs):
        super().__init__(**inputs)
        g = self.g
        # 試験 U2.1 の CLR と U4.11 の LOG に時間切れ禁止を追加。U2.13 は SAFE。
        i, = [i for i, ff in enumerate(g.ffs) if ff == ("SAFE","GO","TICK","PULSE","WE_n")]
        g.ffs[i] = ("LIVE", *g.ffs[i][1:])
        pins, = [pins for _, pins, out in g.gates if out == "HOLD" and "LOG" in pins]
        pins[pins.index("LOG")] = "LOG_OK"
        g.n.update(LOG_OK=0, S1=0, S2=0, S3=0, S4=0, LATE=0, ON_TIME=1)
        for d, q in zip(("PULSE","S1","S2","S3"), ("S1","S2","S3","S4")):
            g.ffs.append(("VCC", d, "WATCH", q, "NC"))
        g.ffs.append(("VCC","FAIL_D","WATCH","LATE","ON_TIME"))
        g.gates.extend([(all, ["S2","S3","S4"], "LONG"), (any, ["LONG","LATE"], "FAIL_D"),
                        (all, ["SAFE","ON_TIME"], "LIVE"), (all, ["LOG","ON_TIME"], "LOG_OK")])
        self.quiet = 0
        g.set()

    def tick(self):
        old = self.g.n["WE_n"]
        high = super().tick()
        if old and high:
            return high
        self.quiet = 0
        return high

    def watch(self):
        # 先に L を 3 回捕捉していれば、終了と同じ縁でも LATE を立てる。
        high = self.g.n["WE_n"]
        self.g.edge("WATCH")
        self.quiet = min(self.quiet+1, 5) if high else 0
        if self.g.n["LATE"]:
            self.armed = False
            self.g.set(LOG=0)

    def finish(self, address=0x35, word=0xA55A):
        if self.quiet < 5 or not self.g.n["WE_n"]:
            return False
        return super().finish(address, word)

    def release(self, address, word, *, manual):
        return self.quiet >= 5 and super().release(address, word, manual=manual)
