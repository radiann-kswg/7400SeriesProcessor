(* D56-D58. Specification only. Ascending test order, independent reference. *)
Module[{image, accept, advance, sequence, bits, errors, alias, resume, choices,
        mismatches, reference, test, old, good},
  image = PadRight[{16^^0A42,16^^D800,16^^FF00},256,16^^FF00];
  accept[i_,a_,written_,valid_,word_] :=
    i < 256 && a == i && written == 1 && valid == 1 &&
    BitXor[image[[i+1]],word] == 0;
  advance[i_,a_] := i + Boole[accept[i,a,1,1,image[[a+1]]]];
  sequence = FoldList[advance,0,Append[Range[0,255],0]];
  bits = Table[2^b,{b,0,15}];
  errors = Total[Table[With[{w = image[[i+1]]},
    Count[Table[accept[i,i,1,1,BitXor[w,bit]],{bit,bits}],True] +
    Count[{accept[i,i,0,1,w],accept[i,i,1,0,w],
           accept[i,Mod[i+1,256],1,1,w]},True]],{i,0,255}]];
  (* Both passes have a stuck-low LA bit. Writes to a pair share one cell. *)
  alias[bit_] := Module[{physical, ram, immediate},
    physical = 1 + BitAnd[Range[0,255],255-2^bit];
    ram = ConstantArray[0,256];
    immediate = Table[ram[[physical[[a]]]] = image[[a]];
      ram[[physical[[a]]]] == image[[a]],{a,1,256}];
    AllTrue[immediate,TrueQ] && ram[[physical]] =!= image];
  (* Inputs after release are the debounced RUN switch and READ ready. *)
  resume[{seen_,out_},{run_,ready_}] := {Max[seen,1-run],seen run ready};
  choices = Tuples[Tuples[{0,1},2],4];
  reference[t_] := Table[t[[i]] == {1,1} &&
     MemberQ[Take[t,i-1],{0,_}],{i,1,Length[t]}];
  test[t_] := (# == 1 &) /@ Rest[FoldList[resume,{0,0},t][[All,2]]];
  mismatches = Select[choices,test[#] =!= reference[#] &];
  old = test[ConstantArray[{1,1},4]];
  good = test[{{1,1},{0,1},{1,0},{1,1}}];
  <|"pass" -> (sequence === Append[Range[0,256],256] && errors == 0 &&
     Count[Drop[image,3],16^^FF00] == 253 && And @@ Table[alias[b],{b,0,7}] &&
     mismatches === {} && old === {False,False,False,False} &&
     good === {False,False,False,True}),
    "lastCounts" -> Take[sequence,-3], "invalidAccepted" -> errors,
    "immediateAliasMisses" -> Count[Table[alias[b],{b,0,7}],True],
    "restartCases" -> Length[choices], "restartErrors" -> Length[mismatches],
    "heldRun" -> old, "stopRun" -> good|>
]
