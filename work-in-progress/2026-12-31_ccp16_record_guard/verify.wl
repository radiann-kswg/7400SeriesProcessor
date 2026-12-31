Module[{solve, res, pairs, bad},
 (* 0 done, 1 busy, 2 weak. Flags are dirty, block. Construct transition graph. *)
 solve[w_, k_] := Module[{tags = Range[0, 1+w], states, rel, step},
   states = Tuples[{tags, {0, 1}, {0, 1}}];
   step[{a_, b_, c_}, {x_, y_, z_}] :=
     (a == 2 && {x, y, z} == {0, b, c}) ||
     (z == k && ((a == 0 && y == b) || (y == 1 && x == Max[1, a]) || y == 0)) ||
     {x, y, z} == {0, 0, 0};
   rel = Table[Boole[step[from, to]], {from, states}, {to, states}];
   Pick[states, Sign[First[MatrixPower[IdentityMatrix[Length[states]] + rel, Length[states]]]], 1]];
 res = solve @@@ Tuples[{0, 1}, 2];
 pairs = Tuples[Last[res], 2];
 bad = Cases[pairs, {{_, 1, _}, {0, _, 0}}];
 {{Length[#], MemberQ[#, {0, 1, 0}]} & /@ res, Length[bad],
  Quotient[100000, 2], Quotient[100000, 3], 2*40 + 4/10, 4*40 + 2/10}]
