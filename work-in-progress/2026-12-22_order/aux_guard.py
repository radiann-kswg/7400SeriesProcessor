"""D139 比較用。pmem に残す最終段と独立記録の 1 取引。時間単位は TICK の縁。"""
import guard
import journal
import pulse
import write_window

WINDOW = write_window.build()
PULSE = pulse.build()


class Trial:
    def __init__(self, *, left=True, right=True, powered=True,
                 window=(1, 1, 1, 1), frames=(0x35A55A, 0xCA5AA5, 0x6B4AB4)):
        self.g = pulse.Gate(PULSE)
        self.g.set(INIT_n=0)
        self.ram = bytearray(guard.record(0, 0, 0xA5))
        self.payload = guard.receive(*frames)
        self.armed = True  # 正常な初期確認を経た場合を仮定。故障後の再武装はここでは行わない。
        self.logged = False
        self.completed = False
        self.pulse_state = "idle"
        self.releasing = False
        self.link(left, right, powered)
        self.supply(*window)
        self.g.set(INIT_n=1, STOP=1, FIX=int(self.payload is not None), Z=1, LOE_n=1, PWE_n=1)

    def link(self, left=True, right=True, powered=True):
        request = left  # pmem → 補助。受信端で開放時 L
        response = powered and request  # 補助側の保護条件は正常と仮定
        self.connected = right and response  # 補助 → pmem。開放時 L
        self.armed &= self.connected
        self.releasing &= self.connected
        self.g.set(LOG=int(self.armed and self.logged))

    def open_for(self, pin, length, delay):
        """独立した模擬刻み。入力が連続 delay 刻み安定したら反映する仮の受信器。"""
        if length >= delay:
            self.link(**{pin: False})
        self.link()

    def supply(self, *window):
        self.g.set(PWR=write_window.enable(WINDOW, *window))
        self.armed &= bool(self.g.n["PWR"])
        self.releasing &= bool(self.g.n["PWR"])

    @property
    def can_run(self):
        """保護側の必要条件のみ。RUN 操作・READ・保守完了等は別途必要。"""
        return self.armed and self.completed and guard.restore(self.ram) == "clean"

    def release(self, address, word, *, manual):
        """引数は復帰後の新しい有効な読戻し。無効なら None を与える。"""
        pins = self.g.n
        if not (self.connected and manual and not self.armed and not pins["TOKEN"]
                and pins["SAFE"] and pins["WE_n"]
                and pins["LBUF_n"] and pins["LOE_n"] and pins["PWE_n"]
                and not (pins["PROBE"] or pins["TRACK"] or pins["FIRE"])):
            return False
        self.releasing = True
        ok = journal.finish(self.ram, self.store, address, word, retained=True, manual=True)
        self.releasing = False
        return ok

    def store(self, i, byte):
        if (self.armed or self.releasing) and self.g.n["SAFE"] and self.g.n["WE_n"]:
            self.ram[i] = byte

    def grant(self):
        if self.armed and self.payload and self.g.n["SAFE"]:
            self.logged = journal.begin(self.ram, self.store, *self.payload, retained=True)
            self.g.set(LOG=int(self.logged and self.armed))
        self.g.edge("GRANT")

    def ask(self):
        self.g.set(PROBE=1)
        self.g.set(PWE_n=0)
        self.g.set(TRACK=1, FIRE=1)

    def tick(self):
        prev = self.g.n["WE_n"]
        self.g.edge("TICK")
        # This older trial assumes both chips selected. A short or second pulse cannot complete.
        now = self.g.n["WE_n"]
        if self.pulse_state == "idle" and prev == 1 and now == 0 and self.g.n["FIRE"]:
            self.pulse_state = "active"
        elif self.pulse_state == "active" and (prev, now) == (0, 1):
            self.pulse_state = "ended"
        elif (prev, now) != (1, 1) or self.pulse_state == "active":
            self.pulse_state = "invalid"
        return self.g.n["WE_n"]

    def finish(self, address=0x35, word=0xA55A):
        if self.completed:
            return False
        self.g.set(FIRE=0, TRACK=0, PROBE=0, PWE_n=1)
        self.completed = journal.finish(self.ram, self.store, address, word,
                                        retained=True, pins=self.g.n, drained=True,
                                        pulse_ok=self.pulse_state == "ended")
        if not self.completed:
            self.armed = False
        self.g.set(LOG=0)
        return self.completed
