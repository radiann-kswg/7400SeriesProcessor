"""D146・147。試験経路の時定数と、非同期クリアを含む 1 取引。単位は V、Ω、µs。"""
from math import exp, inf, log
from deadline import Watched


def bounds(r=4700):
    fast, slow = r*.99*.95e-3, r*1.01*1.10e-3
    leak = r*1.01*5e-6
    top, bottom, floor = 5.5+leak, 3.84-leak, .33+leak
    first = fast*log((top-.38)/(top-1.2))
    last = slow*log((bottom+.025)/(bottom-2.1))
    drain = slow*log((top-floor)/(.38-floor)) if floor < .38 else inf
    return dict(first=first, last=last, drain=drain,
                clr_low=fast*log(1+.4/(1.4+.025))-.041,
                we_high=last+(35+30+41+44+35+44)*.001)


def recharge(idle_us):
    """直前に上限まで充電済みとした残圧上限。"""
    floor = .33+4747*5e-6
    return floor+(5.5-.33)*exp(-idle_us/(4747*1.10e-3))


class RCGuard(Watched):
    def __init__(self, *, sensor_ok=True, idle_samples=40, **kwargs):
        super().__init__(**kwargs)
        g = self.g
        # U6 の未使用 OR をバッファにする。RC のしきい交差だけ sense() で入力。
        i, = [i for i, (_, _, y) in enumerate(g.gates) if y=="NC"]
        g.gates[i] = (any, ["PULSE","GND"], "DRIVE")
        for out in ("LIVE","LOG_OK"):
            pins, = [p for _,p,y in g.gates if y==out]
            pins.append("RC_OK")
        g.n.update(RC_OK=0, TRIP_n=0, HOT=0, LOCK=1)
        g.gates.append((lambda a: not all(a), ["HOT","VCC"], "TRIP_n"))
        g.ffs.append(("TRIP_n","VCC","PREARM","RC_OK","NC"))
        g.set(HOT=int(not sensor_ok))
        # 充電残り・クロック健全性・記録の事前確認を経る唯一の再武装縁。
        if idle_samples >= 40 and self.armed and sensor_ok:
            g.edge("PREARM")
        self.armed &= bool(g.n["RC_OK"])
        self.volts = 2.1 if not sensor_ok else -.025

    def elapse(self, us):
        """最遅の充電条件。交差点で回路を再評価。ゲート伝搬は bounds で別に加算。"""
        tau = 4.747*1.10
        while us > 0:
            up = self.g.n["DRIVE"]
            final, threshold = (3.816265,2.1) if up else (.353735,.5)
            crossing = inf
            if up != self.g.n["HOT"]:
                crossing = tau*log((final-self.volts)/(final-threshold))
            if us < crossing:
                self.volts = final+(self.volts-final)*exp(-us/tau)
                return
            us -= crossing
            self.volts = threshold
            self.sense(up)

    def lock(self, closed):
        self.g.set(LOCK=int(closed))
        self.armed &= closed
        self.releasing &= closed
        self.g.set(LOG=int(self.armed and self.logged))

    def sense(self, hot):
        self.g.set(HOT=int(hot))
        if hot:
            self.releasing = False
        if not self.g.n["RC_OK"]:
            self.armed = False
            self.g.set(LOG=0)

    def release(self, address, word, *, manual):
        return bool(self.g.n["LOCK"] and self.g.n["TRIP_n"]
                    and super().release(address, word, manual=manual))


if __name__ == "__main__":
    for r in (3300,4700,6800):
        print(r,bounds(r))
    print("residual", recharge(4), recharge(31.2))
