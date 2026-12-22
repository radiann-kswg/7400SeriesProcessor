(* D139〜142 比較案の時間。単位は V、us、kOhm、nF。資料値は hw/elec の CD74HCT132・SN74HCT74・CD74HCT11。
   HCT132 のしきい値は 4.5 V と 5.5 V の表の値を直線でつないだ。4.75〜5.25 V、-40〜85 度の遅延の最大。 *)
Module[{vt,lo,charge,tmo,off,clear,rest,rel,release,pathUsed,pathToken,inhibit,slack,corners,half=20,w=254/100,geo,rs,cs,iv},
 vt[a_,b_][v_]:=a+(b-a)(v-9/2);
 lo={vt[5/10,6/10],vt[12/10,14/10]};
 (* 時間切れ。Codex の rc_guard.md（71f87ac）と同じ広い範囲を使う。R16 4.7k 1%、C10 1n 5% に 0〜50 pF、
    PULSE の H 3.84〜5.5 V・L 0〜0.33 V、漏れ 5 uA、VT+ 1.2〜2.1 V、始まりの電圧 -0.025〜0.38 V *)
 charge[f_,v0_,x_,r_,c_]:=r c Log[(f-v0)/(f-x)];
 rs=47/10{99,101}/100; cs={95/100,110/100}; iv={-5,5}/1000;
 tmo=MinMax[N[charge[#1+#2 #4,#3,#6,#4,#5]&@@@Tuples[{{384/100,55/10},iv,{-25/1000,38/100},rs,cs,{12/10,21/10}}]]];
 off=(41+41+41+35+44+35)/1000;            (* U9 の 3 段、U4、U2 の CLR、U2.5 と U2.6 の出力の差 *)
 clear=N[Min[charge[#1+#2 #3,#5,#5-4/10,#3,#4]&@@@Tuples[{{0,33/100},iv,rs,cs,{12/10,21/10}}]]]; (* VT+ から VT- まで。ヒステリシスの最小 0.4 V *)
 rest=N[Max[charge[#1+#2 #3,55/10,38/100,#3,#4]&@@@Tuples[{{0,33/100},iv,rs,cs}]]];              (* 書込み後、TC が 0.38 V まで下がる時間 *)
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
 <|"timeoutMin"->tmo[[1]],"timeoutMax"->tmo[[2]],"writeEndMax"->tmo[[2]]+N[off],
   "clearWidthMin"->clear,"restTo380mV"->rest,
   "pwrLowToWEhigh"->N[(41+41+35+44)/1000],
   "release{kOhm,pF,us}"->release,"pathUsed"->pathUsed,"pathToken"->pathToken,"inhibitMax"->inhibit,
   "travelUm{m/s,um}"->Table[{v,inhibit v},{v,{.1,1,5}}],
   "tiltMm{deg,{sameRow,diagonal,four}}"->geo|>]
