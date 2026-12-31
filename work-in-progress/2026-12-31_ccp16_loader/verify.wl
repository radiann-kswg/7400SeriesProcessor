Module[{bits, spec, gate, unsafe, trials, masks, ref, wrong, probes, incoming,
  delta, orders, bad, write, expected, actual, reserve, results},
 bits = Tuples[{0, 1}, 10];
 spec = Cases[bits, {1, 1, 1, 1, 1, 1, 0, 0, r_, s_} /; r + s == 1];
 gate[x_] := Max[Join[1 - Take[x, 6], x[[7 ;; 8]], {1 - (BitXor @@ Take[x, -2])}]] == 0;
 unsafe[x_] := gate[ReplacePart[x, 8 -> 0]];
 trials = Select[bits, gate];
 masks = 16^^1111 {1, 2, 4, 8};
 ref = 16^^9f00; wrong = 16^^df00;
 probes = BitXor[ref, #] & /@ masks;
 incoming = BitOr[ref, 16^^4000];
 delta = BitXor[wrong, #] & /@ probes;
 orders = Tuples[masks, 4];
 bad = Select[orders, Function[d, And @@ MapThread[Equal, {d, masks}]]];
 (* High & low evidence, actual address, sample equality, WRITE, pending. *)
 write = Tuples[{0, 1}, 6];
 expected = Select[write, Total[#] == 6 &];
 actual = Select[write, Max[1 - #] == 0 &];
 reserve = {16^^aaa, 16^^1555, 16^^2aaa, 16^^3555};
 results = <|"inputs" -> Length[bits], "admitted" -> Length[trials],
   "matching" -> (spec === trials), "ignoreBegin" -> Length[Complement[Select[bits, unsafe], spec]],
   "probeOrders" -> {Length[orders], Length[bad]}, "loosePass" -> (FreeQ[delta, 0] && incoming == wrong),
   "exactPass" -> (delta == masks), "write" -> {Length[write], Length[actual], expected === actual},
   "writes" -> 2 (2^14 - 1 - Length[reserve]) + 3|>;
 results]
