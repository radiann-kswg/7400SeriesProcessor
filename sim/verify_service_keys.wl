(* D68-D70. Debounced contacts. RUN applies to the first maintenance restart only. *)
Module[{press, actual, expect, histories, keyErrors, write, ref, flips,
        ready, states, step, trace, valid, runErrors, early, good, ok},
  (* An unavailable press is consumed. Even repeated FF00 needs a new edge. *)
  histories = Tuples[Tuples[{0,1},2],4];
  press[{up_,last_},{down_,permit_}] := {1-down,up down permit};
  actual[h_] := Rest[FoldList[press,{0,0},h][[All,2]]];
  expect[h_] := Prepend[Table[Boole[h[[i-1,1]] == 0 && h[[i]] == {1,1}],
                               {i,2,4}],0];
  keyErrors = Count[Table[actual[h] =!= expect[h],{h,histories}],True];
  (* A fault after the planned address branches affects the write side alone. *)
  write = (FromDigits[Join[1-#, #],2]& /@ IntegerDigits[Range[0,255],2,8]);
  ref = Table[256 (255-a)+a,{a,0,255}];
  flips = Sum[Count[BitXor[write,2^b]-ref,Except[0]],{b,0,15}];
  ready[{exit_,read_,init_,pc_}] := exit read init Boole[pc == 0];
  states = Tuples[{{0,1},{0,1},{0,1},Range[0,255]}];
  (* Each sample is {RUN, ready}. A readiness loss cancels the previous STOP. *)
  step[{seen_,out_},{run_,r_}] := {r Max[seen,1-run],seen run r};
  trace[h_] := Rest[FoldList[step,{0,0},h][[All,2]]];
  valid[h_] := Table[Boole[h[[i]] == {1,1} &&
     MemberQ[TakeWhile[Reverse[Take[h,i]],Last[#]==1&],{0,1}]],{i,1,Length[h]}];
  runErrors = Count[Table[trace[h] =!= valid[h],{h,histories}],True];
  early = trace[{{0,1},{1,0},{1,1},{1,1}}];
  good = trace[{{1,0},{1,1},{0,1},{1,1}}];
  ok = keyErrors == 0 && write === ref && flips == 4096 &&
    Select[states,ready[#]==1&] === {{1,1,1,0}} && runErrors == 0 &&
    early === {0,0,0,0} && good === {0,0,0,1};
  <|"pass"->ok,"histories"->Length[histories],"keyErrors"->keyErrors,
    "flips"->flips,"readyCases"->Length[states],"runErrors"->runErrors,
    "early"->early,"retry"->good|>
]
