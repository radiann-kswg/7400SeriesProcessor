(* One permanent open. Each fresh probe must traverse the wire after issue. *)
With[{pre = Resolve[ForAll[{p,x,a,w,c},
  Implies[p<x<a<w && x<c && c<=w, p<c]], Reals],
 post = Resolve[ForAll[{w,e,y,c},
  Implies[w<e<y && w<=c<=e, !(y<c)]], Reals],
 stale = FindInstance[0<x<c<p<a<w<d, {x,c,p,a,w,d}, Integers, 1],
 late = FindInstance[0<p<x<c<a<w<d, {p,x,c,a,w,d}, Integers, 1]},
 <|"pass" -> (pre && post && stale =!= {} && late =!= {}), "pre" -> pre,
 "post" -> post, "stale" -> stale, "allowed" -> late|>]
