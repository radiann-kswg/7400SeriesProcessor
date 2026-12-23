(* 止める線の検出（U18・Q12・R69）と監視（U17）のしきい値を、check_stop.py と別の書き方で確かめる。
   節点の式を Solve で解き、抵抗・基準電圧・入力電流・Q12 の飽和電圧の端の組み合わせを全部回して最大と最小を取る。
   結果（2026-12-24。R54 910 Ω・R67 360 Ω・R53 120 Ω）: rise max 4.3306、rise min 4.0909、fall min 4.0402、fall max 4.2892、typ rise 4.2032、typ fall 4.1627、U17 4.4392〜4.7179、
   edge17 1.0466 mA、edge18 1.0582 mA、need17 4.4026 mA、low17 4.5416 mA、can17 6.3087 mA、vneed 4.4217（U17 lo まで 17.5 mV）、TSR low 4.74625。
   前の値（R54 1 kΩ・R53 130 Ω）では low17 4.191 mA < need17 4.257 mA、edge17 0.952 mA・edge18 0.977 mA（動的インピーダンスの規定の 1 mA より下）だった *)
tcr = 100*^-6*35;
ends[x_, t_] := {x (1 - t) (1 - tcr), x (1 + t) (1 + tcr)};
plain[x_, t_] := {x (1 - t), x (1 + t)};
vlo = 2.483 - 0.016; vhi = 2.507 + 0.016; irefmax = 5.2*^-6;
riseEq[v_, vr_, r58_, r59_, r69_, r55_, r56_, ir_] := (v - vr)/r58 == vr/r59 + vr/(r69 + r55 + r56) + ir;
fallEq[v_, vr_, r58_, r59_, r69_, ir_, vce_] := (v - vr)/r58 + (v - vce - vr)/r69 == vr/r59 + ir;
solveRise[args__] := v /. First@Solve[riseEq[v, args], v];
solveFall[args__] := v /. First@Solve[fallEq[v, args], v];
c58 = ends[10000., .01]; c59 = ends[15000., .01]; c69 = ends[1.*^6, .05]; c55 = plain[3300., .01]; c56 = plain[1000., .01];
riseAll = Flatten@Table[solveRise[vr, a, b, c, d, e, ir], {vr, {vlo, vhi}}, {a, c58}, {b, c59}, {c, c69}, {d, c55}, {e, c56}, {ir, {0, irefmax}}];
r67 = plain[360., .05]; r68 = plain[330., .05]; r54 = plain[910., .05]; r53 = plain[120., .05]; r40 = plain[10000., .05];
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
<|"edge17 mA" -> 1000 edge17, "edge18 mA" -> 1000 edge, "rise max" -> Max[riseAll], "rise min" -> Min[riseAll], "fall min" -> Min[fallAll], "fall max" -> Max[fallAll], "d18 mV" -> 1000 d18,
  "typ rise" -> solveRise[2.495, 10000., 15000., 1.*^6, 3300., 1000., 2.*^-6], "typ fall" -> solveFall[2.495, 10000., 15000., 1.*^6, 2.*^-6, .1],
  "U17 raw" -> MinMax[monAll], "d17 mV" -> 1000 d17, "U17 lo" -> lo17, "need17 mA" -> 1000 need17,
  "low17 mA" -> 1000 (lo17 - 1.4 - vlo)/r53[[2]], "can17 mA" -> 1000 (Max[monAll] - 1.4 - vhi)/r53[[2]], "vneed" -> vneed, "margin mV" -> 1000 (lo17 - vneed), "TSR low" -> 5 (1 - .03 - .004 - .006 - .00375) - .015 - .020|>
