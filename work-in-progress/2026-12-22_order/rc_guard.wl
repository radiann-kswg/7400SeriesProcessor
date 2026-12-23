(* Evaluate in this folder. Use the same linear power network as hold_step. *)
Get["hold_step.wl"];
Module[{corners,trip,charge,lo,hi,rearm,cut,vars,ok,active,hot,watch,tick,safe,
        miss,system,tt,points,sticky,clockOnly,clear,run,late},
  (* Time in microseconds. Independent analytic step response at all endpoint combinations. *)
  corners=Tuples[{{4653,4747},{.95,1.10},{-.025,.38},{3.84,5.5},{-5,5},{1.2,2.1}}];
  trip[{r_,c_,x_,v_,i_,h_}]:=Module[{u=v+r i/10^6},r c/1000 Log[(u-x)/(u-h)]];
  charge=trip /@ corners;
  {lo,hi}=MinMax[charge];
  rearm=4.747*1.1 Log[5.17/(.38-.353735)];
  cut=hi+.229;
  tt=5+cut+.5; points=Ceiling[tt / 0.05]+1;
  system[load_]:=Module[{j,k,at},
    j=traj[ReplacePart[bad,10->load],5.052,.42];
    at=Min/@j[[All,1;;points]];
    k=FirstPosition[j[[1]],_?(#<5&)];
    {load,at,Table[Min[j[[1,1;;n]]],{n,{101,121,201,211}}],.05 (First[k]-1), First[at]-.010>=5,.05(First[FirstPosition[j[[1]],_?(#<5.010&)]]-1)}];
  vars={active,ok,hot,watch,tick,safe,late};
  clear=ok&&!hot;
  run=active&&safe&&!late&&clear;
  miss=SatisfiabilityCount[run&&hot,vars];
  (* Clock-independent /CLR, PREARM absent throughout the transaction. *)
  sticky=Count[Tuples[{False,True},9],seq_/;Fold[(#1&&!#2)&,True,seq]=!=FreeQ[seq,True]];
  clockOnly=active&&safe&&!late&&ok&&!(hot&&watch);
  <|"cases"->Length[charge],"RCus"->{lo,hi},"maxWEus"->cut,
    "drainUs"->rearm,"completeUs"->tt,"delayBudgetUs"->10.5-cut-.5,
    "loads"->(system /@ {.62,.68,.69,.80}),"miss"->miss,"stickyMismatch"->sticky,
    "bypass"->SatisfiabilityCount[hot&&!watch&&!tick&&clockOnly,vars]|>]
