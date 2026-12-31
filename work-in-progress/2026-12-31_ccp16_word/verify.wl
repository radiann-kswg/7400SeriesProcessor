Module[{rows, old, proposed, spec, rejected, paths},
 (* p = 0, 1, 2 for opcode, T1, data read. r = A15:A14. *)
 rows = Tuples[{Range[0, 2], {0, 1}, Range[0, 3]}];
 old[{p_, x_, r_}] := (p == 0 && r != 0) || BitShiftRight[r, 1] == 1;
 proposed[{p_, x_, r_}] := old[{p, x, r}] || (p == 1 && x == 1 && r != 0);
 spec[{p_, x_, r_}] := 2^14 r >= If[MemberQ[{{0, 0}, {0, 1}, {1, 1}}, {p, x}], 2^14, 2^15];
 rejected[f_] := Select[rows, f[#] =!= spec[#] &];
 paths[f_] := Table[If[f[{1, 1, 1}], "stop at T1",
   Switch[target, 2, "OUT then HLT", 3, "HLT", _, "stop at T0"]], {target, {2, 3, 2^14}}];
 {Length[rows], rejected[old], rejected[proposed], paths[old], paths[proposed]}]
