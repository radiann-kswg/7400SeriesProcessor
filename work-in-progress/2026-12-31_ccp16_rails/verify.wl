(* Independent sums, exact rational drop and limits. *)
Module[{amps, watch, boards, totals, mv, window},
 amps = 53+27+28+28+{14,23};
 watch = 14+33/10+8+{11,27};
 boards = Flatten[Table[{1480,1430}+x,{x,amps}]];
 totals = Flatten[Table[10 (base+2 x+w),{base,{5326,5846}},{x,amps},{w,watch}]];
 mv[i_,c_,r_,t_] := Ceiling[4750+i (t/c+r/1000)];
 window = 19/25 (7500-2500)-10;
 {totals, mv[#,220,0,20]& /@ boards, mv[#,176,30,22]& /@ boards,
  window-{3800,3800-200+20,2800,2600,1600},
  {2,2,1}.{400,800,800}, 400/10, {2,2,1}.{20,20,40}+300}
]
