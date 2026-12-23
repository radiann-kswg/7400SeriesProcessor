"""本体側書込み制御の状態遷移試作。端子の伝搬時間や電気的成立は別に検査する。"""
from math import inf


def request(byte):
    return (byte ^ 255) << 8 | byte


def valid(frame):
    return (frame >> 8) ^ (frame & 255) == 255


def rotated(value):
    # 3 回目だけ伝送位置を 1 本ずらし、最上位を最下位に戻す。
    return (value << 1 & 0xFFFFFF) | (value >> 23)


def receive(first, second, third):
    """比較案。三つの受付期間に読む LA・PD。無効なら記録も許可もしない。"""
    if first is None or second is None:
        return None
    if not (0 <= first < 1 << 24 and 0 <= second < 1 << 24):
        return None
    if first ^ second != 0xFFFFFF or rotated(first) != third:
        return None
    return divmod(first, 65536)


def receipt(loe_n, pwe_n):
    # 11 は待機、01 は駆動、00 は入力要求。折り返しとして読むのは 10 だけ。
    return (loe_n, pwe_n) == (1, 0)


def record(address, word, mark=0x5A):
    # 記録 SRAM 0..5 に番地・下位・上位と各補数、6..7 に最後に状態と補数。
    return b"".join(bytes([b, b ^ 255]) for b in [address, word & 255, word >> 8, mark])


def restore(buf, retained=True):
    if retained is not True or len(buf) != 8 or any(buf[i]^buf[i+1] != 255 for i in range(0,8,2)):
        return "service"
    return {0x5A: "verify", 0xA5: "clean"}.get(buf[6], "service")


class Guard:
    """1 回の確定操作。時刻は検査器の整数ステップ、真で信号がアサート。"""

    def __init__(self, *, cut=inf, reconnect=inf, delay=0, lag=1, word=0xA55A, address=0x35,
                 stop=True, power=True, released=True, log_ok=True,
                 isolated=True, idle_ack=True, reply=(1, 0), frames=(0x35A55A, 0xCA5AA5, 0x6B4AB4)):
        self.cut, self.delay, self.lag = cut, delay, lag
        self.reconnect = reconnect
        self.reply = reply
        payload = receive(*frames)
        self.expected = record(*payload) if payload else None
        self.readback = record(address, word)
        self.ready = payload is not None and stop and power and released and log_ok and isolated and idle_ack
        self.permit = self.start = self.end = inf

    def run(self):
        # LBUF_n は確認要求、PWE_n はその応答。要求受理・絶縁・記録照合後に開始。
        phase, starts, age = "permit", 0, 0
        line = [(1, 1)] * self.lag
        for t in range(100):
            # 故障注入器と遠端。断線点はこの信号が通る位置。開放時は H。
            probe = phase in ("pre", "setup", "write", "hold", "drain")
            line.append(self.reply if probe and not self.cut <= t < self.reconnect else (1, 1))
            loe_n, pwe_n = line.pop(0)
            ack = receipt(loe_n, pwe_n)
            fault = t >= self.cut + self.delay
            # 本体。物理断線時刻は直接参照しない。異常・時間切れ優先。
            # 前後だけの確認では WE_n=L の間に切れて戻る故障を見逃す。
            # 導通応答を連続監視。書込み後も想定した最大往復遅延を越えて待つ。
            missing = phase in ("setup", "write", "hold", "drain") and not ack
            if fault or missing or not loe_n or not self.ready or age >= 8:
                return starts, False, True
            old = phase
            if phase == "permit":
                self.permit = t
                phase = "pre"
            elif phase == "pre" and ack:
                phase = "setup"
            elif phase == "setup":
                phase = "write"
                starts += 1
                self.start = t
            elif phase == "write":
                phase = "hold"
                self.end = t
            elif phase == "hold":
                phase = "drain"
            elif phase == "drain" and age >= 4:
                phase = "return"
            elif phase == "return" and not ack:
                phase = "compare"
            elif phase == "compare":
                match = self.readback == self.expected
                return starts, match, not match
            age = age+1 if phase == old else 0
        raise AssertionError("制御状態が収束しない")
