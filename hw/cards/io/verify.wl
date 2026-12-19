(* Port 8: settled output, DC margins in mA and conditional delays in ns.
   Values and load assumptions are listed in DESIGN.md sections 5 and 6. *)
Module[{step, z, cases, errors, cn, fn, end, skew, ir, release, checks},
  step[{q_, before_, now_, data_, oe_}] := With[
    {next = If[before == 0 && now == 1, data, q]},
    {next, If[oe == 0, next, z]}];
  cases = Tuples[{Range[0, 1], Range[0, 1], Range[0, 1], Range[0, 1], Range[0, 1]}];
  errors = Select[cases, Function[row, With[{out = step[row]},
    out[[1]] != If[row[[{2, 3}]] == {0, 1}, row[[4]], row[[1]]] ||
      out[[2]] =!= If[Last[row] == 1, z, First[out]]]]];
  cn = {20, 1} - {10, 250/1000} - {2, 50/1000};
  fn = {24, 3} - {164/10, 480/1000} - {6/10 + 1/10 + 525/950, 40/1000};
  end = {27/10 + 1, 8 + 13};
  skew = 3 + First[end] - 58/10;
  ir = 94/10 + Max[51 + 35, 11 + 86/10] + 55 + {18, 10};
  release = Last[ir] + 44 + 45/10 + 15;
  checks = {errors === {}, cn == {8, 7/10}, Min[fn] > 0,
    skew > 0, skew - 1 < 0, release == 2239/10, 10 < 114/10};
  <|"pass" -> And @@ checks, "bitCases" -> Length[cases], "cn" -> N[cn],
    "ir11" -> N[fn], "releaseRange" -> N[end], "aligned" -> N[skew],
    "adverse1ns" -> N[skew - 1], "pckToIR" -> N[ir], "pckToRselHiZ" -> N[release]|>
]
