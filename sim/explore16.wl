(* 7400sCCP16 proposal. Pin levels match sim/ic74/ic74182.py.
   Compare the three lookahead outputs with the serial carry recurrence. *)
Module[{ripple, parallel, inputs, bad, broken, x, y, hh, cross, ll, result, test},
  ripple[{cn_, p_, g_}] := Rest@FoldList[
    (1 - Last[#2]) + Last[#2] (1 - First[#2]) #1 &, cn, Transpose[{p, g}]];
  parallel[{cn_, p_, g_}] := With[{u = 1 - p, v = 1 - g},
    {Max[v[[1]], u[[1]] cn],
     Max[v[[2]], u[[2]] v[[1]], u[[2]] u[[1]] cn],
     Max[v[[3]], u[[3]] v[[2]], u[[3]] u[[2]] v[[1]], Times @@ u * cn]}];
  inputs = Tuples[{{0, 1}, Tuples[{0, 1}, 3], Tuples[{0, 1}, 3]}];
  bad = Select[inputs, ripple[#] =!= parallel[#] &];
  broken = Select[inputs, ripple[#] =!= ReplacePart[parallel[#], 2 -> 1] &];
  (* Byte operands split into nibbles. No instruction simulator is called. *)
  x = Quotient[Range[0, 65535], 256];
  y = Mod[Range[0, 65535], 256];
  hh = Quotient[x, 16] Quotient[y, 16];
  cross = Quotient[x, 16] Mod[y, 16] + Mod[x, 16] Quotient[y, 16];
  ll = Mod[x, 16] Mod[y, 16];
  result = (16 hh + cross) 16 + ll;
  test = {Length[inputs] == 128, bad === {}, broken =!= {},
    Length[result] == 65536, result === x y, Max[cross] == 450, Max[result] == 65025};
  <|"pass" -> And @@ test, "checks" -> test, "carryCases" -> Length[inputs],
    "carryErrors" -> Length[bad], "C8stuckHigh" -> Length[broken],
    "products" -> Length[result], "maxCross" -> Max[cross], "maxProduct" -> Max[result]|>
]
