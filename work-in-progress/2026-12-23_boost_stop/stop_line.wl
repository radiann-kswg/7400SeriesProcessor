(* 止める線の検出（U18・Q12・R69）と監視（U17）のしきい値を、check_stop.py と別の書き方で確かめる。
   節点の式を Solve で解き、抵抗・基準電圧・入力電流・Q12 の飽和電圧の端の組み合わせを全部回して最大と最小を取る。
   結果（2026-12-24 午前。R54 910 Ω・R67 360 Ω・R53 120 Ω に、R56 1.5 kΩ・R57 56 Ω・R68 220 Ω）: rise max 4.3306、rise min 4.0908、fall min 4.0397、fall max 4.2892、typ rise 4.2032、typ fall 4.1627、U17 4.4392〜4.7179、
   edge17 1.0466 mA、edge18 1.0582 mA、need17 4.4026 mA、low17 4.5416 mA、can17 6.3087 mA、vneed 4.4217（U17 lo まで 17.5 mV）、TSR low 4.74625。
   トランジスタの駆動（入る電圧 0.90 V、飽和電圧 0.25 V、止める線の電流 12.228 V ÷ 9.5 kΩ）: q11 lo 0.1799 mA（コレクタ ÷ ベース 7.15）、q11 on 0.2672 mA（4.82）、q12 need 2.7363 mA（R72 を足す前は 2.7271）、q12 can 3.1335 mA。
   遅れの掛け直し（2026-12-24 に足した Q13・Q14・R70〜R72）: q14 ratio 4.6770（R72 が 100 kΩ なら 9.95）、q13 ratio 3.5558、floor13 0.3323 V。
   前の値（R54 1 kΩ・R53 130 Ω）では low17 4.191 mA < need17 4.257 mA、edge17 0.952 mA・edge18 0.977 mA（動的インピーダンスの規定の 1 mA より下）だった。
   R56 1 kΩ・R57 33 Ω・R68 330 Ω のままで入る電圧を 0.90 V にすると、q11 lo が負（Q11 が入らない）、q12 can 2.09 mA < need 2.73 mA だった *)
