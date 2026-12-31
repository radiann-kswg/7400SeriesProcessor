Module[{codes, addresses, wrong, candidates, edges, inside, targets, p, r, d, v, rom, reload, valid},
 codes = {{5461, 170}, {2730, 85}, {5461, 160}};
 addresses = Join[codes[[All, 1]], 8192 + codes[[All, 1]]];
 (* One command address bit differs. Look for a complete code at either offset. *)
 wrong = Flatten[Table[Append[ReplacePart[codes,
    {j, 1} -> BitXor[codes[[j, 1]], 2^k]], {1, 85}], {j, 3}, {k, 0, 12}], 1];
 valid[t_] := MemberQ[Partition[t, 3, 1], codes];
 edges = Flatten[Table[{a, a + (1 - 2 BitGet[a, k]) 2^k},
    {a, DeleteDuplicates[addresses]}, {k, 0, 12}], 1];
 candidates = Union[edges[[All, 2]]];
 inside = Count[edges, {a_, b_} /; Quotient[a, 64] == Quotient[b, 64]];
 targets = Table[{a, 64 Quotient[a, 64] + 63}, {a, candidates}];
 p = 16^^1554; r = p + 1; d = 16^^1234; v = 65535 - d;
 (* One byte-pair at p, the next at r. Load, read, reload with reserved words skipped. *)
 rom = {v, 16^^9f00}; rom[[2]] = v;
 reload = ReplacePart[rom, 1 -> d];
 {2 Length[wrong], 2 Count[wrong, _?valid], valid[Append[codes, {1, 85}]],
  Length[candidates], Intersection[addresses, candidates], inside, Length[edges] - inside,
  Count[targets, {a_, t_} /; a != t && !MemberQ[addresses, t] && BitShiftRight[a, 6] == BitShiftRight[t, 6]],
  rom[[1]] == v, reload == {d, 16^^9f00}, IntegerString[Last[reload], 16]}]
