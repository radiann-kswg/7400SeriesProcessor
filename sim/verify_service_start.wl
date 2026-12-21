(* D71-D82, after manual release. Settled phase and deadline events.
   0 service, 1 reset request, 2 waiting, 3 READY, 4 request, 5 T0 captured, 6 started,
   7 waiting for reset recovery, 8 latched timeout. *)
Module[{step, rows, errors, mask, unsafe, inputs, path, ok, resetErrors,
        deadlines, retries, retryErrors, retryPath, vStop, lights, ledTrace, inactiveErrors, button, held},
  step[s_,{rstn_,zero_,settled_,read_,sw_,run_,t0n_},expired_:0,fresh_:0] := Which[
    s == 0 || s == 6, s,
    s == 8, If[fresh rstn read == 1 && expired+sw+run+t0n == 0,1,8],
    MemberQ[{1,7},s] && expired == 1, 8,
    rstn == 0, 1 + 6 zero,
    s == 1, 1,
    s == 7 && (zero settled == 0 || run+t0n > 0), 7,
    run == 1, Which[s == 4 && t0n == 0 && zero == 1, 5, s == 5, 5+t0n, True, 2],
    t0n == 1 || zero settled read == 0, 2,
    sw == 0, 3,
    MemberQ[{3,4},s], 4,
    True, 2];
  rows = Tuples[{Range[0,8],Tuples[{0,1},7]}];
  (* Only a stopped, released, initialized PC in READ may arm a new switch request. *)
  errors = Count[Table[With[{s=row[[1]],v=row[[2]],out=step@@row},
    (out == 3) =!= (MemberQ[{2,3,4,5,7},s] && v == {1,1,1,1,0,0,0}) ||
    (out == 8) =!= (s == 8) ||
    (out == 4) =!= (3 <= s <= 4 && v == {1,1,1,1,1,0,0}) ||
    (out == 6 && s != 6) =!= (s == 5 && v[[{1,6,7}]] == {1,1,1}) ||
    (out == 5 && s != 5) =!= (s == 4 && v[[{1,2,6,7}]] == {1,1,1,0})],
    {row,rows}],True];
  resetErrors = Count[Table[step[1,{1,Boole[a==0],1,1,0,0,0}],{a,0,255}],Except[1]];
  (* Expiry takes priority only while the current initialization is pending. *)
  deadlines = Count[Table[With[{s=First[row],v=Last[row]},
                 step[s,v,1] =!= If[MemberQ[{1,7},s],8,step[s,v]]],
                    {row,rows}],True];
  (* D82: after a release in state 8, a press also declares inspection complete.
     Controls: deadline, release seen, retry down. No inspection switch. *)
  retries = Tuples[{Tuples[{0,1},7],{0,1},{0,1},{0,1}}];
  retryErrors = Count[Table[With[{v=r[[1]],controls=Rest[r]},
    step[8,v,r[[2]],r[[3]] r[[4]]] =!= If[controls=={0,1,1} && v[[{1,4,5,6,7}]]=={1,1,0,0,0},1,8]],
    {r,retries}],True];
  (* A separate button cannot act as RESET or affect normal startup. *)
  inactiveErrors = Count[Table[With[{s=First[row],v=Last[row]},
     s != 8 && step[s,v,0,1] =!= step[s,v]],{row,rows}],True];
  lights[s_] := {Boole[s == 3],Boole[s == 8]}; (* Green READY, red INIT ERR. *)
  (* Debounced retry held from the first accepted press through a second timeout.
     Ignore any button history from before the current timeout. *)
  button[{s_,up_},{v_,due_,pressed_}] :=
    {step[s,v,due,up pressed],If[s == 8,1-pressed,0]};
  (* Ordinary active-low write request only. Maintenance writes have their own gate. *)
  mask[s_,pwe_] := If[s == 6,pwe,1];
  unsafe = Select[Tuples[{DeleteCases[Range[0,8],6],{0,1}}],(mask@@#)==0&];
  inputs = {{1,1,1,1,0,0,0},{0,1,0,0,0,0,0},{1,1,1,1,1,0,0},
            {1,1,1,1,0,0,0},{1,1,1,1,1,0,0},{1,1,1,1,1,1,0},{1,1,1,1,1,1,1}};
  path = FoldList[step,1,inputs];
  vStop = First[inputs];
  retryPath = FoldList[step[#1,Sequence@@#2]&,7,
      {{vStop,1},{vStop},{inputs[[2]]},{vStop,0,0},{vStop,0,1},
       {vStop},{inputs[[2]]},{vStop}}];
  held = FoldList[button,{7,0},
      {{vStop,1,1},{vStop,0,1},{vStop,0,0},{vStop,0,1},{inputs[[2]],0,1},
       {vStop,1,1},{vStop,0,1},{vStop,0,1},{vStop,0,0},{vStop,0,1}}][[All,1]];
  ledTrace = lights /@ retryPath;
  ok = inactiveErrors == 0 && (lights /@ Range[0,8]) ===
       ReplacePart[ConstantArray[{0,0},9],{4->{1,0},9->{0,1}}] &&
       held === {7,8,8,8,1,7,8,8,8,8,1} &&
       ledTrace === {{0,0},{0,1},{0,1},{0,1},{0,1},{0,0},{0,0},{0,0},{1,0}} &&
       deadlines == 0 && retryErrors == 0 && retryPath === {7,8,8,8,8,1,1,7,3} &&
       errors == 0 && resetErrors == 0 && unsafe === {} && mask[6,0] == 0 &&
       path === {1,1,7,2,3,4,5,6};
  <|"pass"->ok,"cases"->Length[rows],"errors"->errors,"stalePcErrors"->resetErrors,
    "inactiveErrors"->inactiveErrors,"held"->held,"indicators"->ledTrace,
    "deadlineErrors"->deadlines,"retryCases"->Length[retries],
    "retryErrors"->retryErrors,"retryTrace"->retryPath,"unsafeWrites"->unsafe,"trace"->path|>
]
