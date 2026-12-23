(* 3e55704: static input conflicts, then the wider RC envelope of rc_guard.md. Units V, kOhm, nF, us. *)
Module[{init,pwr,stop,link,hot,v,fresh,mate,safe,u=5.5+.0202,w=3.84-.0202,tmin,tmax},
 v={init,pwr,stop,link,hot}; fresh=link&&pwr&&!hot; mate=link; safe=init&&pwr&&stop&&!hot;
 tmin=9.9*.95 Log[(u-.38)/(u-1.2)];
 tmax=10.1*1.07 Log[(w+.025)/(w-2.1)]+.202+.035;
 <|"PRE_CLR_both_low"->(SatisfiabilityCount[#,v]& /@ {!fresh&&!init,!mate&&!safe,!fresh&&!init&&!mate&&!safe}),
   "minTrip"->tmin,"maxWE"->tmax,"lowLimit"->.33+.0202,
   "timeTo380mV"->10.1*1.07 Log[(5.5202-.3502)/(.38-.3502)],
   "slackAt800mA"->6.115-.5-{6.29,tmax},"tiltPlusTravelMm"->2.54 Tan[5 Degree]+.005*(4.93+.035)|>]
