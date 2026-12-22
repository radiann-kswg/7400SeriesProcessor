(* D139. One settled TICK, pulse.py U1-U7. True denotes H. *)
Module[{left,right,aux,armed,logOK,token,pass,safe,probe,track,fire,loe,pwe,used,pulse,
        hold,keep,ack,wentLow,expected,vars,wrong,lead,delay,gap,physical},
  vars = {left,right,aux,armed,logOK,token,pass,safe,probe,track,fire,loe,pwe,used,pulse};
  hold = logOK && armed && left && right && aux; (* FIX=Z=1 *)
  keep = hold && pass && safe;
  ack = loe && !pwe;
  wentLow = safe && (token && keep) && (track && fire && probe) && !used && !pulse && ack;
  expected = And @@ Join[Take[vars,12], {!pwe,!used,!pulse}];
  wrong = wentLow /. {left -> True, right -> True, aux -> True};
  (* First-break contact leads separation by lead. Inhibit reaches the
     local latch after delay including setup. gap measures time to TICK. *)
  physical = Reduce[lead >= 0 && delay >= 0 &&
    Exists[gap, gap >= 0 && gap + lead <= delay], {lead,delay}, Reals];
  <|"cases" -> 2^Length[vars],
    "mismatches" -> SatisfiabilityCount[Xor[wentLow,expected],vars],
    "bypassed" -> SatisfiabilityCount[wrong && !expected,vars],
    "lossDuringWrite" -> FullSimplify[{!safe, !(safe && wentLow)} /. pulse -> True],
    "unsafeOrRace" -> physical|>
]
