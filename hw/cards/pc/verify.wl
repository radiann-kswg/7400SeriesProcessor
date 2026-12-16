(* SN74HC161 + SN74F161A. A transparent, enabled ACT573 preserves polarity.
   Enumerate all 256 states and control combinations. The load data are
   independent of the previous count. Prove the byte split separately. *)
Module[{step, card, target, cases, bad, broken, load, equivalent, enables, pass, run, a, b, c, d},
  step[q_, d_, p_, t_, clrN_, ldN_, rise_] :=
    Which[clrN == 0, 0, rise == 0, q, ldN == 0, d,
      p t == 1, Mod[q + 1, 16], True, q];
  card[q_, d_, en_, clrN_, ldN_, rise_, wire_:1] :=
    With[{lo = Mod[q, 16], hi = Quotient[q, 16]},
      step[lo, Mod[d, 16], en, 1, clrN, ldN, rise] +
      16 step[hi, Quotient[d, 16], en, wire Boole[lo == 15], clrN, ldN, rise]];
  target[q_, d_, en_, clrN_, ldN_, rise_] :=
    Which[clrN == 0, 0, rise == 0, q, ldN == 0, d, True, Mod[q + en, 256]];
  cases = Tuples[{Range[0, 255], {165}, {0, 1}, {0, 1}, {0, 1}, {0, 1}}];
  bad = Select[cases, (card @@ #) != (target @@ #) &];
  broken = Select[cases, (card @@ Append[#, 0]) != (target @@ #) &];
  load = And @@ Flatten@Table[card[255, d, en, 1, 0, 1] == d, {d, 0, 255}, {en, 0, 1}];
  enables = BooleanMinimize[run && a && b && c && d];
  equivalent = TautologyQ[Equivalent[enables,
    run && !(!a || !b || !c || !d)]];
  pass = {Length[cases] == 4096, bad === {}, load, equivalent, Length[broken] == 16,
          card[15, 0, 1, 1, 1, 1, 0] == 0, target[15, 0, 1, 1, 1, 1] == 16};
  <|"pass" -> And @@ pass, "tests" -> pass, "cases" -> Length[cases],
    "mismatches" -> Length[bad], "stuckLowFailures" -> Length[broken],
    "first" -> Take[broken, UpTo[1]]|>
]
