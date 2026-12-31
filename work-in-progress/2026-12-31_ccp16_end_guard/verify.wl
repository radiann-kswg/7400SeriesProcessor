Module[{last = 16^^3fff, src, bankSize = 8192, delta, word, x, addr,
        active, shared, movedData, paths, fetch, trace},
 src = Table[BitClear[last, k], {k, 0, 12}];
 delta = Total[Table[Quotient[bankSize, 2^(k + 1)] 2^k, {k, 0, 12}]];
 (* Three distinct non-HLT words. Count edges once when both endpoints are active. *)
 active = {16^^3ffa, 16^^3ffb, 16^^3ffc};
 shared = Count[BitXor @@@ Subsets[active, {2}], n_ /; DigitCount[n, 2, 1] == 1];
 movedData = 13 Length[active] - shared;
 word[a_] := Switch[a, 16^^3ffa, 16^^0a11, 16^^3ffb, 16^^9080, 16^^3ffc, 6, _, 16^^9f00];
 x[a_] := BitGet[word[a], 7];
 addr = last + 1;
 (* Start at the target of JMP R1. Decode only the words in this image. *)
 fetch[pc_, fault_] := Which[pc == 5, 16^^df00, pc == 6, 16^^9f00,
   True, word[If[fault, BitClear[pc, 2], pc]]];
 trace[fault_, guard_, dest_] := Module[{pc = last - 1, out = {}, w},
   Do[w = fetch[pc, fault];
     Switch[w, 16^^9f00, Return[{"HLT", pc, out}, Module],
       16^^0a11, pc++,
       16^^9080, If[guard && pc + 1 >= 2^14, Return[{"stop at T1", pc, out}, Module]];
         pc = If[pc + 1 == addr, dest, fetch[pc + 1, fault]],
       16^^df00, AppendTo[out, 16^^55]; pc++], {4}]; $Failed];
 paths = Table[trace[fault, guard, dest], {fault, {False, True}},
               {guard, {False, True}}, {dest, {5, 6}}];
 {delta, movedData, IntegerString[src[[3]], 16], Count[x /@ src, 1], x[last],
  word[BitClear[last - 1, 2]] == 16^^0a11, addr < 2^15, paths}]
