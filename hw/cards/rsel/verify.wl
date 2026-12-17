(* F, P, SEL_MUL, IN, external (2 means high impedance). *)
Module[{mux, bus, expected, cases, zeroN, wrong, f, p, s, inputs, proof},
 mux[a_, b_, sel_] := (1 - sel) a + sel b;
 bus[a_, b_, sel_, rd_, ext_] :=
   If[rd == 0, mux[a, b, sel], If[ext == 2, 1, ext]];
 expected[a_, b_, sel_, rd_, ext_] :=
   Which[rd == 1, Min[1, ext], sel == 1, b, True, a];
 cases = Select[Tuples[{{0,1},{0,1},{0,1},{0,1},{0,1,2}}],
                #[[4]] == 1 || #[[5]] == 2 &];
 proof = TautologyQ[Equivalent[(!s && f) || (s && p), (s || f) && (!s || p)],
                    {s,f,p}];
 inputs = Range[0,255];
 zeroN[x_] := 1 - Times @@ (1 - IntegerDigits[x,2,8]);
 wrong = Select[inputs, zeroN[BitAnd[#,127]] != Boole[# != 0] &];
 {Length[cases], AllTrue[cases, (bus @@ #) == (expected @@ #) &],
  proof, AllTrue[inputs, zeroN[#] == Boole[# != 0] &],
  wrong == {128}, wrong}
]
