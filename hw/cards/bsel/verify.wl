(* BSEL-L and BSEL-H each have G=0.
   Check the two slices and use the opcode table independently. *)
Module[{mux, join, oracle, tests, failed, faulty, rows, proof, a, b, s, g, i, d, op},
  mux[x_, y_, sel_, inhibit_] := (1 - inhibit) ((1 - sel) x + sel y);
  join[x_, y_, sel_, high_] :=
    16 mux[Quotient[x, 16], Quotient[y, 16], high, 0] +
       mux[Mod[x, 16], Mod[y, 16], sel, 0];
  oracle[x_, y_, code_] := If[MemberQ[{1, 3, 5, 7, 9, 11, 13, 15}, code], y, x];
  rows = Tuples[{0, 1}, 4];
  proof = TautologyQ[Equivalent[
    !g && ((!s && a) || (s && b)), (!g && (s || a) && (!s || b))],
    {a, b, s, g}];
  tests = Tuples[{{0, 1, 15, 16, 90, 165, 255}, {0, 1, 15, 16, 90, 165, 255}, Range[0, 15]}];
  failed[swap_] := Select[tests, Function[t, Module[{sel},
    {i, d, op} = t;
    sel = Mod[op, 2];
    join[i, d, sel, If[swap, 1 - sel, sel]] != oracle[i, d, op]]]];
  faulty = failed[True];
  {proof, AllTrue[rows, Function[t, mux @@ t ==
    If[t[[4]] == 1, 0, t[[1 + t[[3]]]]]]],
   Length[tests] == 784, failed[False] == {}, Length[faulty] > 0,
   join[165, 90, 0, 1] == 85 && oracle[165, 90, 0] == 165}
]
