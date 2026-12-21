(* D55 acceptance model, starting with an untrusted recovery record.
   load = completion of program re-registration, pass = valid comparison
   of the current program, release = a fresh manual action.
   States: 0 maintenance, 1 loaded, 2 checked, 3 manual exit accepted.
   Stop at the first exit. State 3 is not a command to run or write. *)
Module[{events, step, rows, paths, exits, blocked, early, late},
  events = {"load","pass","fail","release","lost","run","wi","retry"};
  step[s_, e_] := Which[
    s == 3, 3,
    e == "lost", 0,
    e == "load", 1,
    e == "fail", Min[s,1],
    e == "pass" && s == 1, 2,
    e == "release" && s == 2, 3,
    True, s];
  blocked = And @@ Flatten[Table[step[s,e] == s,
    {s,0,2}, {e,{"run","wi","retry"}}]];
  rows = Tuples[events,4];
  paths = FoldList[step,0,#] & /@ rows;
  exits = (First[FirstPosition[Rest[#],3,{0}]] &) /@ paths;
  early = Flatten[Position[exits,3]];
  late = Flatten[Position[exits,4]];
  <|"pass" -> (blocked && Count[exits,0] == 4071 &&
      Length[early] == 8 && Length[late] == 17 &&
      FoldList[step,0,{"load","pass","fail","release"}] === {0,1,2,1,1} &&
      FoldList[step,0,{"load","pass","lost","release"}] === {0,1,2,0,0} &&
      FoldList[step,0,{"load","release","pass","release"}] === {0,1,1,2,3}),
    "cases" -> Length[rows], "held" -> Count[exits,0],
    "blockedRequests" -> blocked, "at3" -> early, "at4" -> late|>
]
