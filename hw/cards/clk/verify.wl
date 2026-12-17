(* One rising edge. State is {RUN,Q1,Q2}. The second decoder drives EN. *)
Module[{states, cases, phase, next, ref, bad, r, t, m, d, s, nand, clock},
 states = {{0,0,0},{1,0,0},{1,1,0},{1,1,1},{1,0,1}};
 cases = Tuples[{states,{0,1}}];
 phase = Rest[states];
 next[{run_,a_,b_}, sw_, y_:2] := Module[{tn,en,j,kn},
   tn = Boole[2 b + a != y];
   en = 1 - run tn;
   j = en sw; kn = 1 - en + en sw;
   {(1 - run) j + run kn,(1 - en) (1 - b),(1 - en) a}];
 ref[q_,sw_] := If[First[q] == 0 || q == Last[phase], {sw,0,0},
                      RotateLeft[phase][[First@FirstPosition[phase,q]]]];
 bad = Select[cases, next[#[[1]],#[[2]],3] != (ref @@ #) &];
 nand[a_,b_] := Not[a && b];
 clock = nand[nand[m,s],nand[!m,!d]];
 {Length[cases], AllTrue[cases, (next @@ #) == (ref @@ #) &],
  TautologyQ[Equivalent[!(t && r), !t || !r],{t,r}],
  TautologyQ[Equivalent[clock, (m && s) || (!m && !d)],{m,s,d}],
  Length[bad] > 0, First[bad]}
]
