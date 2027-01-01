(* One settled digit slot. Positive requests only. *)
cases = Tuples[{Range[0, 15], {False, True}, {False, True}}];
expected[{n_, permit_, point_}] :=
  If[permit && n < 10, {True, point}, {False, False}];
actual[{n_, permit_, point_}] := Module[{b, enable},
  b = (# == 1 &) /@ IntegerDigits[n, 2, 4];
  enable = permit && Nand[b[[1]], b[[2]] || b[[3]]];
  {enable, enable && point}
];
(* Fault control: only the numeral is inhibited. *)
leak = Select[cases, Last[actual[#]] =!= (#[[2]] && #[[3]]) &];
bad = Select[cases, actual[#] =!= expected[#] &];
Print[{$Version, Length[cases], Length[bad], Length[leak], Take[bad, UpTo[1]]}];
If[bad =!= {} || Length[leak] =!= 6, Exit[1]];
