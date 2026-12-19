(* 7400sCCP8, D48 port 8. Settled T0, T1, T2, T3, T0 only. *)
Module[{y0, eq, seq, check, rows, bad, wrong, first, ok},
  (* F138 / ALS138A Y0 with active-low G2B grounded and G2A driven by the strobe. *)
  y0[a_, b_, c_, g1_, g2a_] := 1 - (1 - a) (1 - b) (1 - c) g1 (1 - g2a);
  eq = TautologyQ[Equivalent[
    Not[And[hi, Not[strobe], Not[c], Not[b], Not[a]]],
    Or[Not[hi], strobe, c, b, a]]];
  seq = {{0, 0}, {1, 0}, {1, 1}, {0, 1}, {0, 0}};
  check[{op_, fn_}, stuck_] := Module[
    {hi, c, b, a, rd, wr, ien, clk, trace, expected, rise, active},
    {hi, c, b, a} = IntegerDigits[fn, 2, 4];
    If[stuck, hi = 1];
    rd = 1 - Boole[op == 14] (Max /@ seq);
    wr = 1 - Boole[op == 13] (Times @@@ seq);
    ien = y0[a, b, c, hi, rd];
    clk = y0[a, b, c, hi, wr];
    rise = Flatten[Position[Differences[clk], 1]];
    active = Boole[op != 14] + (1 - ien);
    trace = {ien, clk, rise, Max[active] <= 1, Min[ien + clk] >= 1};
    expected = {If[{op, fn} == {14, 8}, {1, 0, 0, 0, 1}, {1, 1, 1, 1, 1}],
      If[{op, fn} == {13, 8}, {1, 1, 0, 1, 1}, {1, 1, 1, 1, 1}],
      If[{op, fn} == {13, 8}, {3}, {}], True, True};
    If[trace === expected, Nothing, {{op, fn}, trace, expected}]
  ];
  rows = Tuples[Range[0, 15], 2];
  bad = check[#, False] & /@ rows;
  wrong = check[#, True] & /@ rows;
  first = First /@ wrong;
  ok = eq && Length[rows] == 256 && bad === {} && first === {{13, 0}, {14, 0}};
  <|"pass" -> ok, "cases" -> Length[rows], "mismatches" -> Length[bad],
    "first" -> Take[bad, UpTo[1]], "G1StuckHigh" -> first|>
]
