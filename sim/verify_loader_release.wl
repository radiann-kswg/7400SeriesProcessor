(* D52-D54 acceptance conditions. No timing, battery or pin model.
   valid means settled SRAM data. press is a new action after comparison. *)
Module[{target = 16^^FF, wanted = 16^^A55A, words, hi, lo, gates, actual,
        expected, eligible, trace, missedHigh, missedLow, retry, rows, hits,
        unsafe, attempts, recheck, interrupt, restored, checks, results, failures},
  words = Range[0, 65535];
  gates = Tuples[{{0, target}, {0, 1}, {0, 1}}];
  expected = {{target, 1, 1, wanted}};
  hi[w_] := 1 - Unitize[Quotient[w, 256] - Quotient[wanted, 256]];
  lo[w_] := 1 - Unitize[Mod[w, 256] - Mod[wanted, 256]];
  eligible[addr_, valid_, press_, word_] :=
    Boole[addr == target] valid press hi[word] lo[word];
  actual = Flatten[Table[
    Append[g, #] & /@ Pick[words, eligible @@ Append[g, words], 1],
    {g, gates}], 1];
  (* A rejected press cannot release the latch when a later read matches. *)
  trace = {eligible[target, 1, 1, 16^^A45A],
           eligible[target, 1, 0, wanted],
           eligible[target, 1, 1, wanted]};
  missedHigh = Total[lo[words] (1 - hi[words])];
  missedLow = Total[hi[words] (1 - lo[words])];
  (* D53: valid is a settled read at the retained address. Safe includes
     STOP/T0 and write protection. A press is a fresh manual retry. *)
  retry[fault_, stored_, valid_, word_, link_, safe_, press_, addr_, data_] :=
    fault stored valid (1 - hi[word] lo[word]) link safe press *
      Boole[addr == target] hi[data] lo[data];
  rows = Tuples[{{0,1},{0,1},{0,1},{wanted,16^^A55B},{0,1},{0,1},{0,1},
                 {0,target},{16^^A55B,wanted}}];
  hits = Select[rows, (retry @@ #) == 1 &];
  unsafe = {1,1,1,16^^A55B,0,1,1,target,wanted};
  (* Broken link, restored but no new action, deliberate retry, key held.
     The completed retry invalidates the old read before a new comparison. *)
  attempts = {retry @@ unsafe, retry @@ ReplacePart[unsafe,{5->1,7->0}],
              retry @@ ReplacePart[unsafe,5->1],
              retry @@ ReplacePart[unsafe,{3->0,5->1,7->0}]};
  recheck = {eligible[target,0,1,wanted], eligible[target,1,1,16^^A55B],
             eligible[target,1,0,wanted], eligible[target,1,1,wanted]};
  (* D54: fault, target and expected word survive. Discard the previous
     read-valid flag. A stale word may remain on the bus after return. *)
  interrupt[record_, reset_, power_] :=
    If[reset == 1 || power == 0, ReplacePart[record,4->0], record];
  restored[{reset_,power_}, old_, settled_, addr_, word_, press_] :=
    Module[{state, sample, allow, expect},
      state = interrupt[{1,target,wanted,1,old},reset,power];
      sample = If[settled == 1, {addr,1,word}, state[[{2,4,5}]]];
      allow = eligible[sample[[1]],sample[[2]],press,sample[[3]]];
      expect = Boole[{settled,addr,word,press} === {1,target,wanted,1}];
      {Take[state,3] === {1,target,wanted} && allow == expect, allow}];
  checks = Tuples[{{{1,1},{0,0},{1,0}}, {wanted,16^^A55B}, {0,1},
                   {0,target}, {wanted,16^^A55B}, {0,1}}];
  results = restored @@@ checks;
  failures = Pick[checks,results[[All,1]],False];
  <|"pass" -> (actual === expected && trace === {0, 0, 1} &&
      failures === {} && Total[results[[All,2]]] == 6 &&
      hits === {{1,1,1,16^^A55B,1,1,1,target,wanted}} &&
      attempts === {0,0,1,0} && recheck === {0,0,0,1} &&
      missedHigh == 255 && missedLow == 255),
    "restoreCases" -> Length[checks], "restoreReleases" -> Total[results[[All,2]]],
    "restoreErrors" -> Length[failures], "firstError" -> Take[failures,UpTo[1]],
    "retryCases" -> Length[rows], "retryAllowed" -> hits,
    "attempts" -> attempts, "releaseAfterRetry" -> recheck,
    "cases" -> Length[words] Length[gates], "eligible" -> actual,
    "earlyPressThenMatchThenPress" -> trace,
    "falseAcceptsWithOneByteOnly" -> {missedHigh, missedLow}|>
]
