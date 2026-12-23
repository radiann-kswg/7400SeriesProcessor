{
(* J10 in volts, time in microseconds. Independent envelope for the dual_monitor study. *)
Module[{bounds,tau,delay,t,vmin,vmax,lag,span,r,at5},
 bounds[top_,out_]:=Module[{f},
   f[{s_,a_,b_,c_,d_,q_}]:=Module[{u=5+s*.003795,k=top(1+a*.0125),
     l=9530(1+b*.0125),h=100(1+c*.0125),j=150000(1+d*.0125)},
     ((u j+out h)/(h+j)+q(.004+475*^-9 h j/(h+j)))(1+k/l)+q 475*^-9 k];
   MinMax[f/@Tuples[{-1,1},6]]];
 vmin=First[bounds[160,0.]]; vmax=Last[bounds[160,5.25]];
 tau[r_]:=.012*1.0125/(1/r+1/9530);
 (* starting 20 mV over threshold, steepness in mV/us *)
 delay[k_]:=With[{u=tau[160]},(t/.FindRoot[t-u(1-Exp[-t/u])==20/k,{t,20/k+u}])-20/k];
 lag=Table[With[{dt=delay[k]+cmp},{k,cmp,dt,vmin-.001 k dt,
      vmin-.001 k (dt+.193)}],{k,{.5,2.,5.}},{cmp,{1.3,2.6}}];
 span=Table[With[{m=5.25-.0275-.009-vmax-i*.0275},{i,1000 m,1000(m-.0275)}],
     {i,{0.,.42,.8}}];
 at5=Table[Count[{22.53526,16.73525,12.42877},lagus_/;Min[lagus,stop]+.193>5],
   {stop,{Infinity,0,4.81}}];
 <|"missed5us"->at5,"trip"->{vmin,vmax},"RC"->tau[160],"step495to510"->tau[160] Log[.15/(5.10-vmax)],
   "lag"->lag,"span"->span,
   "pass"->(lag[[2,1,4]]<5.065 && span[[3,2]]<100 && at5=={3,0,3})|>],
Module[{tests,bad,shared,split,good,states,seq,remember,unsafe,missing,x,y,z,p,branch,hist},
 (* bit = 1 means a physical fault. Substitute any four comparator bits in one bank (including its PF). *)
 states=Tuples[{0,1},4]; good[u_]:=Total[u]==0;
 branch[u_,v_,a_]:={good[Append[Take[u,3],a]],good[v]};
 tests=Tuples[{states,states,{1,2}}];
 bad[common_]:=Select[tests,Function[e,Module[{u=e[[1]],a,b},
    {a,b}=If[e[[3]]==1,{e[[2]],u},{u,e[[2]]}];
    !good[u]&&And@@branch[a,b,If[common,Last[b],Last[a]]]]]];
 shared=bad[True]; split=bad[False];
 unsafe[en_]:=SatisfiabilityCount[en&&(x||y||z||p),{x,y,z,p}];
 missing=unsafe[!(x||y||z)];
 (* observed power and timer input histories, no PREARM after initial grant *)
 seq=Tuples[Tuples[{0,1},3],3];
 remember[s_,skip_]:=Fold[Function[{prev,sample},prev && good[If[skip==={},sample,Delete[sample,skip]]]],True,s];
 hist=Table[Count[seq,s_/;remember[s,j]&&Total[Flatten[s]]>0],{j,{{},1,2}}];
 <|"tests"->Length[tests],"PFshared"->Length[shared],
   "first"->First[shared],"split"->Length[split],"senseBlind"->unsafe[!(y||z||p)],
   "noPF"->missing,"histories"->{Length[seq],hist},
   "pass"->(Length[shared]==1 && split=={} && hist=={0,7,7})|>]

}
