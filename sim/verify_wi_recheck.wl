(* Review only. Start with WRITE and a previously released keypad.
   Inputs: F.9, RUN, LBUF_n, WRITE switch, RUN request, WI alone. *)
Module[{valid, samples, pairs, good, pweN, want, errors, missed, old, drop,
        fall, inhibit, first, late, voltage, clk, accepted, other, busy,
        d, states, expected, wrong},
 valid = {1, 0, 0, 1, 0, 1};
 samples = Tuples[{0, 1}, 6];
 pairs = Tuples[samples, 2];
 good[{p_, run_, b_, w_, sw_, wi_}] := p (1-run) (1-b) w (1-sw) wi;
 (* 1Q..3Q = 110. 4Q distinguishes CHECK (0) and PULSE (1).
    1D..4D after either state. Loss forces 0000, cancellation 0100. *)
 d[q_, {p_, run_, b_, w_, sw_, wi_}] := Module[{ok, pulse, hold},
   ok = p (1-run) (1-b);
   pulse = ok wi (q + (1-q) w (1-sw));
   hold = ok q (1-wi);
   {pulse + hold, ok, hold, pulse}];
 expected[{q_, x_}] := Which[
   Take[x,3] =!= {1,0,0}, {0,0,0,0},
   q == 1 && Last[x] == 0, {1,1,1,0},
   q == 1 || x === valid, {1,1,0,1},
   True, {0,1,0,0}];
 states = Tuples[{{0,1}, samples}];
 wrong = Select[states, (d @@ #) =!= expected[#] &];
 pweN[{a_, b_}] := 1 - good[a] Last[d[0,b]] First[b];
 want[x_] := If[x === {valid, valid}, 0, 1];
 errors = Select[pairs, pweN[#] != want[#] &];
 accepted = Count[pweN /@ pairs, 0];
 (* Controls: skip first sample, or keep stale first decision. *)
 missed = Count[pairs, x_ /; 1 - good[Last[x]] != want[x]];
 old = Count[pairs, x_ /; 1 - good[First[x]] != want[x]];
 (* End of a pulse uses WI alone, independent of WRITE and RUN request. *)
 busy[{p_, run_, b_, w_, sw_, wi_}] := p (1-run) (1-b) wi;
 other = Select[samples, busy[#] != Boole[MatchQ[#, {1,0,0,_,_,1}]] &];
 clk = 60000;
 voltage[t_] := .00231 + (5.25 - .00231) Exp[-t/115.5];
 fall = 115.5 Log[(5.25 - .00231)/(.5 - .00231)];
 inhibit = fall + 3*41 + 25 + 44;
 (* If both sampled inputs are still high, a persistent break close to the
    second edge is indistinguishable from an intact line. *)
 drop[t_] := {Boole[t < 0 || voltage[t] > 2.1],
              Boole[t + clk >= inhibit]};
 first = drop[50]; late = drop[50 - clk];
 <|"pass" -> (errors === {} && other === {} && wrong === {} && accepted == 1 &&
    missed == 63 && old == 63 && first === {1,1} && late === {1,0}),
   "pairs" -> Length[pairs], "accepted" -> accepted, "errors" -> Length[errors],
   "transitions" -> Length[states], "wrongD" -> Length[wrong],
   "pulseErrors" -> Length[other], "skipFirst" -> missed, "skipSecond" -> old,
   "rxV50" -> voltage[50], "clearF9ns" -> inhibit,
   "clear174ns" -> inhibit+40, "budgetNs" -> clk-inhibit-40,
   "firstHighClearedBySecond" -> first, "lateHighClearedBySecond" -> late|>
]
