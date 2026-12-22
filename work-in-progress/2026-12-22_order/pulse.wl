Module[{go, spent, invalid, single, stay, rows, drops, mask, both, eq},
rows=Tuples[{False,True},8];
invalid=Count[Map[Apply[And,#]&,rows],True];
go=token&&track&&probe&&fire&&loe&&!pwe&&!used&&!active;
spent=used||active;
single=TautologyQ[Implies[go,!(go/.{active->go,used->spent})]];
stay=TautologyQ[Implies[active||used,spent]];
mask=3*41+30+35+20;
both=Table[With[{i=u/10^6},{u,N[92*24*1000*i],N[3+231*i]}],{u,{35,135,400}}];
eq=Table[{i, N[376/10*(501042/100000-5)/i], N[376/10*(485/100-475/100)/i]}, {i,{409/1000,3365/1000}}];
<|"armCombinations"->Length[rows],"accepted"->invalid,"single"->single,"sticky"->stay,"faultWidthNs"->mask,"uA_mAh_minV"->both,"A_us5_usTTL"->eq|>]
