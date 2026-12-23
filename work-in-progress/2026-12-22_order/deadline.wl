(* Time 0 = first break, edge = TICK acceptance. Includes launch to the slower SRAM. *)
Module[{edge,l,d,q,bad,cases,step,end,seq,wrong,late,old,stuck,counts},
  bad=Reduce[l>=0 && d>=0 && q>=0 && Exists[edge,edge<=d && edge+q>=l],{l,d,q},Reals];
  cases=Tuples[{Range[0,8],Range[0,4],Range[0,3]}];
  counts=Table[Count[Tuples[Range[0,4],2],{a_,b_}/;a<=b+i],{i,0,1}];
  step[{a_,b_,c_,e_,f_},x_]:={x,a,b,c,f||(b&&c&&e)};
  end[x_]:=Last[Fold[step,ConstantArray[False,5],x]];
  seq=Tuples[{False,True},9];
  wrong=Select[seq,Function[x,end[Join[x,ConstantArray[False,5]]] =!=
    MemberQ[Partition[x,3,1],{True,True,True}]]];
  late=Table[end[Join[ConstantArray[True,i],ConstantArray[False,5-i]]],{i,0,5}];
  old=Table[!end[ConstantArray[True,i]],{i,0,5}];
  stuck=NestList[Function[s,step[s,!Last[s]]],ConstantArray[False,5],9];
  <|"race"->bad,"cases"->Length[cases],"unsafe"->Count[cases,{a_,b_,c_}/;a<=b+c],
    "secondContact"->Table[Count[cases,{a_,b_,c_}/;a<=b+c&&k<=b+c],{k,7,8}],
    "oldAndLaunch"->counts,"mismatch"->Length[wrong],"sequences"->Length[seq],
    "tie4or5"->Take[late,-2],"prematureClean"->(old[[4]]&&late[[4]]),
    "haltedTickLate"->stuck[[All,5]],"pathNs"->2*44+5*35+15+35,
    "watchMaxNs"->6*1200+35+35+35+44|>]
