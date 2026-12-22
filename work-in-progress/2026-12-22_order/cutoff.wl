(* Run beside hold_step.wl. Times 0..10.05 us inclusive, and 10.5 us for comparison. *)
Get["hold_step.wl"];
Module[{rails,case,test,profiles,pick,all,vars,x,y,p,good,miss,fail,history,cut,begin,v,thresh,levels,minimum,alt,limit,wire},
 rails[{c_,e_,r_},prev_] := Module[{net,z,d},
   net=ReplacePart[bad,{10->prev,12->r/1000.,13->c*10.^-6,14->e/1000.}];
   z=traj[net,5.052,prev];
   (* Additional load as a delayed step from the zero state. *)
   d=traj[ReplacePart[net,{8->0.,9->0.,10->.8-prev}],0.,0.];
   Function[k,z[[All,1;;211]] + (Join[ConstantArray[0.,k],Take[#,211-k]]& /@ d)]];
 case[net_,prev_,k_] := With[{z=rails[net,prev][k]},
   Join[Min /@ z[[All,1;;202]],{Min[z[[1]]]}]];
 profiles={{376,50,27.5},{448,50,27.5},{448,35,27.5},{448,35,20},{448,35,15}};
 test=Join[Flatten[Table[case[n,.42,k],{n,profiles},{k,{0,100}}],1],
    Table[case[profiles[[4]],i,0],{i,{0.,.2,.4,.6,.8}}]];
 pick=rails[profiles[[4]],.42];
 all=Table[Min[pick[k][[1,1;;202]]],{k,0,100}];
 minimum[net_,i_]:=With[{z=rails[net,i]},
   Max@Table[5.010+5.052-i*net[[3]]/1000.-Min[z[k][[1,1;;202]]],{k,0,100}]];
 limit=Table[minimum[net,i],{net,profiles[[{1,3,4}]]},{i,{0.,.42,.8}}];
 alt=Table[With[{net=profiles[[j]]},case[net,0.,0]+(start-5.052)],
     {j,{1,3}},{start,{5.065,5.080}}];
 wire=2.31*.1 Log[(5.5-.01155)/(.5-.01155)];
 (* J10 monitor in 7896840, 0..50 C. Static threshold envelope, not a timing guarantee. *)
 thresh[top_,out_] := Module[{f,t=.0125,ref=.0025+5*(5*25+10+60+20*3.2)*10^-6},
   f[{s_,a_,b_,c_,d_,z_}]:=Module[{u=5+s ref,r=top(1+a t),l=9530(1+b t),h=100(1+c t),k=150000(1+d t)},
     ((u k+out h)/(h+k)+z(.004+475*^-9 h k/(h+k)))(1+r/l)+z 475*^-9 r];
   MinMax[f/@Tuples[{-1,1},6]]];
 levels=Table[{r,First[thresh[r,0.]],Last[thresh[r,5.25]],1.2*.01 r*1.0125},{r,{100,150,160,180}}];
 vars={x,y,p}; good=x&&y&&p;
 miss[allow_]:=SatisfiabilityCount[allow&&!good,vars];
 fail[seq_]:=Fold[#1&&And@@#2&,True,seq];
 history=Tuples[Tuples[{False,True},3],3];
 cut=5+4.436+2*.041+.5;
 begin=5.052-.42*.020;
 v=test[[7,1]];
 <|"supply"->test,"us"->cut,"minByDelay"->{Min[all],.05 (First[Ordering[all,1]]-1)},
   "minInitialJ10"->begin+5.010-v,"extraLossMaxmV"->1000(v-5),
   "minimumJ10"->limit,"guardTests"->alt,"openUs"->wire,
   "deadlinePF"->5-(2*.031+2*.041+2*.044+.035),
   "parallelMilliOhm"->Table[1/(1/r3+2/200.+1/35.),{r3,{50,20}}],
   "levels"->levels,
   "faults"->(miss/@{True,x&&y,good}),"commonHigh"->miss[p],
   "history"->{Length[history],Count[history,h_/;fail[h]=!=FreeQ[h,False]]},
   "resetOnly"->Count[history,h_/;And@@Last[h]&&!FreeQ[h,False]]|>]
