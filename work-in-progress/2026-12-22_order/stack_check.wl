Module[{patterns, writes, rows, count, totals, misses, reentry, sel, gates, powerOn},
 (* Rows are time x byte, 1 means a selected low write. Line 1=WE and 2=CE. *)
 patterns = Tuples[{Range[2], {{1,2},{1},{2}}, Subsets[Range[0,3],{2}]}];
 writes[{line_, bytes_, {a_, b_}}] := Table[
   Times @@ Table[Boole[!(wire == line && MemberQ[bytes,chip] && a < i <= b)],
     {wire,2}],{i,3},{chip,2}];
 rows = writes /@ patterns;
 count[f_] := Count[f /@ rows,True];
 reentry[m_] := MemberQ[Transpose[m], {1,0,1}];
 totals = {Length[rows], count[Last[#]=={1,1}&], count[Total[Flatten[#]]==0&],
           count[reentry],count[Unequal@@Transpose[#]&],count[Min[Flatten[#]]==1&]};
 (* Closing both local enables after invalid overlap. Delay 0 means inhibit in the next state. *)
 misses = Table[count[Function[m,reentry[Table[
   If[i <= lag + 1 || Min[Flatten[Take[m,i-1-lag]]]==1,m[[i]],{0,0}],{i,3}]]]],{lag,0,1}];
 powerOn = Tuples[{0,1},3];
 sel[{a_,b_,f_}] := 1-a b f;
 gates = Count[sel /@ powerOn, 1];
 {totals,misses,gates,totals=={36,18,2,6,24,0} && misses=={0,6} && gates==7}
]
