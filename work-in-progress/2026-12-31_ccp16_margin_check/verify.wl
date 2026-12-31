(* Reference margins from absolute edge times, in ns. *)
Module[{base, extra, timing},
 base = {{1355,1304,824,557,416}, {1480,1430,938,618,500}};
 extra = 380 + 2 (95+27);
 timing[t_] := With[{change = t/4, fall = t/2, sample = t, next = t+t/4},
   {fall-70, sample-fall-50, fall-change-10, next-sample-20,
    sample-change-50, next-sample-35, t+fall-(sample+95),
    Table[{n t/1000, Ceiling[n/4]}, {n,{7,16}}]}];
 {Total /@ base + {870,880}, 1500-base-380, 1500-base-extra, timing /@ {2500,5000}}
]
