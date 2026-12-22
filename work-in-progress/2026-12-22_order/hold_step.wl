(* D134　check_hold.wl の状態方程式に停止直前の J10 電流 prev を追加。
   最悪値候補の 1 点。V、A、Ω、F、H、s。時間刻み 0.05 µs。 *)
traj[{c3_, r3_, cr_, rr_, cl_, rl_, rw_, ir_, il_, ij_, l_, rdc_, cj_, rj_}, v0_, prev_] := Module[{h, w, a, vj0, x0, dt = .05*^-6, xs},
  h = Inverse[{{1/r3 + 1/rr + 1/rw, -1/rw}, {-1/rw, 1/rl + 1/rw}}];
  w = h.{{1/r3, 1/rr, 0, -1, 0, -ir}, {0, 0, 1/rl, 0, 0, -il}};
  a = {(w[[1]] - UnitVector[6, 1])/(r3 c3), (w[[1]] - UnitVector[6, 2])/(rr cr), (w[[2]] - UnitVector[6, 3])/(rl cl),
    (w[[1]] - (rdc + rj) UnitVector[6, 4] - UnitVector[6, 5] + rj ij UnitVector[6, 6])/l, (UnitVector[6, 4] - ij UnitVector[6, 6])/cj, ConstantArray[0., 6]};
  vj0 = v0 - prev rdc; x0 = {v0, v0, v0 - il rw, prev, vj0, 1.};
  xs = With[{m = MatrixExp[a dt]}, NestList[m.# &, x0, 1000]];
  {xs[[All, 5]] + rj (xs[[All, 4]] - ij), xs.w[[1]], xs.w[[2]]}];   (* J10, コイルの手前, 左。0.05 µs おき *)
bad = {376.*^-6, .050, 225.6*^-6, .2, 188.*^-6, .2, .055, .91, 2.03, .6, 7.*^-6, .0275, 376.*^-6, .05};

check[cap_] := Module[{z, j, cross},
  z = traj[ReplacePart[bad, 13 -> cap 10.^-6], 5.052, .4];
  j = z[[1]];
  cross = FirstPosition[j, x_ /; x < 5, Missing["NoCrossing"]];
  {cap, Min[j[[1;;211]]], Min[j[[1;;401]]],
    If[MissingQ[cross], cross, (First[cross] - 1) .05], z[[3,211]]}];
check /@ {376, 448, 544}
