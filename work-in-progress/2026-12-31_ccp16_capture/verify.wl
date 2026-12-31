(* Logic-mode S=1010, critical paths and a late write counterexample. *)
Module[{a, b, cin, p, k, masks, widths, extra},
 masks = Table[p = BitOr[a, 15-b]; k = BitAnd[a,b];
   BitXor[15,p,k] == b, {a,0,15}, {b,0,15}, {cin,0,1}];
 widths = {{200,1000,200,200,1000,1000,200},
           {200,1000,200,200,1000,200}, {200,200,1000,1000,200}, {200,200,1000,200}};
 extra = Table[{8,400}-{7,380}-n {2/5,20}, {n,0,2}];
 {Count[Flatten[masks], True], 5000*19/25-(Total /@ widths),
  IntegerString[NestList[Mod[#+16^^e1e1,65536]&,16^^1e1d,2],16,4],
  extra}
]
