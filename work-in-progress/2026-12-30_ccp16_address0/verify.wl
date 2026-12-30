Module[{w, start, mid, same, bits, ok, grant, bad, count},
 w = Range[0, 65535];
 start = 16^^9800 + Mod[w, 2048];
 mid = 16^^9fff - Mod[w, 2048];
 same[a_, b_] := Count[MapThread[Equal, {a, b}], True];
 bits = Tuples[{False, True}, 6];
 ok = And @@@ bits;
 grant = (Not[Or @@ (Not /@ #)] &) /@ bits;
 bad = (And @@ Most[#] &) /@ bits;
 count = {Count[Select[w, 16^^9800 <= # <= 16^^9fff &], _],
   MinMax[mid], same[Quotient[mid, 256], Quotient[w, 256]],
   same[Mod[mid, 256], Mod[w, 256]], same[Quotient[mid, 256], Quotient[start, 256]],
   same[Mod[mid, 256], Mod[start, 256]], Quotient[100000, {16386, 3, 2}],
   Length[bits], Count[ok, True], ok == grant, Count[MapThread[Unequal, {ok, bad}], True]};
 count
]
