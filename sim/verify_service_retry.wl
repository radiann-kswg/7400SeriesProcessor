(* D65-D67. Boolean acceptance model, after signal settling.
   One key event is one sample of a debounced manual write request. *)
Module[{addr, generated, expected, faults, gated, retry, flags, good,
        restart, resumed, counts, advance, ok, mismatch, first},
  addr = Range[0,255];
  generated = (FromDigits[Join[1-#, #],2]& /@ IntegerDigits[addr,2,8]);
  expected = 256 (255-addr) + addr;
  (* A faulty generator reused for comparison could mask its own fault. *)
  faults = Table[Count[BitXor[generated,2^b]-expected,Except[0]],{b,0,15}];
  gated[{released_,down_,allowed_}] := released down allowed;
  first = Select[Tuples[{0,1},3],gated[#] == 1 &];
  (* D65: prior mismatch, no repair accepted, list confirmed, same address,
     READ settled, LD final, all bits equal. Result: {next count, writes}. *)
  retry[n_,{failed_,repair_,list_,same_,read_,valid_,equal_}] :=
    {n + failed (1-repair) list same read valid equal,0};
  flags = Tuples[{0,1},7];
  good = {1,0,1,1,1,1,1};
  mismatch = Count[Table[retry[255,f] != If[f == good,{256,0},{255,0}],
                         {f,flags}],True];
  (* D67: on fault, service and recovery source confirmation are both needed.
     Clear write count, read count and old key release before restarting. *)
  restart[n_,{fault_,service_,source_}] :=
    If[fault service source == 1,{0,0,0},{256,n,1}];
  resumed = Select[Tuples[{0,1},3],restart[255,#] == {0,0,0}&];
  advance[{w_,r_},event_] := Which[
    event == 0 && w < 256, {w+1,r},
    event == 1 && w == 256 && r < 256, {w,r+1},
    True, {w,r}];
  counts = FoldList[advance,{0,0},Join[ConstantArray[0,255],{1,0},ConstantArray[1,256]]];
  ok = generated === expected && faults === ConstantArray[256,16] &&
    first === {{1,1,1}} && mismatch == 0 &&
    Table[retry[a,good],{a,addr}] === Table[{a+1,0},{a,addr}] &&
    resumed === {{1,1,1}} && Table[restart[a,{1,1,1}],{a,addr}] === ConstantArray[{0,0,0},256] &&
    counts[[257]] === {255,0} && FirstPosition[counts,{256,256}] === {514};
  <|"pass"->ok,"words"->Length[DeleteDuplicates[generated]],"flipsDetected"->Total[faults],
    "writeConditions"->first,"retryCases"->Length[flags],"retryErrors"->mismatch,
    "restartConditions"->resumed,"lastCounts"->Take[counts,-2]|>
]
