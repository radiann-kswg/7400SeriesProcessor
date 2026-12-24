(* clock16.py の別解。文の仕様から式を書き直して照合する。ファイルの全体を 1 回で評価する。期待する値: {True, 0, {1, 0}, {{{0,0},{1,0},{1,1},{0,1},{0,0}}, 2}, {6, 10, 14, 20, 20, 20, 20, 20}} *)
nand[x__] := Not[And[x]];
nx = Module[{q3n = Or[q1, q2], q2n, wait, hold, h}, q2n = nand[q2, Not[q1]]; wait = Or[q3n, go]; hold = nand[stop, Not[q2n], Not[rs]]; h = nand[wait, hold]; {If[h, q1, Not[q2]], If[h, q2, q1]}];
(* 1. 仕様: q3 で進む合図が無いか、q2 で止まる条件があって RESET が来ていなければ留まる。ほかは 00 → 10 → 11 → 01 → 00 *)
stay = Or[And[Not[q1], Not[q2], Not[go]], And[Not[q1], q2, stop, Not[rs]]]; spec = {If[stay, q1, Not[q2]], If[stay, q2, q1]}; var = {q1, q2, go, stop, rs};
r1 = TautologyQ[Equivalent[nx[[1]], spec[[1]]], var] && TautologyQ[Equivalent[nx[[2]], spec[[2]]], var];
(* 2. 2 bit が同時に変わる組の数 *)
r2 = SatisfiabilityCount[And[Xor[nx[[1]], q1], Xor[nx[[2]], q2]], var];
(* 3. 保持は q3 に入ったのに、配った SCK がまだ H の間に、偽の q0 が出る組の数。139 の許可に Q1_n を入れる前と後 *)
r3 = {SatisfiabilityCount[And[sck, Not[q2], Not[q1], Not[q2]], {q1, q2, sck}], SatisfiabilityCount[And[sck, Not[q2], q1, Not[q1], Not[q2]], {q1, q2, sck}]};
(* 4. 位相の順と、書込みの窓（Q2）の長さ *)
seq = NestList[{Not[#[[2]]], #[[1]]} &, {False, False}, 4]; r4 = {Boole[seq], Total[Boole[seq[[1 ;; 4, 2]]]]};
(* 5. STEP を g 区切りおきに 20 回押したとき、進む位相の数。g = 1〜8 *)
sim[g_] := Module[{ph = {0, 0}, sy = 0, goo = 0, cf = 0, rq = 0, n = 0, in, new}, Do[If[Mod[t - 5, g] == 0 && 5 <= t < 5 + 20 g && cf == 0, rq = 1]; in = rq; new = If[ph == {0, 0} && goo == 0, ph, {1 - ph[[2]], ph[[1]]}];
  If[ph == {0, 0} && new != ph, n++]; {goo, sy, ph} = {sy, in, new}; cf = If[ph == {0, 0} && goo == 1, 1, 0]; If[cf == 1, rq = 0], {t, 0, 400}]; n];
{r1, r2, r3, r4, Table[sim[g], {g, 8}]}
