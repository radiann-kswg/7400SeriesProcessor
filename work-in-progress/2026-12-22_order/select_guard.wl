Module[{a,b,stuck,fire,grant,tick,taken,permit,write,read,early,short,direct,
 q,i,bad,step,scan,held,complete,rec,vmin,r,c,rc,ton,off,gate,tw},
 permit=fire && grant && tick && !taken;
 write=(permit || a) && (permit || b);
 early=SatisfiabilityCount[write && !permit && !(a && b),{fire,grant,tick,taken,a,b}];
 read=SatisfiabilityCount[write && !fire && !(a && b),{fire,grant,tick,taken,a,b}];
 direct=SatisfiabilityCount[(stuck || (a && b)) && !(a && b),{a,b,stuck}];
 short=Total[Boole[#=={1,1,1}]& /@ DeleteCases[Tuples[{0,1},3],{1,1,1}]];
 step[{q_,bad_},{i_,v_}]:={Min[256,q+1],bad||q!=i||v!=0||q==256};
 scan[wrong_,len_]:=Fold[step,{0,False},Table[{i,Boole[i==wrong]},{i,0,len-1}]];
 rec={scan[-1,256],scan[-1,255],scan[0,256],scan[255,256],scan[-1,257]};
 held=Count[Table[BitXor[i,2^q]!=i,{i,0,255},{q,0,15}],True,2];
 vmin=4.75; c=50*10^-12;
 rc[r_]:=-r*c*Log[1-2.4/(vmin-5*10^-6*r)]*10^9;
 ton=35+41;off=35+2*41+10;gate=35+41+41+41+15;
 tw=500-Max[off,ton+20];
 <|"badStart"->early,"singleRead"->read,"directPinHazard"->direct,
 "falseProof"->short,"scan"->rec,"flips"->held,"releaseNs"->N[rc/@{1050,4935}],
 "fallLimitOhm"->.6/(5.25/(1000*.95)+5*10^-6),"pulseMinNs"->tw,
 "handoffNs"->Max[off,ton+20+rc[1050]],"fireSetupNs"->gate,"slackNs"->250-gate|>]
