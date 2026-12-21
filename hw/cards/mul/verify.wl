(* SN74284N: upper nibble, SN74285N: lower nibble. GA = GB = 0.
   Inputs at 5,6,7,4 and 3,2,1,15. Pins 12,11,10,9 in increasing weight order. *)
Module[{rows, word, product, wrongA, wrongY, pinOut, count, rmin, rmax, vmin, tr, sink, ok},
 rows = Tuples[Range[0,15],2];
 word[n_] := Reverse[IntegerDigits[n,2,4]];
 product[a_,b_] := Sum[BitAnd[BitShiftRight[a,i],1] BitAnd[BitShiftRight[b,j],1] 2^(i+j),{i,0,3},{j,0,3}];
 wrongA[a_] := FromDigits[Reverse[word[a][[{2,1,3,4}]]],2];
 wrongY[n_] := FromDigits[Reverse[word[Mod[n,16]][[{4,2,3,1}]]],2];
 pinOut[a_,b_] := 16 Quotient[product[a,b],16] + Mod[product[a,b],16];
 count[f_] := Count[(f@@# != Times@@#)& /@ rows,True];
 ok = {count[pinOut],count[Function[{a,b},16 Quotient[product[wrongA[a],b],16]+Mod[product[a,b],16]]],
   count[Function[{a,b},16 Quotient[product[a,b],16]+wrongY[product[a,b]]]]};
 rmin=2090; rmax=2310;
 vmin=4.75-(40+20)*10^-6 rmax;
 sink=(5.25-.4)/rmin*1000+.6;
 tr=rmax*100*10^-3 Log[(vmin-.4)/(vmin-2)];
 <|"cases"->Length[rows],"errorsNormalA12Y03"->ok,"highV"->vmin,"lowmA"->sink,
 "rcEstimateNs"->tr,"pass"->(ok=={0,64,120} && vmin>2 && sink<12)|>
]
