{Module[{tmin,tmax,ack,release,read,ctrl,mem,maxmem,word,err,set},
 tmin[c_]:=1.5*.99*.95*c; tmax[c_]:=1.5*1.01*(1.05*c+20);
 ack[c_]:=tmin[c]*Log[4.90/4.06]+3+2.7+1-5.8-9.5-20;
 release[c_,m_]:=tmin[m]*Log[3.80/1.4]-(tmax[c]*Log[3.80/1.70]+80+11+8+13)-20;
 read[m_]:=tmax[m]*Log[4.92/.16]+144+44+9.5+20;
 ctrl=c/.First[Solve[ack[c]==0,c]];
 mem=m/.First[Solve[release[ctrl,m]==0,m]];
 maxmem=m/.First[Solve[read[m]==1000,m]];
 set[v_,j_,z_]:=v+(z-BitGet[v,j])*2^j; word[a_]:=256*a+255-a;
 err=Table[Count[Flatten[Table[If[k<8,word[set[a,k,b]],set[word[a],k-8,b]]!=word[a],{a,0,255},{k,r},{b,0,1}]],True],{r,{Range[0,7],Range[8,23]}}];
 {err, {ack[150],release[150,300],read[300]}, {ctrl,mem,maxmem,read[mem]}, {168.4,1000-168.4}}],
Module[{par,miss=0,badTag=0,escape=0,expected,got},
 par[x_]:=Mod[DigitCount[x,2,1],2];
 Do[expected=256*a+255-a;
    Do[got=If[k<8,With[{b=BitXor[a,2^k]},256*b+255-b],BitXor[expected,2^(k-8)]];
       If[par[BitXor[If[k<8,BitXor[a,2^k],a],If[k<8,got,expected]]]==par[BitXor[a,got]],miss++],{k,0,23}];
    If[1-par[BitXor[a,expected]]!=par[BitXor[a,expected]],badTag++];
    If[BitGet[a,0]==BitGet[a,1] && par[expected]==par[BitXor[expected,3]],escape++],{a,0,255}];
 {miss,badTag,escape,420-300*1.5*.99*.95*Log[3.80/1.4]+74.29645933,1000-(720+44+18+9.5+20)}],
 Module[{step,states},
  step[s_,{pulse_,clear_}]:=If[clear==1,0,Min[2,s+pulse]];
  states=Table[Fold[step,0,events],{events,{{{0,0}},{{1,0}},{{1,0},{1,0}},{{1,0},{1,0},{0,1}},{{1,0},{1,0},{0,0}},{{1,0},{1,1}}}}];
  states]}
