Module[{reachable, h, w, temp, diff, bad},
 (* 0 done, 1 busy, 2 unstable busy. Second coordinate 1 means unverified. *)
 reachable[arm_, weak_] := Module[{tags, next},
   tags = If[weak, {0, 1, 2}, {0, 1}];
   next[{r_, m_}] := Join[Tuples[{tags, {0}}],
     If[arm || r == 0, Join[Tuples[{tags, {m}}], {{1, 1}}], {{r, 1}}],
     If[r == 2, {{0, m}}, {}]];
   FixedPoint[Union[#, Flatten[next /@ #, 1]] &, {{0, 0}}]];
 bad = Table[With[{s = reachable @@ p}, {Length[s], MemberQ[s, {0, 1}]}],
   {p, {{False, False}, {True, False}, {False, True}}}];
 h = Range[0, 255];
 w = 16^^98 + 3 - Mod[h, 4];
 temp = 255 - 2 Quotient[h, 2];
 diff[a_, b_] := DigitCount[BitXor[a, b], 2, 1];
 {bad, diff[16^^a55a, 16^^5aa5],
  Min[MapThread[diff, {h, w}]], Min[MapThread[diff, {h, temp}]],
  Min[diff[16^^9f, #] & /@ w], Min[diff[0, #] & /@ temp]}]
