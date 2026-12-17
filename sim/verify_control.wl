(* 7400sCCP8: SYSTEM.md 4・5 章の制御式を ARCHITECTURE.md 3 章、D30〜32 と照合。
   0/1 は端子の L/H。外部条件は未接続、各位相は整定後。データの演算は Python 側で比較する。 *)
Module[{next, phases, t0n, t2, t3, cases, check, bad, readPin, oldRead, runNext, states,
        steps, runBad, loaderBad, muxStep, muxSteps, assertReset, resetBad, tests},
  next[{q1_, q2_}] := {1 - q2, q1};
  phases = NestList[next, {0, 0}, 4];
  t0n = (Boole[# != {0, 0}] &) /@ phases;
  t2 = (Times @@ # &) /@ phases;
  t3 = ((1 - First[#]) Last[#] &) /@ phases;
  readPin[in_] := 1 - in t0n;

  (* 波形の順は T0, T1, T2, T3, 次の T0。次の命令に依存しない信号のみ末尾を比較する。 *)
  check[{op_, fn_, cy_, z_}] := Module[
    {y, b, mode, cn, mul, inp, aLd, cLd, zLd, g, pcLdN, pcEn, pc, readN,
     wrN, outN, clocks, actual, expected, jump, pulse, edges, labels, diff},
    y[k_] := Boole[op != k];
    b = Mod[op, 2];
    mode = 1 - y[0] y[1];
    cn = {1, 1, 0, 1 - cy, 0, 1, 1, 1}[[1 + Quotient[op, 2]]];
    mul = 1 - y[10] y[11];
    inp = 1 - y[14];
    aLd = y[8] y[9] y[12] y[13] y[15];
    cLd = 1 - (Times @@ (y /@ Range[2, 9]));
    zLd = y[12] y[13] y[15];
    g = Max[y[15], Quotient[fn, 8]];
    pcLdN = 1 - (1 - g) {1, z, 1 - z, cy, 1 - cy, 0, 0, 0}[[1 + Mod[fn, 8]]];
    pcEn = 1 - (1 - y[15]) Quotient[fn, 8];
    (* PC=FF からの順送り、分岐先 35h、停止を区別する。 *)
    pc = If[pcLdN == 0, 53, Mod[255 + pcEn, 256]];
    readN = readPin[inp];
    wrN = 1 - (1 - y[12]) t2;
    outN = 1 - (1 - y[13]) t2;
    clocks = (1 - # t3 &) /@ {1, aLd, cLd, zLd};
    edges = (Flatten[Position[Differences[#], 1]] &) /@ clocks;
    actual = {b, mode, cn, mul, inp, readN, wrN, outN, edges, pcLdN, pcEn, pc,
              AllTrue[clocks, MemberQ[{{1, 1, 1, 0, 1}, {1, 1, 1, 1, 1}}, #] &],
              Max[(1 - inp) + (1 - readN)] <= 1, Min[wrN + outN] >= 1};

    (* 独立した期待値。4 は T3 → T0 の縁。 *)
    jump = op == 15 && Switch[fn, 0, True, 1, z == 1, 2, z == 0, 3, cy == 1, 4, cy == 0, _, False];
    pulse[write_] := If[write, {1, 1, 0, 1, 1}, {1, 1, 1, 1, 1}];
    expected = {Boole[OddQ[op]], Boole[op < 2],
      Which[4 <= op <= 5 || 8 <= op <= 9, 0, 6 <= op <= 7, 1 - cy, True, 1],
      Boole[10 <= op <= 11], Boole[op == 14],
      If[op == 14, {1, 0, 0, 0, 1}, {1, 1, 1, 1, 1}], pulse[op == 12], pulse[op == 13],
      {{4}, If[op <= 7 || MemberQ[{10, 11, 14}, op], {4}, {}],
       If[2 <= op <= 9, {4}, {}], If[op <= 11 || op == 14, {4}, {}]},
      Boole[!jump], Boole[op != 15 || fn < 8],
      Which[jump, 53, op == 15 && fn >= 8, 255, True, 0], True, True, True};
    labels = {"BSEL", "M", "CN_n", "SEL_MUL", "IN", "INRD_n", "WR_n", "OSTB_n",
              "PCK/ACK/CCK/ZCK", "PC_LD_n", "PC_EN", "PC", "clock levels", "R bus", "writes"};
    diff = MapThread[If[#2 === #3, Nothing, {#1, #2, #3}] &, {labels, actual, expected}];
    If[diff === {}, Nothing, {{op, fn, cy, z}, diff}]
  ];
  cases = Tuples[{Range[0, 15], Range[0, 15], {0, 1}, {0, 1}}];
  bad = check /@ cases;
  oldRead = 1 - (1 - t0n); (* 旧信号辞書の IN 命令。余分な反転を検出できるか調べる。 *)

  (* D34・D40。RUNSYNC は停止中か T3 終端でだけ切り替わる。A はリセット対象外。 *)
  states = {{0, {0, 0}}, {1, {0, 0}}, {1, {1, 0}}, {1, {1, 1}}, {1, {0, 1}}};
  runNext[{run_, q_}, sw_] := {If[run == 0 || q == {0, 1}, sw, run],
                               If[run == 1, next[q], {0, 0}]};
  steps = Table[runNext[state, sw], {state, states}, {sw, 0, 1}];
  runBad = steps =!= (states[[#]] & /@ {{1, 2}, {3, 3}, {4, 4}, {5, 5}, {1, 2}});
  (* PH-HOLD の 4 回路は SEL を共用。J と K_n は同じ値を入れると D 入力になる。 *)
  muxStep[{run_, {q1_, q2_}}, sw_] := Module[{t3n, en, d1, d2, j, kn},
    t3n = 1 - (1 - q1) q2;
    en = 1 - run t3n;
    {d1, d2, j, kn} = (1 - en) {1 - q2, q1, 0, 1} + en {0, 0, sw, sw};
    {(1 - run) j + run kn, {d1, d2}}
  ];
  muxSteps = Table[muxStep[state, sw], {state, states}, {sw, 0, 1}];
  loaderBad = Select[Tuples[{states, {0, 1}, {0, 1}}],
    Function[row, Module[{run, q, write, wi, loeN, pweN},
      {{run, q}, write, wi} = row;
      loeN = 1 - (1 - run) write;
      pweN = 1 - (1 - loeN) wi;
      {loeN, pweN} =!= If[run == 0 && q == {0, 0} && write == 1, {0, 1 - wi}, {1, 1}]
    ]]];
  (* 非同期クリアとフラグのプリセットを仮定。T3 途中のリセットで ACK が
     立ち上がり得るため A の値は判定しない。解除後の最初の CK4 まで確認する。 *)
  assertReset[{run_, q_}, pc_, cq_, zq_, sw_] := Module[
    {rstN = 0, stopped, pcAfter, flagsAfter},
    stopped = {run rstN, q rstN};
    pcAfter = pc rstN;
    flagsAfter = 1 - (1 - {cq, zq}) rstN;
    {stopped, pcAfter, 1 - flagsAfter, runNext[stopped, sw]} ===
      {First[states], 0, {0, 0}, {sw, {0, 0}}}
  ];
  resetBad = Select[Tuples[{states, {0, 255}, {0, 1}, {0, 1}, {0, 1}}],
    !TrueQ[assertReset @@ #] &];

  tests = {phases === {{0, 0}, {1, 0}, {1, 1}, {0, 1}, {0, 0}},
           Length[cases] == 1024 && bad === {}, !runBad, muxSteps === steps, loaderBad === {}, resetBad === {},
           oldRead === {0, 1, 1, 1, 0} && oldRead =!= readPin[1]};
  <|"pass" -> And @@ tests, "tests" -> tests, "cases" -> Length[cases],
    "mismatches" -> Length[bad], "first" -> Take[bad, UpTo[1]],
    "INRD_n" -> readPin[1], "oldINRD_n" -> oldRead,
    "runNext" -> steps, "phaseHold" -> (muxSteps === steps), "loaderFailures" -> loaderBad, "resetFailures" -> resetBad|>
]
