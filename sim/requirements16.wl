(* Arithmetic checks for the requirements, independent of the v0.1 machine.
   B = 2^16, h/l = R1/R0, d = R2. For d > 0 the quotient overflows
   iff (h - d) B + l >= 0. Integer t = h - d has two cases. *)
Module[{b = 2^16, t, l, bounds, div, samples, failures, equalCase,
        partial, words, powInputs, powDomain, checks},
  bounds = {
    Resolve[ForAll[{t, l}, Implies[t >= 0 && 0 <= l < b, t b + l >= 0]], Reals],
    Resolve[ForAll[{t, l}, Implies[t <= -1 && 0 <= l < b, t b + l < 0]], Reals]};
  (* Order of results: R1, R0, R2, C. *)
  div[{h_, l_, d_}] := If[d == 0 || h >= d, {h, l, d, 1},
    {Mod[h b + l, d], Quotient[h b + l, d], d, 0}];
  samples = Tuples[{0, 1, 32767, 32768, 65534, 65535}, 3];
  failures = Select[samples, Function[v,
    With[{n = v[[1]] b + v[[2]], k = v[[3]], out = div[v]},
      If[k == 0 || n >= b k, out =!= Append[v, 1],
        !(out[[4]] == 0 && out[[3]] == k && 0 <= out[[1]] < k &&
          0 <= out[[2]] < b && out[[2]] k + out[[1]] == n)]]]];
  (* Changing >= to > would let this unrepresentable quotient through. *)
  equalCase = Quotient[b (b - 1), b - 1];
  (* 64-bit product using 16-bit limbs. *)
  words = {0, 1, b - 1, b, b^2 + 1, b^4 - 1};
  partial[x_, y_] := Sum[Mod[Quotient[x, b^i], b] Mod[Quotient[y, b^j], b]
    b^(i+j), {i, 0, 3}, {j, 0, 3}];
  (* Exact rational inputs only. Removing factors 2 and 5 tests termination. *)
  powDomain[x_, y_] := AllTrue[{x, y},
    Function[v, With[{q = Denominator[v]}, 2^IntegerExponent[q, 2] 5^IntegerExponent[q, 5] == q]]] &&
    (IntegerQ[y] || (y == 1/2 && x >= 0)) && !(x == 0 && y <= 0);
  powInputs = {{2,-3}, {-2,3}, {2,1/2}, {0,1/2}, {1/4,2}, {0,0}, {0,-1},
    {-4,1/2}, {-8,1/3}, {1/3,2}, {-32,1/5}, {4,-1/2}, {9,3/2}};
  checks = {And @@ bounds, failures === {}, equalCase == b,
    div[{b - 1, 0, b - 1}] === {b - 1, 0, b - 1, 1},
    div[Append[QuotientRemainder[99999999, b], 10000]] === {9999, 9999, 10000, 0},
    Outer[partial, words, words] === Outer[Times, words, words],
    (powDomain @@@ powInputs) === Join[ConstantArray[True, 5], ConstantArray[False, 8]]};
  <|"pass" -> And @@ checks, "checks" -> checks, "division" -> Length[samples],
    "mismatches" -> Length[failures], "overflowAtEquality" -> equalCase,
    "products" -> Length[words]^2, "powDomain" -> Length[powInputs]|>
]
