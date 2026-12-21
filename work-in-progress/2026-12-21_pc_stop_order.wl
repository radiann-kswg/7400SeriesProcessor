(* Run this whole file. Result tuples are {PC, PCK, ACK, CCK, ZCK}.
   Each change settles before the next. Only the five listed words are tested. *)
Module[{orders, words, expected, decode, results, heldRun, nand, combine, checks, lost},
  words = {16^^F0A5, 16^^F055, 0, 16^^FF00, 16^^2000};
  orders = Permutations[{"run", "t0", "t3"}];
  expected = {16^^A5, 1, 0, 0, 0};
  decode[w_] := Which[
    BitShiftRight[w, 11] == 31, {0, 1, 0, 0, 0},
    BitShiftRight[w, 8] == 240, {BitAnd[w, 255], 1, 0, 0, 0},
    w == 0, {1, 1, 1, 0, 1},
    w == 16^^2000, {1, 1, 1, 1, 1}];
  results = Table[
    With[{early = FirstPosition[o, "run"][[1]] < FirstPosition[o, "t3"][[1]]},
      decode[If[!hold && early, word, 16^^F0A5]]],
    {hold, {False, True}}, {word, words}, {o, orders}];
  (* Optional second FF samples RUN on CK4 falling. Steady states limited
     to normal operation, excluding reset, glitches and setup/hold violations. *)
  nand[a_, b_] := 1 - a b;
  combine[a_, b_] := nand[1 - a, 1 - b];
  checks = Flatten[Table[With[{clk2 = nand[ck, 1], clr = nand[nand[rst, 1], 1]},
    {clk2 == 1 - ck, clr == rst, combine[q, old] == BitOr[q, old]}],
    {old, 0, 1}, {q, 0, 1}, {ck, 0, 1}, {rst, 0, 1}]];
  lost = Count[Flatten[Table[nand[1 - q, old] != BitOr[q, old], {q, 0, 1}, {old, 0, 1}]], True];
  heldRun = Table[{old, next, combine[next, old], combine[next, next]},
                  {old, 0, 1}, {next, 0, 1}];
  <|"gateChecks" -> {Length[checks], Count[checks, True]}, "wrongPolarity" -> lost,
    "resetLowLoads" -> {3.803 + 1.8, 3.803 - 1.8 + 0.5, 2*1.8},
    "setupHoldResetNs" -> {14.5 + 1 - 9.2 - 3, 14.5 - 4.5 + 3 - 1, 4 + 4.5 + 2},
    "perWord" -> Map[Counts, results, {2}],
    "matches" -> Table[Count[Flatten[t, 1], expected], {t, results}],
    "oldNextHighLow" -> Flatten[heldRun, 1],
    "illustrativeSlackNs" -> 3.6 + 10 - (18 + 29 + 5.8 + 9.4 + 2)|>
]
