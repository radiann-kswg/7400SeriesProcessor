(* 止める線の検出（U18・Q12・R69）と監視（U17）のしきい値を、check_stop.py と別の書き方で確かめる。
   節点の式を Solve で解き、抵抗・基準電圧・入力電流・Q12 の飽和電圧の端の組み合わせを全部回して最大と最小を取る。
   結果（2026-12-23）: rise max 4.3306、fall min 4.0400、fall max 4.2892、typ rise 4.2032、typ fall 4.1627、U17 4.4391〜4.7179、TSR low 4.74625 *)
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
edge = 0.40/(390*1.05);
first = Min@Flatten@Table[solveFall[vlo, a, b, c, 0, 0], {a, c58}, {b, c59}, {c, c69}];
d18 = 0.5 (0.010 - edge) + 0.0027 Max[0, first - 0.40 - edge*330*0.95 - vlo];
fallAll = Flatten@Table[solveFall[vr, a, b, c, ir, vce], {vr, {vlo - d18, vhi}}, {a, c58}, {b, c59}, {c, c69}, {ir, {0, irefmax}}, {vce, {0, .25}}];
c51 = ends[10000., .01]; c52 = ends[12100., .01];
monAll = Flatten@Table[vr (1 + a/b) + ir a, {vr, {vlo, vhi}}, {a, c51}, {b, c52}, {ir, {0, irefmax}}];
edge17 = 1.0/(1000*1.05);
d17 = (0.5 (0.010 - edge17) + 0.0027 Max[0, Min[monAll] - 1.0 - edge17*130*0.95 - vlo]) (1 + c51[[1]]/c52[[2]]);
<|"rise max" -> Max[riseAll], "rise min" -> Min[riseAll], "fall min" -> Min[fallAll], "fall max" -> Max[fallAll], "d18 mV" -> 1000 d18,
  "typ rise" -> solveRise[2.495, 10000., 15000., 1.*^6, 3300., 1000., 2.*^-6], "typ fall" -> solveFall[2.495, 10000., 15000., 1.*^6, 2.*^-6, .1],
  "U17 raw" -> MinMax[monAll], "d17 mV" -> 1000 d17, "U17 lo" -> Min[monAll] - d17, "TSR low" -> 5 (1 - .03 - .004 - .006 - .00375) - .015 - .020|>
