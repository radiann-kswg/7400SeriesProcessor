"""ngspice -b 用。hold_step の電源配線を再利用。時刻 1 µs に電源開放、6 µs に最終開始。"""
from pathlib import Path

template = Path(__file__).with_name("hold_step.cir").read_text(encoding="utf-8")
circuit = template[:template.index("Vprev prev 0")]
assert "Lj vcc jx 7u" in circuit and "Cj cjx 0 376u" in circuit
print(circuit + """Vpost post 0 0.62
Bj j10 0 I=V(post)+(0.42-V(post))*V(g)
* Charge extrema. Voltage source includes assumed leakage through series R.
Vslow slow 0 PWL(0 -0.025 6.065u -0.025 6.0651u 3.816265)
Rslow slow s 4747
Cslow s 0 1.1n
Vfast fast 0 PWL(0 0.38 6u 0.38 6.0001u 5.523735)
Rfast fast f 4653
Cfast f 0 0.95n
Vdown down 0 PWL(0 5.523735 1u 5.523735 1.0001u 0.353735)
Rdown down r 4747
Cdown r 0 1.1n
.control
set noaskquit
foreach load 0.62 0.68 0.69 0.80
  alter Vpost = $load
  tran 1n 34u 0 1n
  echo load=$load
  meas tran late when v(s)=2.1 rise=1
  meas tran early when v(f)=1.2 rise=1
  meas tran empty when v(r)=0.38 fall=1
  let finish_us = (late-1u)*1e6 + 0.164 + 0.5
  print finish_us
  meas tran same min v(j10) from=1u to=6u
  meas tran prompt min v(j10) from=1u to=7u
  meas tran worst min v(j10) from=1u to=11u
  meas tran floor105 min v(j10) from=1u to=11.5u
  meas tran loss10 when v(j10)=5.010 fall=1
  let margin_us = (loss10-1u)*1e6-finish_us
  print margin_us
  meas tran leftmin min v(left) from=1u to=11u
  meas tran premin min v(vcc) from=1u to=11u
  meas tran crossing when v(j10)=5 fall=1
  let budget_us = (crossing-1u)*1e6
  print budget_us
end
quit
.endc
.end""")
