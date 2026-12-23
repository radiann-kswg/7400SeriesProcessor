(* CE_n is assumed active. power includes the original CE2 and the startup interlock. *)
Module[{a,b,na,nb,rd,power,live,ce,ce2,wr,vars,miss,timing,late,checks},
 vars={a,b,na,nb,rd,power,live};
 ce2[w_]:=power && ((rd && w)||(a && b && live));
 wr[w_]:=ce2[w]&&!w;
 miss[w_]:=SatisfiabilityCount[wr[w]&&!(power&&live&&a&&b),vars];
 ce=na||nb;
 timing={465-30,465-(35+30+35)};
 late=5+4.436+2*.030+.041-.030+.035+.500;
 checks={miss[ce],miss[False],miss[True]};
 <|"rows"->2^Length[vars],"rawWithoutSelect"->SatisfiabilityCount[!ce&&!(a&&b),vars],
 "outsideWindow"->checks,
 "validWrite"->TrueQ[wr[ce]/.{a->True,b->True,na->False,nb->False,power->True,live->True}],
 "read"->TrueQ[ce2[ce]/.{na->True,nb->True,rd->True,power->True}],
 "readHazardNs"->35+30+35, "shortestNs"->timing,"budgetUs"->late,
 "pass"->(checks=={0,0,0} && timing[[1]]>45 && timing[[2]]>50 && late<10.05)|>]

(* d014f19 plus feedback to U7 pin 13. Values in ns, mA and V. *)
Module[{t=500,ff=35,nand=41,ce=10,sel,off,im,rl,rh,open,wr,m,a,b,req,we,track,fire},
 sel=ff+3 nand+ce; off=3 nand+ce;
 rl=4700*.95; rh=4700*1.05;
 im=1000 (5.25/rl+5.25/(47000*.95)+3*10^-6);
 open=-rh*50*10^-3 Log[1-2.4/(4.75-3*10^-6 rh)];
 wr[req_,we_]:=req&&we;
 m=SatisfiabilityCount[wr[req,we]&&!we,{req,we}];
 <|"CEselectNs"->sel,"CEreleaseNs"->off,"readNs"->off+55,
 "selectedMinNs"->t-sel,"normalDriveNs"->t+ff+30,
 "doubleDriveNs"->2t+ff+30,"rcFirstNs"->767.6,
 "feedbackSetupNs"->ff+3*35+15,
 "pullmA"->im,"lowV"->.33+150 (5.25/(47000*.95)+2*10^-6),
 "floatTo2V4ns"->open,"withOldRxUs"->5+4.436+.060+.041-.030+.082+.500,
 "secondPulseIfWEisLow"->m,"beforeFire"->SatisfiabilityCount[track&&!fire&&!we,{track,fire,we}]|>]
