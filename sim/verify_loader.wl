(* Settled panel, one decision per interval. Key 0: released, 1: WI, 2: conflict.
   States 0..6: LOCK, READ, SELECT, WRITE, PULSE, HOLD, RETURN. *)
Module[{rows, step, check, bad, direct, trace, run, seq, digits, words, addr, result,
        ready, arm, tn, permit},
  permit = TautologyQ[Equivalent[Nor[Not[ready && arm],tn],ready && arm && !tn]];
  rows = Tuples[Join[{Range[0, 6], Range[0, 2]}, ConstantArray[{0, 1}, 6]]];
  step[{q_, key_, fresh_, running_, good_, grantN_, mode_, want_}] := Module[
    {n, up, loe, pwe, sw},
    n = Which[
      running == 1 || good == 0, 0,
      q == 0 || q == 6, If[mode == 0 && key == 0 && grantN == 1, 1, q],
      q == 1, If[mode == 1 && want == 0, 2, 1],
      q == 2, If[mode == 0, 6, If[grantN == 0, 3, 2]],
      grantN == 1, 0,
      q == 4, If[key == 1, 4, 5],
      q == 5, If[mode == 1, 3, 6],
      mode == 0, 6,
      want == 0 && key == 1 && fresh == 1, 4,
      True, 3];
    up = Boole[q == 5 && n != 0];
    loe = Boole[!MemberQ[{2,3,4,5}, n]];
    pwe = Boole[n != 4];
    sw = want Max[running, Boole[n == 1 && key == 0] grantN (1-mode)];
    {n, loe, pwe, up, sw}];
  check[r_] := Module[{q,k,f,a,g,b,m,w,n,l,p,u,s,edit,write,enable},
    {q,k,f,a,g,b,m,w} = r;
    {n,l,p,u,s} = step[r];
    edit = a == 0 && g == 1 && b == 0;
    write = edit && k == 1 && (q == 4 || (q == 3 && f == 1 && m == 1 && w == 0));
    enable = a == 1 || (g == 1 && b == 1 && m == 0 && k == 0 && MemberQ[{0,1,6},q]);
    p == 1-Boole[write] && l <= p && l >= s && s == w Boole[enable] &&
      u == Boole[edit && q == 5] && (a + (1-g) == 0 || (l == p == 1 && u == 0))];
  bad = Select[rows, !check[#]&];
  (* Directly passing the RUN switch would allow resumption during an active write. *)
  direct = Select[rows, #[[4]] == 0 && #[[8]] == 1 && step[#][[3]] == 0 &];
  seq = {{0,1,0,1,1,0,0},{0,1,0,1,1,1,0},{0,1,0,1,0,1,0},
         {1,1,0,1,0,1,0},{1,0,0,1,0,0,1},{0,0,0,1,0,0,1},
         {0,1,0,1,0,0,1},{0,1,0,1,1,0,1}};
  trace = Rest[FoldList[step[Prepend[#2, First[#1]]]&, {0}, seq]];
  run = trace[[All,5]];
  digits = Flatten[Table[4 i+j,{i,0,3},{j,0,3}]];
  words = Fold[Mod[16 #1+#2,65536]&, 0, {1,3,10,5,15,15}];
  addr = FoldList[BitAnd[#1+#2,255]&, 255, {1,-1}];
  result = permit && bad === {} && Length[direct] > 0 &&
    trace[[All,1]] === {1,2,3,4,4,5,6,1} && run === {0,0,0,0,0,0,0,1} &&
    trace[[All,4]] === {0,0,0,0,0,0,1,0} && digits === Range[0,15] &&
    words == 16^^A5FF && addr === {255,0,255};
  <|"pass"->result, "permit"->permit, "cases"->Length[rows], "first"->Take[bad, UpTo[1]],
    "directRunHazards"->Length[direct], "example"->Take[direct,UpTo[1]],
    "trace"->trace, "stateCounts"->BinCounts[First[step[#]]& /@ rows, {0,7,1}]|>
]
