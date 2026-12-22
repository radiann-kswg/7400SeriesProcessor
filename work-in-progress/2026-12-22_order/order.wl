Module[{nr,cr,bad,pre,post,checks,drain,vs,rot,miss},
 nr=Table[BitOr[x,256*(255-x)],{x,0,255}];
 cr[v_]:=Mod[v,256]+Quotient[v,256]==255;
 bad=Total[Flatten[Table[Boole[cr[BitXor[v,2^k]]],{v,nr},{k,0,15}]]];
 pre=Resolve[ForAll[{p,t,c,w},Implies[p<t<c<=w,p<c]],Reals];
 post=Resolve[ForAll[{w,e,y,c},Implies[w<=c<=e<y,!(y<c)]],Reals];
 drain=Resolve[ForAll[{w,e,c,d},Implies[w<=c<=e&&1<=d<=4,w<c+d<=e+4]],Reals];
 rot[x_]:=Mod[2 x,2^24]+Quotient[x,2^23];
 miss=Total[Flatten[Table[With[{x=If[BitGet[j,0]==1,2^k,0],y=If[BitGet[j,1]==1,2^k,0],z=If[BitGet[j,2]==1,2^k,0]},Boole[x==y && rot[x]==z]],{k,0,23},{j,1,7}]]];
 vs=N[{(5+45/1000+55/2000)/(1-15/1000),(525/100-55/2000)/(1+15/1000)}];
 checks=Table[With[{x=231 u/1000000}, {u,N[2208 u/1000],N[3+x]}],{u,{25,35,100,135}}];
 <|"miss24"->miss,"pass"->(miss==0 && bad==0 && pre && post && drain && Length[Union[nr]]==256),"bad"->bad,"cases"->4096,"settingBounds"->vs,"mAh_V"->checks|>]