tcr = 100*^-6*35;
ends[x_, t_] := {x (1 - t) (1 - tcr), x (1 + t) (1 + tcr)};
plain[x_, t_] := {x (1 - t), x (1 + t)};
vlo = 2.483 - 0.016; vhi = 2.507 + 0.016; irefmax = 5.2*^-6;
riseEq[v_, vr_, r58_, r59_, r69_, r55_, r56_, ir_] := (v - vr)/r58 == vr/r59 + vr/(r69 + r55 + r56) + ir;
fallEq[v_, vr_, r58_, r59_, r69_, ir_, vce_] := (v - vr)/r58 + (v - vce - vr)/r69 == vr/r59 + ir;
solveRise[args__] := v /. First@Solve[riseEq[v, args], v];
solveFall[args__] := v /. First@Solve[fallEq[v, args], v];
c58 = ends[10000., .01]; c59 = ends[15000., .01]; c69 = ends[1.*^6, .05]; c55 = plain[3300., .01]; c56 = plain[1500., .01];
riseAll = Flatten@Table[solveRise[vr, a, b, c, d, e, ir], {vr, {vlo, vhi}}, {a, c58}, {b, c59}, {c, c69}, {d, c55}, {e, c56}, {ir, {0, irefmax}}];
r67 = plain[360., .05]; r68 = plain[220., .05]; r54 = plain[910., .05]; r53 = plain[120., .05]; r40 = plain[10000., .05];
edge = 0.40/r67[[2]];
first = Min@Flatten@Table[solveFall[vlo, a, b, c, 0, 0], {a, c58}, {b, c59}, {c, c69}];
d18 = 0.5 (0.010 - edge) + 0.0027 Max[0, first - 0.40 - edge*r68[[1]] - vlo];
fallAll = Flatten@Table[solveFall[vr, a, b, c, ir, vce], {vr, {vlo - d18, vhi}}, {a, c58}, {b, c59}, {c, c69}, {ir, {0, irefmax}}, {vce, {0, .25}}];
c51 = ends[10000., .01]; c52 = ends[12100., .01];
monAll = Flatten@Table[vr (1 + a/b) + ir a, {vr, {vlo, vhi}}, {a, c51}, {b, c52}, {ir, {0, irefmax}}];
edge17 = 1.0/r54[[2]];
d17 = (0.5 (0.010 - edge17) + 0.0027 Max[0, Min[monAll] - 1.0 - edge17*r53[[1]] - vlo]) (1 + c51[[1]]/c52[[2]]);
(* 確実な導通: SEC_OK_n を引き切るのに要る陰極の電流 need17 と、基準電圧が下限の個体が陰極を基準電圧より下げずにそれを流せる最低の電圧 vneed *)
need17 = 1.4/r54[[1]] + (5.25/r40[[1]] + 4*^-6)/0.2;
lo17 = Min[monAll] - d17;
vneed = vlo + 1.4 + need17 r53[[2]];
(* トランジスタの駆動（2026-12-24 追加）: Q11 のベースに残る電流を、Q12 が入っていることがある最も低い電圧（fall min）と必ず引く電圧（rise max）で。Q12 を入れ切るのに要る陰極の電流と、流せる電流を、引き始める電圧（rise min）で *)
vbeOn = 0.90; sat = 0.25; r57 = plain[56., .05]; icol = 12.228/9500.; vb = vbeOn + icol*1.1*r57[[2]];
q11[v_] := (v - sat - vb)/c55[[2]] - vb/c56[[1]];
(* 遅れの掛け直し（2026-12-24 追加。Q13・Q14・R70 100 Ω・R71 47 kΩ・R72 47 kΩ）: R72 は Q12 のコレクタの負担に足す。Q14 の コレクタ ÷ ベース は必ず放す電圧（fall min）で、Q13 は 12 V の下限で *)
r70 = plain[100., .05]; r71 = plain[47000., .05]; r72 = plain[47000., .05]; r66 = plain[22000., .05]; v12 = {11.772, 12.228};
icq = (Min[riseAll] - vb)/c55[[1]] + Min[riseAll]/c69[[1]] + Min[riseAll]/r72[[1]];
k14 = (v12[[2]]/r71[[1]])/((Min[fallAll] - sat - vbeOn)/r72[[2]]);
into = 5.25/r66[[1]] + 5.25/c51[[1]]; k13 = into/((v12[[1]] - vbeOn)/r71[[2]]); floor13 = sat + into*r70[[2]];
q12need = vbeOn/r67[[1]] + icq/10; q12can = (Min[riseAll] - vbeOn - vlo)/r68[[2]];
<|"edge17 mA" -> 1000 edge17, "edge18 mA" -> 1000 edge, "rise max" -> Max[riseAll], "rise min" -> Min[riseAll], "fall min" -> Min[fallAll], "fall max" -> Max[fallAll], "d18 mV" -> 1000 d18,
  "typ rise" -> solveRise[2.495, 10000., 15000., 1.*^6, 3300., 1500., 2.*^-6], "typ fall" -> solveFall[2.495, 10000., 15000., 1.*^6, 2.*^-6, .1],
  "U17 raw" -> MinMax[monAll], "d17 mV" -> 1000 d17, "U17 lo" -> lo17, "need17 mA" -> 1000 need17,
  "low17 mA" -> 1000 (lo17 - 1.4 - vlo)/r53[[2]], "can17 mA" -> 1000 (Max[monAll] - 1.4 - vhi)/r53[[2]], "vneed" -> vneed, "margin mV" -> 1000 (lo17 - vneed), "TSR low" -> 5 (1 - .03 - .004 - .006 - .00375) - .015 - .020,
  "q11 lo mA" -> 1000 q11[Min[fallAll]], "q11 on mA" -> 1000 q11[Max[riseAll]], "q11 ratio lo" -> icol/q11[Min[fallAll]], "q12 need mA" -> 1000 q12need, "q12 can mA" -> 1000 q12can,
  "q14 ratio" -> k14, "q13 ratio" -> k13, "floor13" -> floor13|>
