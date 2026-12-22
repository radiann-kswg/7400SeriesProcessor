"""D119・134・146。電源監視 U5.12 固着と書込みの試験。時間単位は µs。"""
from pathlib import Path
from rc_guard import RCGuard, bounds
import json
import pulse

# 送信側は U5 と別の 132。受信側は RC の 132 を共用。開放・固着は試験点で置換。
def paths(fault="none"):
    pf = "VCC" if fault=="omit_pf" else "PF_n"
    alt = {"bypass":"VCC","open":"WIRE","backup_high":"VCC"}.get(fault,"ALT")
    def chip(name, device, pins):
        assert len(pins.split()) == 14
        return dict(ref=name, device=device, part="74x132",
                    pins={str(i):pin for i,pin in enumerate(pins.split(),1)})
    tx = chip("TX","SN74HC132N",f"A B AB_n AB_n VCC AB GND N AB {pf} ALT N VCC VCC")
    rx = chip("RX","CD74HCT132E",f"VCC HOT TRIP_n TRIP_n {alt} CUT GND READY CUT VCC NC GND GND VCC")
    return [tx,rx]


class Cutoff(RCGuard):
    def __init__(self, fault="none", **kw):
        super().__init__(**kw)
        self.fault = fault
        g = self.g
        # RCGuard の初期確認成功後、取引を始める前に監視経路を接続。
        network = pulse.Gate({"components":paths(fault)})
        g.gates = [gate for gate in g.gates if gate[2]!="TRIP_n"] + network.gates
        i, = [i for i, ff in enumerate(g.ffs) if ff[3]=="RC_OK"]
        g.ffs[i] = ("READY", *g.ffs[i][1:])
        g.set(A=1,B=1,PF_n=1,WIRE=1)

    def monitor(self, a,b,p, *, stuck=False, window=(1,1,1)):
        primary = int(stuck or (a and b and p))
        self.supply(0 if self.fault=="primary_low" else primary,*window)
        self.g.set(A=a,B=b,PF_n=p,WIRE=0)
        if not self.g.n["READY"]:
            self.armed = self.releasing = False
            self.g.set(LOG=0)

    def release(self, address, word, *, manual):
        return bool(self.g.n["READY"] and super().release(address,word,manual=manual))


def duration():
    rx = Path(__file__).resolve().parents[2]/"hw/elec/CD74HCT132.json"
    delay = json.loads(rx.read_bytes())["delay_ns"]["gate_max"]
    return 5 + bounds()["we_high"] + 2*delay/1000 + .5


def source():
    cir = Path(__file__).with_name("hold_step.cir").read_text(encoding="utf-8")
    return cir[:cir.index("Vprev prev 0")]


# 元の J10 側容量の下限、ESR、コイル込み往復抵抗、直前電流、負荷段差の遅れ。
# µF, mΩ, mΩ, A, µs。C3 は元の 50 mΩ のまま。
def cases():
    for c,e,r in [(376,50,27.5),(448,50,27.5),(448,35,27.5),(448,35,20),(448,35,15)]:
        for delay in (0,5):
            yield c,e,r,.42,delay,5.052
    for prev in (0,.2,.4,.6,.8):
        yield 448,35,20,prev,0,5.052
    for c,e in [(376,50),(448,35)]:
        for v in (5.065,5.080):
            yield c,e,27.5,0,0,v


def spice():
    # 複数の同一回路を alter で切替。時刻 1 µs が停止、11.05 µs は停止後 10.05 µs。
    print(source()+"""Vbefore before 0 0.42
Vafter after 0 0.8
Vlate late 0 PWL(0 1 6u 1 6.0001u 0)
Vphase phase 0 0
Bj j10 0 I=V(after)+(V(before)-V(after))*(V(g)+V(phase)*(V(late)-V(g)))
.control
set noaskquit""")
    for c,e,r,prev,delay,v in cases():
        print(f"""alter Vin={v}
alter Cj={c}u
alter Re={e}m
alter Rj={r}m
alter Vbefore={prev}
alter Vphase={int(delay>0)}
tran 2n 21u 0 2n
echo CASE {c} {e} {r} {prev} {delay} {v}
meas tran floorval min v(j10) from=1u to=11.05u
meas tran upstream min v(vcc) from=1u to=11.05u
meas tran leftmin min v(left) from=1u to=11.05u
meas tran endmin min v(j10) from=1u to=11.5u
destroy all""")
    print("quit\n.endc\n.end")


if __name__=="__main__":
    import sys
    if sys.argv[1:]==["--pins"]:
        print(json.dumps({name:paths(name) for name in ("none","omit_pf","bypass")}))
    else:
        spice()
