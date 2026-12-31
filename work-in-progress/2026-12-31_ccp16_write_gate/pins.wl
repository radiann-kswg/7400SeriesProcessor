(* Independent bank-to-pin sets before admission and during CPU read. *)
Module[{sets = {{1,2},{3,4}}, blocked},
 blocked[m_, f_, t_] := (m >= 1 && f == 0) || (m == 2 && t > f);
 Table[Total[Flatten[Table[Boole[MemberQ[s,p] && f <= t && !blocked[m,f,t]],
           {s,sets},{p,4}]]], {m,0,2},{f,0,1},{t,0,2}]
]
