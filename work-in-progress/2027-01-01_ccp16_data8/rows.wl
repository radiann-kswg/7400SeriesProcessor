(* Nonzero examples only. Exact rationals, decimal half-up on magnitudes. *)
round8[x_] := Module[{unit = 10^(Floor[Log[10, Abs[x]]] - 7)},
  Sign[x] unit Floor[Abs[x]/unit + 1/2]
];

(* Columns: numerator, denominator, integer tag, signed display, SI exponent,
   visible digit annotation (0 if absent). The tag is specified per example. *)
row[x_, tag_] := Module[{v = Abs[x], sign, prefix, places, scaled, digits, note},
  sign = If[x < 0, "-", ""];
  If[tag && v < 10^8,
    Return[{x, 1, tag, sign <> StringPadLeft[ToString[v], 8, "_"], 0, 0}]
  ];
  prefix = Max[Append[Select[{-3, 0, 3, 6}, 10^# <= v &], -6]];
  scaled = v/10^prefix;
  places = 8 - Max[1, IntegerLength[Floor[scaled]]];
  digits = IntegerString[Floor[scaled 10^places + 1/2], 10, 8];
  note = If[v < 10^-6, IntegerLength[FromDigits[digits]], 0];
  If[places > 0, digits = StringInsert[digits, ".", 9 - places]];
  {Numerator[x], Denominator[x], tag, sign <> digits, prefix, note}
];

(* D39 tests the earlier type examples, before the proposed eight-digit limit. *)
old = {row[1500, True], row[1500 + 1/2, False], row[1500 + 1/2 + 1/2, False],
  row[6000/3, True], row[1501/3, False], row[(7/2) 2, False],
  row[99999999 + 1, True], row[125/10^9, False]};
inputs = {1/3, 3 round8[1/3], 99999999 + 2, 2^32 - 1, 12345678/10^14,
  99999999 10^6, 1/10^13};
proposed = (row[round8[#], False] &) /@ inputs;
negative = {row[-99999999, True], row[-1500, True],
  row[-3001/2, False], row[-1/10^13, False]};
WriteString["stdout", ExportString[{old, proposed, negative}, "RawJSON", "Compact" -> True], "\n"];
