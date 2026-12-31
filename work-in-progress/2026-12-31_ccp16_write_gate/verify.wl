(* Separate truth table and time-domain reference, quarter-us bins. *)
Module[{rows, pins, expected, actual, req, old, one, widths},
 rows = Tuples[Prepend[ConstantArray[{0, 1}, 10], Range[0, 3]]];
 pins[z_, c_, h_, b_, g_, k_, m_, r_, s_, e_, ok_] :=
  With[{u = c (1-h) (1-b) (1-g), l = (1-c) h b g k,
        a = Boole[z == 0], d = Boole[z == 1]},
   ok {a r (1-s) (1-e) (u+l (1-m)), d r (1-s) (1-e) u,
       d s (1-r) (1-e) u, a e (1-r) (1-s) l m}];
 expected = {
   Cases[rows, {0,1,0,0,0,_,_,1,0,0,1}|{0,0,1,1,1,1,0,1,0,0,1}],
   Cases[rows, {1,1,0,0,0,_,_,1,0,0,1}],
   Cases[rows, {1,1,0,0,0,_,_,0,1,0,1}],
   Cases[rows, {0,0,1,1,1,1,1,0,0,1,1}]};
 actual = pins @@@ rows;
 req = Table[Boole[t < 10 || 41/4 <= t < 43/4], {t,5,11,1/4}];
 old = req; (* MONO still high throughout *)
 one = FoldList[Times, First[req], Rest[req]];
 widths[x_] := Length /@ Select[Split[x], First[#] == 1 &]/4;
 {Table[Pick[rows, actual[[All,i]], 1], {i,4}] === expected,
  Total[actual], Count[Pick[actual[[All,4]], rows[[All,2]], 1], 1],
  widths[old], widths[one]}
]
