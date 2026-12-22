(* D137: RUN drops before PCK at JP. Upper byte stays F0h. *)
Module[{next,ir,lost},
  next[target_,pd_,hold_] := If[hold,target,pd];
  lost[hold_] := Total[Flatten[Table[Boole[next[ir,pd,hold] != ir], {ir,0,255},{pd,0,255}]]];
  <|"wrongJP" -> (lost /@ {False,True})|>
]
