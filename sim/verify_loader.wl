(* Settled panel, one decision per interval. Key 0: released, 1: WI, 2: conflict.
   States 0..6: LOCK, READ, SELECT, WRITE, PULSE, HOLD, RETURN. *)
Module[{rows, step, check, bad, direct, trace, run, seq, digits, words, addr, result,
        ready, arm, tn, permit, replay, conflict, codes, ff, invalid, count, pairs, misses},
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
      q == 5, If[fresh == 1 && mode == 1, 3, 6],
      mode == 0, 6,
      want == 0 && key == 1 && fresh == 1, 4,
      True, 3];
    up = Boole[q == 5 && n != 0 && fresh == 1];
    loe = Boole[!MemberQ[{2,3,4,5}, n]];
    pwe = Boole[n != 4];
    sw = want Max[running, Boole[n == 1 && key == 0] grantN (1-mode)];
    {n, loe, pwe, up, sw, Boole[key == 0]}];
  (* Proposed 174 outputs 1Q..6Q. Code 011 is unused. Decode next bits separately.
     q state, k key, f previous release, a RUN, g PANEL_OK, b LBUF_n, m WRITE, w want_run. *)
  codes = {0,1,4,5,6,7,2,3};
  ff[{q_,k_,f_,a_,g_,b_,m_,w_}] := Module[
    {c,read,ret,sel,wr,pulse,hold,free,ok},
    c = codes[[q+1]];
    free = k == 0;
    ok = a == 0 && g == 1;
    read = ok && (c == 1 && (m == 0 || w == 1) ||
      MemberQ[{0,2},c] && m == 0 && free && b == 1);
    sel = ok && m == 1 && (c == 1 && w == 0 || c == 4 && b == 1);
    pulse = ok && b == 0 && k == 1 && (c == 6 || c == 5 && f == 1 && m == 1 && w == 0);
    hold = ok && c == 6 && b == 0 && k != 1;
    wr = ok && m == 1 && b == 0 && (c == 4 || c == 5 && !pulse || c == 7 && f == 1);
    ret = ok && (c == 2 && !read || c == 4 && m == 0 ||
      b == 0 && (c == 5 && m == 0 || c == 7 && (m == 0 || f == 0)));
    Boole /@ {sel || wr || pulse || hold, ret || pulse || hold, read || wr || hold,
              pulse, ok && free, read && free && b == 1 && m == 0}];
  check[r_] := Module[{q,k,f,a,g,b,m,w,n,l,p,u,s,z,edit,write,enable,d},
    {q,k,f,a,g,b,m,w} = r;
    {n,l,p,u,s,z} = step[r];
    d = ff[r];
    edit = a == 0 && g == 1 && b == 0;
    write = edit && k == 1 && (q == 4 || (q == 3 && f == 1 && m == 1 && w == 0));
    enable = a == 1 || (g == 1 && b == 1 && m == 0 && k == 0 && MemberQ[{0,1,6},q]);
    p == 1-Boole[write] && l <= p && l >= s && s == w Boole[enable] &&
      u == Boole[edit && q == 5 && f == 1] && (!edit || q != 5 || f == 1 || n == 6) &&
      FromDigits[Take[d,3],2] == codes[[n+1]] && {l,p} == 1-d[[{1,4}]] &&
      d[[5]] == z g (1-a) && d[[6]] == (1-a) Boole[enable] && s == w Max[a,d[[6]]] &&
      (a + (1-g) == 0 || (l == p == 1 && u == 0))];
  bad = Select[rows, !check[#]&];
  invalid = Count[ff[Prepend[#,7]][[{1,2,3,4,6}]]& /@ DeleteDuplicates[Rest /@ rows],
                  {0,0,0,0,0}];
  (* Directly passing the RUN switch would allow resumption during an active write. *)
  direct = Select[rows, #[[4]] == 0 && #[[8]] == 1 && step[#][[3]] == 0 &];
  (* Key, running, good, grantN, mode, want. Feed the previous release back. *)
  seq = {{0,0,1,1,0,0},{0,0,1,1,1,0},{0,0,1,0,1,0},{1,0,1,0,1,0},
         {1,0,1,0,0,1},{0,0,1,0,0,1},{0,0,1,0,0,1},{0,0,1,1,0,1}};
  replay[x_] := Rest[FoldList[step[Join[{First[#1],First[#2],Last[#1]},Rest[#2]]]&, {0,0}, x]];
  trace = replay[seq];
  conflict = replay[ReplacePart[seq, {{6,1}->2, {6,5}->1, {7,5}->1}]];
  run = trace[[All,5]];
  digits = Flatten[Table[4 i+j,{i,0,3},{j,0,3}]];
  words = Fold[Mod[16 #1+#2,65536]&, 0, {1,3,10,5,15,15}];
  addr = FoldList[BitAnd[#1+#2,255]&, 255, {1,-1}];
  (* 193 pin 12 -> 5, 13 -> 4. A low pulse reaches the upper counter only at the limit. *)
  count[{x_,dir_}] := Module[{hi,lo,carryN,borrowN},
    {hi,lo} = QuotientRemainder[x,16];
    carryN = 1-Boole[dir == 1 && lo == 15];
    borrowN = 1-Boole[dir == -1 && lo == 0];
    16 Mod[hi + (1-carryN) - (1-borrowN),16] + Mod[lo+dir,16]];
  pairs = Tuples[{Range[0,255],{-1,1}}];
  misses = Select[pairs, count[#] != Mod[Total[#],256]&];
  result = permit && bad === {} && Length[direct] == 4 && invalid == 192 &&
    misses === {} &&
    conflict[[All,1]] === {1,2,3,4,4,5,6,1} && Total[conflict[[All,4]]] == 0 &&
    trace[[All,1]] === {1,2,3,4,4,5,6,1} && run === {0,0,0,0,0,0,0,1} &&
    trace[[All,4]] === {0,0,0,0,0,0,1,0} && digits === Range[0,15] &&
    words == 16^^A5FF && addr === {255,0,255};
  <|"pass"->result, "permit"->permit, "cases"->Length[rows], "first"->Take[bad, UpTo[1]],
    "directRunHazards"->Length[direct], "example"->Take[direct,UpTo[1]],
    "counter"->Length[pairs], "counterFirst"->Take[misses,UpTo[1]],
    "trace"->trace, "conflict"->conflict, "reserved"->invalid,
    "stateCounts"->BinCounts[First[step[#]]& /@ rows, {0,7,1}]|>
]
