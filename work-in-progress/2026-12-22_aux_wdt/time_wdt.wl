(* D139〜142 比較案の時間。単位は V、us、kOhm、nF。資料値は hw/elec の CD74HCT132・SN74HCT74・CD74HCT11。
   HCT132 のしきい値は 4.5 V と 5.5 V の表の値を直線でつないだ。4.75〜5.25 V、-40〜85 度の遅延の最大。 *)
Module[{vt,hi,lo,charge,tmo,off,clear,rest,early,rel,release,pathUsed,pathToken,inhibit,slack,corners,half=20,w=254/100,geo},
 vt[a_,b_][v_]:=a+(b-a)(v-9/2);
 hi={vt[12/10,14/10],vt[19/10,21/10]}; lo={vt[5/10,6/10],vt[12/10,14/10]};
 (* 時間切れ。R16 10k 1%、C10 1n 5% に入力容量 0〜20 pF、PULSE の H は VCC より 0〜0.2 V 低い、漏れ 2 uA *)
 charge[v_,d_,i_,r_,c_,x_,v0_:0]:=r c Log[(v-d+i r-v0)/(v-d+i r-x[v])];
 tmo=Table[MinMax[N[charge[#1,#2,#3,#4,#5,x]&@@@Tuples[{{475/100,5,525/100},{0,2/10},{-2,2}/1000,{99,101}/10,{95/100,107/100}}]]],{x,hi}];
 off=(41+41+41+35+44)/1000;               (* U9 の 3 段、U4、U2 の CLR *)
 clear=N[99/10 95/100 Log[21/(21-4)]];     (* VT+ から VT- まで。ヒステリシスの最小 0.4 V *)
 rest=N[101/10 107/100 Log[21/10/(5/100)]];(* 書込み後、TC が 50 mV まで下がる時間 *)
 early=N[Min[charge[#,0,2/1000,99/10,95/100,hi[[1]],5/100]&/@{475/100,525/100}]]; (* 50 mV 残っていた場合 *)
 (* LINK・REQ が離れてから L と判定するまで。漏れ 3 uA、cp は pF *)
 rel[r_,cp_]:=Max[Table[N[r 101/100 cp/1000 Log[(v-3/1000 r)/(lo[[1]][v]-3/1000 r)]],{v,{475/100,525/100}}]];
 release=Table[{r,cp,rel[r,cp]},{r,{5,10}},{cp,{50,100,200}}];
 pathUsed=N[(41+41+44+35+15)/1000];        (* U8 2 段、U2 の PRE、U7 の GO、D の準備 *)
 pathToken=N[(41+41+35+35+44+35+35+15)/1000];(* U8 2 段、HOLD、KEEP、U1 の CLR、ACCEPT、GO、準備 *)
 inhibit=rel[10,200]+N[(41+41)/1000]+pathToken; (* 左端が先に離れ、補助の 2 段を通る。抵抗は 1 本開放 *)
 (* 板の傾き。高さは a x+b y、|a|,|b|<=tan。本接点が離れた時に、検出の 2 か所がまだつながっている最大の差 *)
 slack[det_,t_]:=Max@Table[Module[{q,a,b},q/.LinearOptimization[-q,
    Join[{-t<=a<=t,-t<=b<=t},(q<=a(p[[1]]-#[[1]])+b(p[[2]]-#[[2]]))&/@det],{q,a,b}]],{p,corners}];
 corners=Tuples[{{-half,half},{0,w}}];
 geo=Table[{deg,Round[slack[#,N@Tan[deg Degree]],.001]&/@{{{-half,0},{half,0}},{{-half,0},{half,w}},corners}},{deg,{1,3,5,10}}];
 <|"timeoutMin"->tmo[[1,1]],"timeoutMax"->tmo[[2,2]],"writeEndMax"->tmo[[2,2]]+N[off],
   "clearWidthMin"->clear,"restToReuse"->rest,"timeoutMinAt50mV"->early,
   "pwrLowToWEhigh"->N[(41+41+35+44)/1000],
   "release{kOhm,pF,us}"->release,"pathUsed"->pathUsed,"pathToken"->pathToken,"inhibitMax"->inhibit,
   "travelUm{m/s,um}"->Table[{v,inhibit v},{v,{.1,1,5}}],
   "tiltMm{deg,{sameRow,diagonal,four}}"->geo|>]
