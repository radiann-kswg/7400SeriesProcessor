(* D49 separate candidate. Settled logic only. Compare with the operation specification. *)
Module[{tx, rx, tick, pins, check, rows, bad, bypass, noStop, histories, stale, rc, delay, v50, earlyWI},
 tx[r_, a_, t_] := Module[{i = 1 - r a}, 1 - (1 - (1 - i) (1 - t))];
 rx[y_, cable_, run_] := 1 - (1 - (1 - (1 - y cable)) (1 - run));
 tick[{q1_, q2_}, p_] := {p, p q1};
 pins[{r_, a_, t_, run_, c_, s_, w_, b_}] := Module[{y, p, enable, pw, we},
   y = tx[r, a, t]; p = rx[y, c, run]; enable = s p;
   pw = 1 - w enable; we = Max[pw, b, 1 - r a];
   {y, p, pw, we}];
 rows = Tuples[{0, 1}, 8];
 check[x_] := Module[{ok, pulse},
   ok = Take[x, 5] === {1, 1, 0, 0, 1};
   pulse = ok && x[[6;;7]] === {1, 1};
   pins[x] === {Boole[Take[x, 3] === {1, 1, 0}], Boole[ok],
               Boole[!pulse], Boole[!(pulse && Last[x] == 0)]}];
 bad = Select[rows, !check[#]&];
 bypass = Select[rows, #[[5]] == 0 && Last[pins[ReplacePart[#, 5->1]]] == 0&];
 noStop = Select[rows, #[[4]] == 1 && Last[pins[ReplacePart[#, 4->0]]] == 0&];
 histories = Tuples[{0, 1}, 8];
 stale = Select[histories, Last[Fold[tick, {0, 0}, #]] != Boole[Take[#, -2] === {1, 1}]&];
 rc = 2310 * 50 * 10^-3 Log[(5.25 - .00231)/(.5 - .00231)];
 v50 = .00231 + (5.25 - .00231) Exp[-50/115.5];
 earlyWI = pins[{1, 1, 0, 0, Boole[v50 > 2.1], 1, 1, 0}];
 delay = {4.465 * .9 Log[3.80/1.405], 4.935 * 1.11 Log[(5.25-.335)/(.5-.335)]};
 <|"pass" -> (bad === {} && stale === {} && Length[bypass] == Length[noStop] == 1 &&
              earlyWI === {1, 1, 0, 0}), "rxVAt50ns" -> v50, "earlyWI" -> earlyWI,
   "cases" -> Length[rows], "mismatch" -> Take[bad, UpTo[1]], "histories" -> Length[histories],
   "stale" -> Length[stale], "openReadsHigh" -> bypass, "ignoreRun" -> noStop,
   "breakNs" -> rc, "releaseUs" -> delay|>
]
