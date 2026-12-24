(* 書込みの窓の見張り（watch16.py）の別解。時刻を入れず、「どの順番で起きても」の形で全部の状態をたどる。Python の表も式も読み込まない。 *)
(* 状態 = {WEQ, 許可 PWROK, ARM, FAULT, MONO の動作中, T2 の動作中}。イベント = WEQ が変わる・許可が変わる・MONO が終わる・T2 が終わる・解除ボタン *)
nand[x__] := 1 - Min[x];
inh[{w_, p_, a_, f_, m_, t_}] := nand[a, nand[nand[p, 1 - f]]];                      (* INH = NAND(ARM, PERMIT) *)
arm[{w_, p_, a_, f_, m_, t_}] := {w, p, Which[w == 0, 1, nand[nand[p, 1 - f]] == 0, 0, True, a], f, m, t};   (* PRE_n = WEQ、CLR_n = PERMIT *)
fire[old_, new0_] := Module[{new = FixedPoint[arm, new0]}, If[(new[[1]] == 1 && old[[1]] == 0 && inh[new] == 0) || (inh[old] == 1 && inh[new] == 0 && new[[1]] == 1), ReplacePart[new, {5 -> 1, 6 -> 1}], new]];
wen[{w_, p_, a_, f_, m_, t_}] := nand[w, m]; bad[s_] := nand[nand[s[[1]]], nand[s[[5]]], wen[s]];
next[s_] := DeleteCases[{
   {"WEQ", fire[s, ReplacePart[s, 1 -> 1 - s[[1]]]]}, {"許可", fire[s, ReplacePart[s, 2 -> 1 - s[[2]]]]},
   If[s[[5]] == 1, {"MONO の終わり", fire[s, ReplacePart[s, 5 -> 0]]}],
   If[s[[6]] == 1, {"T2 の終わり", fire[s, ReplacePart[s, {6 -> 0, 4 -> Max[s[[4]], bad[s]]}]]}],
   {"解除", fire[s, ReplacePart[s, 4 -> 0]]}}, Null];
start = arm[{0, 0, 0, 0, 0, 0}]; seen = {start}; todo = {start}; edges = {};
While[todo =!= {}, s = First[todo]; todo = Rest[todo]; Do[AppendTo[edges, {s, e[[1]], e[[2]]}]; If[! MemberQ[seen, e[[2]]], AppendTo[seen, e[[2]]]; AppendTo[todo, e[[2]]]], {e, next[s]}]];
begins = Select[edges, wen[#[[1]]] == 1 && wen[#[[3]]] == 0 &];                        (* WE_n が L になる変わり目 *)
ends = Select[edges, wen[#[[1]]] == 0 && wen[#[[3]]] == 1 &];                          (* WE_n が H へ戻る変わり目 *)
{ "届く状態" -> Length[seen], "変わり目" -> Length[edges],
  "WE_n が L になるのは、許可があり、印が無く、WEQ が立ち上がった時だけ（MONO の途中の 2 回目を除く）" -> AllTrue[begins, #[[2]] == "WEQ" && (#[[1, 5]] == 1 || (#[[1, 2]] == 1 && #[[1, 4]] == 0)) &],
  "許可が落ちても、解除を押しても、WE_n は途中で切れない" -> AllTrue[ends, MemberQ[{"WEQ", "MONO の終わり"}, #[[2]]] &],
  "WEQ が H のまま T2 が終わると、必ず印が付く" -> AllTrue[Select[edges, #[[2]] == "T2 の終わり" && #[[1, 1]] == 1 &], #[[3, 4]] == 1 &],
  "許可が戻る・解除を押す変わり目では始まらない" -> NoneTrue[begins, MemberQ[{"許可", "解除"}, #[[2]]] &] }
(* 時間。74x221 の係数 0.602〜0.798、R ±1 %、C ±5 %、足される時間 0〜0.2 us *)
rc[r_, c_] := {602/1000 r 99/100 c 95/100, 798/1000 r 101/100 c 105/100 + 2/10};
{"MONO us" -> N[rc[15/2, 1], 4], "T2 us" -> N[rc[20, 1], 4], "MONO が成り立つ係数" -> N[{38/10/(15/2 99/100 95/100), (10)/(15/2 101/100 105/100)}, 3], "T2 が成り立つ係数" -> N[{10/(20 99/100 95/100), (70 - 2/10)/(20 101/100 105/100)}, 3],
 "容量だけで 20 us 持たせた下がり mV（1480・1430・938・618・500 mA、220 uF）" -> N[{1480, 1430, 938, 618, 500} 20/220, 4]}
