Module[{step, actions, cycles, bad, ret, after, trace, replay},
 (* Events with setup already met. First bit remembers a valid start, second a positive check. *)
 step[{a_,b_},{ok_,start_,check_,pass_}] := Which[
   ok==0 || (check==1 && pass==0), {0,0},
   start==1, {1,0}, a==0, {0,0},
   check==1, {1,pass}, True,{a,b}];
 actions = Tuples[{0,1},4];
 cycles = Tuples[{{{0,0},{1,0},{1,1}},actions}];
 bad = Select[cycles,Function[x, With[{state=step@@x, e=Last[x]},
   (Last[state]>First[state]) || (Last[state]==1 &&
     (e[[1]]==0 || e[[2]]==1 || (e[[3]]==1 && e[[4]]==0))) ]]];
 ret={1,0,1,1};
 after=Fold[step,{0,0},{{1,1,0,0},ret}];
 trace=Tuples[{0,1},6];
 replay[z_] := Fold[step,after,{{Times@@z,0,0,0},{1,0,0,0},ret}];
 {Length[cycles], Length[bad], after, Counts[Last[replay[#]]& /@ trace],
  replay[ConstantArray[1,6]], Fold[step,{0,0},{{1,1,0,0},ret}]}
]
