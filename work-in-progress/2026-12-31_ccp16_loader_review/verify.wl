Module[{pairs, stale, clean, mark},
 mark[w_] := 16^^9800 + Mod[w, 2048];
 pairs = Tuples[Range[0, 3], 2];
 stale = Select[pairs, BitOr @@ # == 3 &];
 clean = Select[pairs, Last[#] == 3 &];
 {mark /@ {16^^9f00, 16^^df00}, Length[clean], Complement[stale, clean]}]
