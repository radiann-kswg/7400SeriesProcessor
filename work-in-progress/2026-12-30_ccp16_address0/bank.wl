Module[{pins, truth, offsets, pass, bad, pairs, near, req, actual, rom},
 pins = Tuples[{0, 1}, 4];
 (* Normalized active-low chip selects, bank 0 H,L then bank 1 H,L. *)
 truth = Flatten[Table[
    {b, p, p == If[b == 0, {0, 0, 1, 1}, {1, 1, 0, 0}],
     FromDigits[Reverse[1 - p], 2] == 3*4^b}, {b, 0, 1}, {p, pins}], 1];
 pass = Count[truth, {_, _, True, True}];
 bad = Count[truth, {_, _, x_, y_} /; x != y];
 offsets = Flatten[Table[{x, y, z}, {x, 0, 1}, {y, 0, 1}, {z, 0, 1}], 2];
 pairs = {16^^aaa, 16^^1555, 16^^2aaa, 16^^3555};
 near = Union[Flatten[Table[BitXor[a, 2^k], {a, pairs}, {k, 0, 12}]]];
 req = Range[0, 16383];
 actual = ReplacePart[req, 1 -> 8192];
 rom = ReplacePart[ConstantArray[16^^9f00, 16384], 1 -> 16^^df00];
 <|"selectCases" -> Length[truth], "accepted" -> pass, "disagreements" -> bad,
   "offsetBitAccepted" -> Count[offsets, {x_, y_, z_} /; x == y == z],
   "neighbors" -> {Length[near], Intersection[near, pairs]},
   "dataPass" -> (rom[[actual + 1]] == ConstantArray[16^^9f00, 16384]),
   "addressPass" -> (req == actual), "cpuFirst" -> First[rom]|>]
