"""ローダの時刻つきの模型（../2026-12-23_loader/sim_loader.py の Sim と、それを継いだ record_keep.py まで）を、1 本の C に訳して、組ごとに並べて回す。

    python3 -B kernel.py logic                      部品の式を、Python の logic と乱数の入力で比べる
    python3 -B kernel.py same 73|82|72|81 FILE      guard.py の一巡（seeds・all）の記録 FILE（jsonl）と、1 行ずつ比べる
    python3 -B kernel.py same 79s|71s|65s|79 FILE   pin_open.py の記録と比べる
    python3 -B kernel.py seeds 73 FILE 1,3,16       guard.py seeds と同じ試験を回して、同じ形の FILE を作る（まとめは guard.py seeds が FILE を読んで出す）
    python3 -B kernel.py wide 73 FILE 1,2,3         guard.py の一巡を、切る区間 6 つ・前の中身 2 通りに広げて回す（表も出す。FILE には正しく書けた組と、進まず止まった組を除いて書く）
    python3 -B kernel.py near 73 FILE 1,2           書込みの 4 バイトの組ごとに、始まりの 0.1 ms 前から終わりの 0.2 ms 後まで約 60 µs 刻みで切り、0.3 ms か 20 ms で戻す（表と、印なしの誤りの足の一覧）
    python3 -B kernel.py state 73 20                無作為の 20 組で、終わりの状態の全部（線・記憶・EEPROM）を Python と比べる
    python3 -B kernel.py open 79s FILE              pin_open.py と同じ試験を回して、同じ形の FILE を作る（まとめは pin_open.py FILE sum）

模型・配線・場面・判定は元のまま使う。電源を入れてから書込みのスイッチを入れるまでは Python の Sim が動かし（遅れの種と前の中身ごとに 1 回）、その状態を写して続きを C が回す。
GPU（torch の CUDA）があれば NVRTC、無ければ g++ で同じ C を組む。環境には何も足さない。遅れの表と、途中で引く乱数の列も Python から渡すので、事象の順は 1 つずつ同じになる。
ぶつかりの長さは、PD と RQ の線ごとの合計（clash）だけを数える（手 8・9・10。fight_pairs.py が使う）。
見ていないもの: 1 回ごとのぶつかりの最長（fight）、セットアップの余り、線の記録（log・watch）は数えない。ここに無い部品・J12 の先が 2 種類以上つながる線は断る。
入れ物（事象の溜まり・書込みの列）があふれた組は、答えを出さずに Python の元の関数へ回す。
"""
import ctypes, json, os, random, subprocess, sys, tempfile, time
from collections import Counter
from copy import deepcopy
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
import guard as G
import pin_open as P
from joint import MS, WI
from sim_loader import cell, HALF
from check_sdp import UNLOCK

try:
    import torch
    GPU = torch.cuda.is_available()
except ImportError: GPU = False
if "--cpu" in sys.argv: sys.argv.remove("--cpu"); GPU = False

SLOTS, POOL, DRAWS, FAR, OPS, BUS = 128, 1536, 4096, 72, 32, 32      # BUS はぶつかりの長さを数える線（PD と RQ）
# 部品の式。G(k) は足 k の値、U(k)・D(k) は足 k の立上り・立下り、q は記憶（FF は 1 bit ずつ、計数器は 4 bit ずつ）。O(k, x) は出力、Z(k, on, x) は 3 ステート
two = lambda e, *a: " ".join(f"O({y}, {e.format(a=f'G({x})', b=f'G({z})')})" for x, z, y in a)
STD, NOR = ((1, 2, 3), (4, 5, 6), (9, 10, 8), (12, 13, 11)), ((2, 3, 1), (5, 6, 4), (8, 9, 10), (11, 12, 13))
ff = lambda pairs, clk, neg=None: f"if (!G(1)) q = 0; else if (U({clk})) q = " + " | ".join(f"G({d}) << {i}" for i, (d, *_) in enumerate(pairs)) + "; " + " ".join(f"O({y[0]}, q >> {i} & 1)" + (f" O({y[1]}, ~q >> {i} & 1)" if neg else "") for i, (_, *y) in enumerate(pairs))
C = {
    "74x4060": "",
    "74x393": "if (G(2)) q &= ~15u; else if (D(1)) q = q & ~15u | (q + 1 & 15); if (G(12)) q &= 15u; else if (D(13)) q = q & 15u | ((q >> 4) + 1 & 15) << 4; " + " ".join(f"O({p}, q >> {b} & 1)" for b, p in enumerate((3, 4, 5, 6, 11, 10, 9, 8))),
    "74x14": " ".join(f"O({y}, !G({a}))" for a, y in ((1, 2), (3, 4), (5, 6), (9, 8), (11, 10), (13, 12))),
    "74x156": "const u32 i = G(13) + 2 * G(3); " + " ".join(f"Z({y}, G(1) && !G(2) && i == {k}, 0)" for k, y in enumerate((7, 6, 5, 4))) + " ".join(f" Z({y}, !G(15) && !G(14) && i == {k}, 0)" for k, y in enumerate((9, 10, 11, 12))),
    "74x153": "const u32 i = G(14) + 2 * G(2); O(7, !G(1) && (i == 0 ? G(6) : i == 1 ? G(5) : i == 2 ? G(4) : G(3)))",
    "74x174": ff(((3, 2), (4, 5), (6, 7), (11, 10), (13, 12), (14, 15)), 9),
    "74x175": ff(((4, 2, 3), (5, 7, 6), (12, 10, 11), (13, 15, 14)), 9, 1),
    "74x74": "if (!G(1)) q &= ~1u; else if (!G(4)) q |= 1; else if (U(3)) q = q & ~1u | G(2); if (!G(13)) q &= ~2u; else if (!G(10)) q |= 2; else if (U(11)) q = q & ~2u | G(12) << 1; O(5, q & 1) O(6, ~q & 1) O(9, q >> 1 & 1) O(8, ~q >> 1 & 1)",
    "74x273": ff(((3, 2), (4, 5), (7, 6), (8, 9), (13, 12), (14, 15), (17, 16), (18, 19)), 11),
    "74x193": "if (G(14)) q = 0; else if (!G(11)) q = G(15) | G(1) << 1 | G(10) << 2 | G(9) << 3; else if (U(5) && G(4)) q = q + 1 & 15; else if (U(4) && G(5)) q = q - 1 & 15; O(3, q & 1) O(2, q >> 1 & 1) O(6, q >> 2 & 1) O(7, q >> 3 & 1) O(12, !(q == 15 && !G(5))) O(13, !(q == 0 && !G(4)))",
    "74x161": "if (!G(1)) q = 0; else if (U(2)) q = !G(9) ? G(3) | G(4) << 1 | G(5) << 2 | G(6) << 3 : G(7) && G(10) ? q + 1 & 15 : q; O(14, q & 1) O(13, q >> 1 & 1) O(12, q >> 2 & 1) O(11, q >> 3 & 1) O(15, q == 15 && G(10))",
    "74x138": "const u32 i = G(1) + 2 * G(2) + 4 * G(3), e = G(6) && !G(4) && !G(5); " + " ".join(f"O({y}, !(e && i == {k}))" for k, y in enumerate((15, 14, 13, 12, 11, 10, 9, 7))),
    "74x139": " ".join(f"O({y}, !(!G({e}) && G({a}) + 2 * G({b}) == {k}))" for e, a, b, ys in ((1, 2, 3, (4, 5, 6, 7)), (15, 14, 13, (12, 11, 10, 9))) for k, y in enumerate(ys)),
    "74x11": "O(12, G(1) & G(2) & G(13)) O(6, G(3) & G(4) & G(5)) O(8, G(9) & G(10) & G(11))",
    "74x10": "O(12, !(G(1) & G(2) & G(13))) O(6, !(G(3) & G(4) & G(5))) O(8, !(G(9) & G(10) & G(11)))",
    "74x27": "O(12, !(G(1) | G(2) | G(13))) O(6, !(G(3) | G(4) | G(5))) O(8, !(G(9) | G(10) | G(11)))",
    "74x4075": "O(9, G(1) | G(2) | G(8)) O(6, G(3) | G(4) | G(5)) O(10, G(11) | G(12) | G(13))",
    "74x00": two("!({a} & {b})", *STD), "74x132": two("!({a} & {b})", *STD), "74x08": two("{a} & {b}", *STD), "74x32": two("{a} | {b}", *STD), "74x86": two("{a} ^ {b}", *STD), "74x02": two("!({a} | {b})", *NOR),
    "74x20": "O(6, !(G(1) & G(2) & G(4) & G(5))) O(8, !(G(9) & G(10) & G(12) & G(13)))", "74x21": "O(6, G(1) & G(2) & G(4) & G(5)) O(8, G(9) & G(10) & G(12) & G(13))",
    "74x30": "O(8, !(G(1) & G(2) & G(3) & G(4) & G(5) & G(6) & G(11) & G(12)))",
    "74x157": " ".join(f"O({y}, !G(15) && (G(1) ? G({b}) : G({a})))" for a, b, y in ((2, 3, 4), (5, 6, 7), (11, 10, 9), (14, 13, 12))),
    "74x541": "const u32 e = !G(1) && !G(19); " + " ".join(f"Z({20 - a}, e, G({a}))" for a in range(2, 10)),
    "74x540": "const u32 e = !G(1) && !G(19); " + " ".join(f"Z({20 - a}, e, !G({a}))" for a in range(2, 10)),
    "74x688": "O(19, G(1) || ((g ^ g >> 1) & 0x2a954u))",
    "74x259": "const u32 i = G(1) + 2 * G(2) + 4 * G(3), k = G(14) ? 0 : 1u << i; q = (G(15) ? q : 0) & ~k | (G(13) ? k : 0); " + " ".join(f"O({y}, q >> {i} & 1)" for i, y in enumerate((4, 5, 6, 7, 9, 10, 11, 12))),
    "74x151": "const u32 i = G(11) + 2 * G(10) + 4 * G(9), y = !G(7) && (i == 0 ? G(4) : i == 1 ? G(3) : i == 2 ? G(2) : i == 3 ? G(1) : i == 4 ? G(15) : i == 5 ? G(14) : i == 6 ? G(13) : G(12)); O(5, y) O(6, !y)",
}
NIB = {"74x393": 2, "74x193": 1, "74x161": 1}
PARTS = sorted(C)
WIDE = ("LOE_n", "PWE_n", "RUN_SW")
digits = lambda n, *h: n[:2] in h and n[2:].isdigit()


USED = {"74x174": 6, "74x175": 4, "74x4060": 0}                  # 使う記憶の数（ほかは 8 個まで）
def packq(part, q): return sum(x << 4 * i for i, x in enumerate(q[:NIB[part]])) if part in NIB else sum(x << i for i, x in enumerate(q[:USED.get(part, 8)]))


class Form:
    """1 つの形の配線を C にする。state は 1 組の状態（C の struct と同じ並び）。"""
    def __init__(f, s):
        f.nets = sorted(s.v); f.no = {n: i for i, n in enumerate(f.nets)}; f.refs = list(s.ics); f.cno = {r: i for i, r in enumerate(f.refs)}; f.rec = hasattr(s, "rec")
        bad = {p for p, _ in s.ics.values()} - set(C); assert not bad, f"知らない部品: {bad}"; assert "H1" not in s.ics
        f.outs, f.first = [], [0]
        for r, (p, pin) in s.ics.items():
            ys = G.R.K.logic(p, lambda n: 1, list(s.q[r]), ()); f.outs += [(f.cno[r], k, f.no[pin[k]]) for k in ys if pin[k] not in ("NC", "OSC")]; f.first.append(len(f.outs))
        assert len({(c, n) for c, _, n in f.outs}) == len(f.outs), "同じ IC の 2 本の出力が同じ線にある"
        f.groups, f.gfirst = [], [0]
        for n in f.nets:
            g = {}
            for r, k in s.fan.get(n, ()): g[r] = g.get(r, 0) | 1 << k
            f.groups += [(f.cno[r], m) for r, m in g.items()]; f.gfirst.append(len(f.groups))
        f.flags = [(n.startswith("ROW")) | (n in WIDE or digits(n, "LA", "PD")) << 1 | (f.rec and (n in ("PWER_n", "EOE_n", "REC_n") or digits(n, "RQ", "LA"))) << 2 for n in f.nets]
        nn, nc, no = len(f.nets), len(f.refs), len(f.outs)
        f.state = np.dtype([("t", "i4"), ("end", "i4"), ("next64", "i4"), ("pc", "i4"), ("err", "i4"), ("events", "i4"), ("rel", "i4"), ("draw", "i4"), ("seen", "i4", 2), ("nfar", "i4"), ("fart", "i4", FAR), ("farj", "i4", FAR), ("base", "i4"),
                            ("cut", "i4", 4), ("since", "i4", BUS), ("tot", "i4", BUS), ("acc", "i4", BUS), ("on", "u4"), ("keys", "u4"), ("snap", "u4", 12), ("nsnap", "i4"), ("run", "i4"), ("lbuf", "i4"), ("oe", "i4"), ("we", "i4", 2), ("busy", "i4", 4), ("mwe", "i4", 4), ("mbusy", "i4", 4), ("madr", "i4", 4), ("mdq", "i4", 4), ("nload", "i4", 4),
                            ("last", "f8", 4), ("P", "u4", nc), ("q", "u4", nc), ("dv", "u4", nc), ("de", "u4", nc), ("used", "u8", 2), ("head", "u2", SLOTS), ("tail", "u2", SLOTS), ("nxt", "u2", POOL), ("item", "u2", POOL), ("free", "i4"), ("pad", "i4"),
                            ("load", "u2", (4, 3)), ("pend", "u2", (4, 256)), ("cells", "u1", (4, 256)), ("v", "u1", nn), ("stk", "i1", nn), ("nlo", "u1", nn), ("nhi", "u1", nn), ("ext", "u1", nn)], align=True)
        f.go = f.build(nn, nc, no)

    def source(f, nn, nc, no):
        T = {"i4": "int", "u4": "u32", "f8": "double", "u2": "unsigned short", "u1": "unsigned char", "i1": "signed char", "u8": "u64"}; body = ""
        for k, (t, *_) in f.state.fields.items(): b, sh = (t.subdtype or (t, ())); body += f"  {T[b.str[1:]]} {k}{''.join(f'[{x}]' for x in sh)};\n"
        n = f.no; arr = lambda name, ty, xs: f"TAB {ty} {name}[] = {{{', '.join(map(str, xs))}}};\n"
        ua = [next(a for a in range(256) if cell(a) == x) for x, _ in UNLOCK]; ud = [d for _, d in UNLOCK]
        tabs = arr("PART", "unsigned char", [PARTS.index(p) for p in f.parts]) + arr("OCHIP", "unsigned char", [c for c, _, _ in f.outs]) + arr("OPIN", "unsigned char", [k for _, k, _ in f.outs]) + arr("ONET", "unsigned short", [x for *_, x in f.outs]) + arr("OFIRST", "unsigned short", f.first)
        tabs += arr("GCHIP", "unsigned char", [c for c, _ in f.groups]) + arr("GMASK", "u32", [m for _, m in f.groups]) + arr("GFIRST", "unsigned short", f.gfirst) + arr("FLAG", "unsigned char", map(int, f.flags))
        for h, w in (("ROW", 6), ("COL", 4), ("LA", 8), ("PD", 16), ("RQ", 16 if f.rec else 0)): tabs += arr(f"N_{h}", "unsigned short", [n.get(f"{h}{i}" + ("_n" if h == "ROW" else ""), n["VCC"]) for i in range(w)] or [0])
        tabs += arr("BNO", "unsigned char", [int(x[2:]) + 16 * (x[0] == "R") if digits(x, "PD", "RQ") else 255 for x in f.nets])
        one = "".join(f"enum {{ N_{x} = {n[x]} }};\n" for x in ("LOE_n", "PWE_n", "LBUF_n", "RUN_SW", "RUN", "REL_n", "OSC", "ERR", "LOCK") + (("PWER_n", "EOE_n", "CK64") if f.rec else ()) + (("ERRX",) if "ERRX" in n else ()))
        rec = f"enum {{ REC = {int(f.rec)}, N_CE = {n["REC_n"] if f.rec else 0} }};\n" + ("" if f.rec else "enum { N_PWER_n = 0, N_EOE_n = 0, N_CK64 = 0 };\n")
        cases = "\n".join(f"    case {i}: {{ {C[p]} break; }}  // {p}" for i, p in enumerate(PARTS))
        return f"""
#ifdef __CUDACC__
#define FN static __device__
#define IN static __forceinline__ __device__
#define TAB static __constant__ const
#define LOW(x) (__ffsll(x) - 1)
#else
#define FN static
#define IN static inline
#define TAB static const
#define LOW(x) __builtin_ctzll(x)
#endif
typedef unsigned int u32; typedef unsigned long long u64;
enum {{ NN = {nn}, NC = {nc}, NO = {no}, SLOTS = {SLOTS}, POOL = {POOL}, DRAWS = {DRAWS}, FAR = {FAR}, OPS = {OPS}, BUS = {BUS}, HALF = {HALF} }};
struct S {{
{body}}};
{tabs}{one}{rec}TAB unsigned char UA[] = {{{', '.join(map(str, ua))}}};
TAB unsigned char UD[] = {{{', '.join(map(str, ud))}}};
""" + """
#define G(k) (g >> (k) & 1)
#define U(k) (up >> (k) & 1)
#define D(k) (dn >> (k) & 1)
#define O(k, x) { en |= 1u << (k); val |= (u32)((x) ? 1 : 0) << (k); }
#define Z(k, on, x) { if (on) O(k, x) }
FN void logic(const int part, const u32 g, u32 *qp, const u32 up, const u32 dn, u32 *vp, u32 *ep) {
  u32 q = *qp, val = 0, en = 0;
  switch (part) {
""" + cases + """
  }
  *qp = q; *vp = val; *ep = en;
}
struct Ctx { const unsigned char *delay; const u32 *raw; const int *ops; };
IN void far(S *s, int d, int job) { if (s->nfar >= FAR) { s->err |= 1; return; } s->fart[s->nfar] = s->t + d; s->farj[s->nfar++] = job; }   // 並びは積んだ順のまま
IN u32 draw(S *s, const Ctx *c, u32 n, int k) { for (;;) { if (s->draw >= DRAWS) { s->err |= 2; return 0; } u32 r = c->raw[s->draw++] >> (32 - k); if (r < n) return r; } }
IN void push(S *s, const Ctx *c, int o) {
  const int i = s->free; if (i == POOL) { s->err |= 4; return; }
  s->free = s->nxt[i]; s->item[i] = o; s->nxt[i] = POOL;
  const int w = (s->t + c->delay[o]) & (SLOTS - 1);
  if (s->used[w >> 6] >> (w & 63) & 1) s->nxt[s->tail[w]] = i; else { s->head[w] = i; s->used[w >> 6] |= 1ull << (w & 63); }
  s->tail[w] = i;
}
IN void eval(S *s, const Ctx *c, int r, u32 up, u32 dn) {
  u32 q = s->q[r], v, e; logic(PART[r], s->P[r], &q, up, dn, &v, &e); s->q[r] = q;
  for (int o = OFIRST[r]; o < OFIRST[r + 1]; o++) push(s, c, o);
}
IN int settle(S *s, const Ctx *c, int n) {   // 線の値を決め直し、変わったら受ける IC を動かす
  const int x = s->stk[n] >= 0 ? s->stk[n] : s->nlo[n] ? 0 : 1; if (x == s->v[n]) return 0;
  s->v[n] = x;
  for (int i = GFIRST[n]; i < GFIRST[n + 1]; i++) {
    const int r = GCHIP[i]; u32 m = GMASK[i];
    if (s->cut[0] && n == s->cut[1] && r == s->cut[2] && (s->cut[0] == 1 || m == (u32)s->cut[3])) { m &= ~(u32)s->cut[3]; if (!m) continue; }
    s->P[r] = x ? s->P[r] | m : s->P[r] & ~m; eval(s, c, r, x ? m : 0, x ? 0 : m);
  }
  if (s->cut[0] == 2 && n == s->cut[1]) {   // 切って戻した足だけの IC は、並びの最後へ回る
    const int r = s->cut[2]; const u32 m = s->cut[3]; int alone = 1;
    for (int i = GFIRST[n]; i < GFIRST[n + 1]; i++) if (GCHIP[i] == r && GMASK[i] != m) alone = 0;
    if (alone) { s->P[r] = x ? s->P[r] | m : s->P[r] & ~m; eval(s, c, r, x ? m : 0, x ? 0 : m); }
  }
  return 1;
}
IN void bump(S *s, int n) {   // PD・RQ で L と H が一緒に出ている時間
  const int b = BNO[n]; if (b == 255) return; const int x = s->nlo[n] && s->nhi[n];
  if (x && s->since[b] < 0) s->since[b] = s->t; else if (!x && s->since[b] >= 0) { s->tot[b] += s->t - s->since[b]; s->since[b] = -1; }
}
IN int put(S *s, const Ctx *c, int n, int x) {   // 表の外（ext・mem・pmem・rec）が出す値。2 は離す
  const int w = s->ext[n]; if (w == 0) s->nlo[n]--; else if (w == 1) s->nhi[n]--;
  s->ext[n] = x; if (x == 0) s->nlo[n]++; else if (x == 1) s->nhi[n]++; bump(s, n);
  return settle(s, c, n);
}
FN void cols(S *s, const Ctx *c) {
  u32 row = 0, col = 0; for (int i = 0; i < 6; i++) if (!s->v[N_ROW[i]]) row |= 1u << i;
  for (int more = 1; more;) { more = 0; for (int i = 0; i < 24; i++) if (s->keys >> i & 1) { const u32 a = row >> (i >> 2) & 1, b = col >> (i & 3) & 1; if (a != b) { row |= 1u << (i >> 2); col |= 1u << (i & 3); more = 1; } } }
  for (int i = 0; i < 4; i++) { const int x = !(col >> i & 1); if (s->ext[N_COL[i]] != x) put(s, c, N_COL[i], x); }
}
IN int byte(const S *s, const unsigned short *n) { int x = 0; for (int b = 0; b < 8; b++) x |= s->v[n[b]] << b; return x; }
FN void finish(S *s, int i) {
  const int n = s->nload[i]; int hit = n >= 3; for (int k = 0; k < 3 && hit; k++) hit = s->load[i][k] == (UA[k] << 8 | UD[k]);
  if (n > 3) for (int a = 0; a < 256; a++) { if (hit && s->pend[i][a]) s->cells[i][a] = s->pend[i][a] & 255; s->pend[i][a] = 0; }   // 4 つ目からは、番地ごとに最後の値だけを持つ
  s->nload[i] = 0; s->mbusy[i] = 1;
}
FN void memory(S *s, const Ctx *c, int i, int adr, int dq, int we, int oe, int ce) {   // AT28C64B の 1 個。0・1 = 記憶、2・3 = 記録
  const double t = s->t / 1000.0;
  if (s->nload[i] && t - s->last[i] > 150) { finish(s, i); s->busy[i] = (int)(s->last[i] * 1000) + 10150000; const int d = s->busy[i] - s->t; far(s, (d > 0 ? d : 0) + 1, 2); }
  if (s->mbusy[i] && s->t > s->busy[i]) s->mbusy[i] = 0;
  if (s->mbusy[i]) { s->mwe[i] = 1; return; }
  const int low = !we && !ce && oe;
  if (low && s->mwe[i]) { s->madr[i] = adr; s->last[i] = t; }
  else if (!low && !s->mwe[i]) {
    if (oe) { if (s->nload[i] < 3) s->load[i][s->nload[i]] = s->madr[i] << 8 | s->mdq[i]; else s->pend[i][s->madr[i]] = 256 | s->mdq[i]; s->nload[i]++; far(s, 150001, 2); }
    s->last[i] = t;
  }
  s->mwe[i] = !low; s->mdq[i] = dq;
}
FN void record(S *s, const Ctx *c) {
  const int we = s->v[N_PWER_n], oe = s->v[N_EOE_n], ce = s->v[N_CE], adr = byte(s, N_LA); s->seen[1] += s->we[1] && !we; s->we[1] = we;
  for (int i = 0; i < 2; i++) {
    memory(s, c, 2 + i, adr, byte(s, N_RQ + 8 * i), we, oe, ce);
    const int x = s->cells[2 + i][adr] ^ (s->mbusy[2 + i] ? 0xC0 : 0), off = oe || ce || !we;
    for (int b = 0; b < 8; b++) put(s, c, N_RQ[8 * i + b], off ? 2 : x >> b & 1);
  }
}
FN void chips(S *s, const Ctx *c) {   // PD が変わるたびに元の模型は自分を呼び直すが、時刻が同じなので、最後の値を取り直せば同じになる
  const int oe = s->oe, we = s->lbuf == 0 ? s->v[N_PWE_n] | s->v[N_LBUF_n] : 1, adr = byte(s, N_LA); if (we != s->we[0]) s->seen[0] += 1 - we; s->we[0] = we;
  int any = 0;
  for (int i = 0; i < 2; i++) {
    memory(s, c, i, adr, byte(s, N_PD + 8 * i), we, oe, 0);
    const int x = s->cells[i][adr] ^ (s->mbusy[i] ? 0xC0 : 0), off = oe || !we;
    for (int b = 0; b < 8; b++) any |= put(s, c, N_PD[8 * i + b], off ? 2 : x >> b & 1);
  }
  if (any) for (int i = 0; i < 2; i++) if (!s->mbusy[i]) s->mdq[i] = byte(s, N_PD + 8 * i);
  if (REC) record(s, c);
}
FN void pmem(S *s, const Ctx *c) {
  const int want = s->v[N_LOE_n] || s->run;
  if (want != s->lbuf) { s->lbuf = want; s->rel++; if (want) put(s, c, N_LBUF_n, 1); else s->oe = 1; far(s, 800 + draw(s, c, 3501, 12), 4 | want << 3 | s->rel << 4); }
  chips(s, c);
}
IN void after(S *s, const Ctx *c, int n, int moved) {   // 線を動かした後の、線でつながらない部分
  if (moved && FLAG[n] & 1) cols(s, c);
  if (moved && FLAG[n] & 2) pmem(s, c);
  if (FLAG[n] & 4) record(s, c);
}
IN int lamp(const S *s) { return s->v[N_ERR]""" + (" | s->v[N_ERRX]" if "ERRX" in n else "") + """; }
FN int op(S *s, const Ctx *c) {   // 場面の 1 手。0 で終わり
  if (s->pc >= OPS) { s->err |= 16; return 0; }
  const int *o = c->ops + 4 * s->pc; const int a = o[1], b = o[2], x = o[3];
  switch (o[0]) {
    case 0: return 0;
    case 1: s->end = s->t + a; break;                                                                      // 時間を進める
    case 2: s->keys = a; cols(s, c); put(s, c, N_REL_n, b); break;                                         // キー（b は b 接点）
    case 3: { const u32 m = 1u << b; const int n = o[3] >> 1, y = o[3] & 1; const int was = s->v[n]; s->cut[0] = 1; s->cut[1] = n; s->cut[2] = a; s->cut[3] = m;   // 足を切る
              s->P[a] = y ? s->P[a] | m : s->P[a] & ~m; eval(s, c, a, was != y && y ? m : 0, was != y && !y ? m : 0); break; }
    case 4: { const int r = s->cut[2]; const u32 m = s->cut[3]; const int y = s->v[s->cut[1]]; s->cut[0] = 2; s->P[r] = y ? s->P[r] | m : s->P[r] & ~m; eval(s, c, r, y ? m : 0, y ? 0 : m); break; }   // 戻す
    case 5: s->stk[a] = x; after(s, c, a, settle(s, c, a)); break;                                         // 線の固着。-1 で外す
    case 6: { u32 w = 0; for (int i = 0; i < 8; i++) w |= s->v[N_LA[i]] << i; s->snap[3 * s->nsnap] = w;    // 番地・語・計数器を控える
              w = 0; for (int i = 0; i < 16; i++) w |= s->v[N_LD[i]] << i; s->snap[3 * s->nsnap + 1] = w; w = 0; for (int i = 0; i < 8; i++) w |= s->v[N_LC[i]] << i; s->snap[3 * s->nsnap++ + 2] = w; break; }
    case 8: for (int i = 0; i < BUS; i++) { s->tot[i] = s->acc[i] = 0; if (s->since[i] >= 0) s->since[i] = s->t; } break;   // ぶつかりの長さを数え直す
    case 9: s->on = 0; for (int i = 0; i < BUS; i++) { const int d = s->tot[i] + (s->since[i] >= 0 ? s->t - s->since[i] : 0); s->acc[i] += d; if (d > a) s->on |= 1u << i; s->tot[i] = 0; if (s->since[i] >= 0) s->since[i] = s->t; } break;   // 前の 8・9 からの長さを足し、a ns を超えた線を on へ
    case 10: if (!s->on) return 0; break;                                                                  // ぶつかっていなければ終わり
    case 7: if (lamp(s)) return 0; break;                                                                  // 異常の印が出ていたら終わり
  }
  s->pc++; return 1;
}
FN void run(S *s, const Ctx *c, int budget) {
  while (budget-- > 0 && s->pc >= 0) {
    if (s->err) { s->pc = -2; return; }
    // 次の事象: 近い分（部品の遅れ。同じ時刻は積んだ順）と、遠い分。同じ時刻なら遠い分が先に積まれている
    int near = 0x7fffffff, f = -1, ft = 0x7fffffff;
    { const int w = s->t & 63, h = (s->t >> 6) & 1; u64 x = s->used[h] >> w;
      if (x) near = s->t + LOW(x); else if (s->used[1 - h]) near = s->t + 64 - w + LOW(s->used[1 - h]); else if ((x = s->used[h] & ((1ull << w) - 1))) near = s->t + 128 - w + LOW(x); }
    for (int i = 0; i < s->nfar; i++) if (s->fart[i] < ft) { ft = s->fart[i]; f = i; }
    const int nt = ft <= near ? ft : near;
    if (nt > s->end || REC && s->next64 < nt) {
      if (REC && s->next64 <= s->end) { s->t = s->next64; s->next64 += 7812500; put(s, c, N_CK64, 1 - s->ext[N_CK64]); continue; }
      s->t = s->end; if (!op(s, c)) { s->pc = -1; return; } continue;
    }
    s->t = nt; s->events++;
    if (ft <= near) {
      const int j = s->farj[f]; for (int i = f; i + 1 < s->nfar; i++) { s->fart[i] = s->fart[i + 1]; s->farj[i] = s->farj[i + 1]; } s->nfar--;
      if (j == 0) { put(s, c, N_OSC, 1 - s->v[N_OSC]); far(s, HALF, 0); }
      else if (j == 1) { if (s->run != s->v[N_RUN_SW]) { s->run = s->v[N_RUN_SW]; put(s, c, N_RUN, s->run); pmem(s, c); } far(s, 200000 + draw(s, c, 100001, 17), 1); }
      else if (j == 2) chips(s, c);
      else if (j >> 4 == s->rel) { if (j >> 3 & 1) s->oe = 0; else put(s, c, N_LBUF_n, 0); chips(s, c); }
    } else {
      const int w = nt & (SLOTS - 1), i = s->head[w], o = s->item[i]; if (s->nxt[i] == POOL) s->used[w >> 6] &= ~(1ull << (w & 63)); else s->head[w] = s->nxt[i]; s->nxt[i] = s->free; s->free = i;
      const int r = OCHIP[o], n = ONET[o]; const u32 b = 1u << OPIN[o]; u32 q = s->q[r], v, e; logic(PART[r], s->P[r], &q, 0, 0, &v, &e); s->q[r] = q;
      if (s->de[r] & b) { if (s->dv[r] & b) s->nhi[n]--; else s->nlo[n]--; }
      if (e & b) { if (v & b) s->nhi[n]++; else s->nlo[n]++; } bump(s, n);
      s->de[r] = s->de[r] & ~b | e & b; s->dv[r] = s->dv[r] & ~b | v & b; after(s, c, n, settle(s, c, n));
    }
  }
}
#ifdef __CUDACC__
extern "C" __global__ void go(S *st, const unsigned char *delay, const u32 *raw, const int *ops, const int total, const int budget) {
  const int t = blockIdx.x * blockDim.x + threadIdx.x; if (t >= total) return;
#else
extern "C" void part_logic(int p, u32 g, u32 *q, u32 up, u32 dn, u32 *v, u32 *e) { logic(p, g, q, up, dn, v, e); }
extern "C" int size() { return sizeof(S); }
extern "C" void go(S *st, const unsigned char *delay, const u32 *raw, const int *ops, const int t, const int budget) {
#endif
  S *s = st + t; const Ctx c = { delay + s->base * NO, raw + s->base * DRAWS, ops + t * OPS * 4 }; run(s, &c, budget);
}
"""

    def build(f, nn, nc, no):
        f.parts = [G_PARTS[r] for r in f.refs]; code = f.source(nn, nc, no)
        n = f.no; code = code.replace("TAB unsigned char UA", "".join(f"TAB unsigned short N_{h}[] = {{{', '.join(str(n[f'{h}{i}']) for i in range(w))}}};\n" for h, w in (("LD", 16), ("LC", 8))) + "TAB unsigned char UA", 1)
        if GPU:
            os.environ.setdefault("CUDA_HOME", str(Path(torch.__file__).parent)); return torch.cuda._compile_kernel(code, "go")
        d = Path(tempfile.mkdtemp()); (d / "k.cpp").write_text(code, "utf-8"); subprocess.run(["g++", "-O2", "-march=native", "-shared", "-fPIC", "-w", "-o", d / "k.so", d / "k.cpp"], check=True)
        so = ctypes.CDLL(str(d / "k.so")); assert so.size() == f.state.itemsize, (so.size(), f.state.itemsize); f.so = so; return so.go

    def base(f, s):
        """Python の Sim の状態を写す。返すのは (状態, 遅れの表, 乱数の列)。"""
        x = np.zeros((), f.state); n = f.no; x["stk"] = -1; x["ext"] = 2; x["since"] = -1
        for k, v in s.v.items(): x["v"][n[k]] = v
        for k, v in s.stuck.items(): x["stk"][n[k]] = v
        outs = {(r, k) for r, k, _ in f.outs}
        for r, (p, pin) in s.ics.items():
            c = f.cno[r]; x["P"][c] = sum(s.v[w] << k for k, w in pin.items()); x["q"][c] = packq(p, s.q[r])
            for k, w in pin.items():
                if (c, k) in outs and (y := s.drv.get(w, {}).get(r)) is not None: x["de"][c] |= 1 << k; x["dv"][c] |= y << k
        for w, d in s.drv.items():
            out = [y for r, y in d.items() if r not in s.ics and r != "fault"]; assert len(out) < 2, (w, d)
            if out and out[0] is not None: x["ext"][n[w]] = out[0]
            if w in s.bump and digits(w, "PD", "RQ"): x["since"][int(w[2:]) + 16 * (w[0] == "R")] = s.bump[w]
            x["nlo"][n[w]], x["nhi"][n[w]] = (sum(y == z for y in d.values()) for z in (0, 1))
        x["t"] = x["end"] = s.t; x["next64"] = getattr(s, "next64", 0); x["rel"] = s.rel; x["run"], x["lbuf"], x["oe"] = s.run, s.lbuf, s.oe; x["we"] = getattr(s, "we", 1), getattr(s, "rwe", 1); x["seen"] = s.we_seen, getattr(s, "seen_r", 0); x["keys"] = sum(1 << k for k in s.keys)
        assert all(s.col[i] == x["ext"][n[f"COL{i}"]] for i in range(4))
        for i, (t, _, job) in enumerate(sorted(s.heap)): assert job[0] in ("osc", "ck4"), job; x["fart"][i], x["farj"][i] = t, ("osc", "ck4").index(job[0]); x["nfar"] = i + 1
        back = {cell(a): a for a in range(256)}
        for i, m in enumerate(s.mem + getattr(s, "rec", [])):
            assert not m.load and not m.busy and m.locked and not m.anywhere and not m.late; x["mwe"][i] = m.we; x["mdq"][i] = getattr(m, "dq", 0); x["madr"][i] = back.get(m.adr, 0); x["last"][i] = m.last or 0; x["busy"][i] = (s.busy + getattr(s, "rbusy", []))[i]
            for a in range(256): x["cells"][i][a] = m.cells[cell(a)]
        x["nxt"] = np.arange(1, POOL + 1); rnd = random.Random(); rnd.setstate((s.rnd.pick() if hasattr(s.rnd, "pick") else s.rnd).getstate())
        delay = np.array([s.delay[f.refs[c], k] for c, k, _ in f.outs], np.uint8); assert 0 < delay.min() and delay.max() < SLOTS
        return x, delay, np.array([rnd.getrandbits(32) for _ in range(DRAWS)], np.uint32)


class View:
    """終わりの状態を、元の Sim と同じ読み方（v・num・word・rword・we_seen・seen_r）で見せる。"""
    def __init__(s, f, x): s.x, s.no, s.we_seen, s.seen_r, s.snap = x, f.no, int(x["seen"][0]), int(x["seen"][1]), x["snap"].reshape(-1, 3)[:x["nsnap"]].tolist(); s.v = Nets(f.no, x["v"])
    def num(s, name, w): return sum(s.v[f"{name}{i}"] << i for i in range(w))
    def word(s, a): return int(s.x["cells"][0][a]) | int(s.x["cells"][1][a]) << 8
    def rword(s, a): return int(s.x["cells"][2][a]) | int(s.x["cells"][3][a]) << 8


class Nets:
    def __init__(s, no, v): s.no, s.x = no, v
    def __getitem__(s, k): return int(s.x[s.no[k]])
    def get(s, k, d=None): return s[k] if k in s.no else d


def simulate(bases, jobs, step=20_000, warm=None):
    """bases は Python の Sim の並び、jobs は (bases の番号, 手の並び)。返すのは View の並び（あふれた組は None）と、事象の合計。warm は bases ごとの手の並びで、1 回だけ先に動かし、その状態から全部の組を始める。"""
    global G_PARTS
    s = bases[0]; G_PARTS = {r: p for r, (p, _) in s.ics.items()}; f = Form.last = Form(s); b = [f.base(x) for x in bases]; x0, delay, raw = (np.stack([y[i] for y in b]) for i in range(3))
    if warm: x0 = launch(f, x0, range(len(bases)), warm, delay, raw, step); assert (x0["pc"] == -1).all(); x0["pc"] = x0["nsnap"] = 0
    st = launch(f, x0, [j[0] for j in jobs], [p for _, p in jobs], delay, raw, step)
    f.err = np.bincount(st["err"]).tolist(); Form.views = [View(f, y) if y["pc"] == -1 else None for y in st]; return Form.views, int(st["events"].sum())


def launch(f, x0, base, plans, delay, raw, step):
    """x0[base] の状態から、組ごとの手の並び plans を最後まで進める。"""
    st = x0[list(base)].copy(); st["base"] = list(base); ops = np.zeros((len(st), OPS, 4), np.int32)
    for i, p in enumerate(plans):
        for k, o in enumerate(p): ops[i, k, :len(o)] = o
    t0 = time.time()
    if GPU:
        up = lambda a: torch.from_numpy(a.view(np.uint8).reshape(-1).copy()).cuda(); a = [up(st), up(delay), up(raw), up(ops)]; pc = f.state.fields["pc"][1]; size = f.state.itemsize; n = len(st)
        while True:                                   # 1 回を短く切る（画面と分け合う GPU では、長い 1 回は OS に止められる）
            t = time.time(); f.go(grid=(-(-n // 64), 1, 1), block=(64, 1, 1), args=[*a, n, step]); left = int((a[0].view(n, size)[:, pc:pc + 4].contiguous().view(torch.int32) >= 0).sum()); d = time.time() - t
            if not left: break
            step = int(step * min(2, max(.5, .5 / d)))
        st = a[0].cpu().numpy().view(f.state).copy()
    else:
        ptr = [ctypes.c_void_p(np.ascontiguousarray(y).ctypes.data) for y in (st, delay, raw, ops)]
        with ThreadPoolExecutor(4) as pool: list(pool.map(lambda i: f.go(*ptr, i, 0x7fffffff), range(len(st))))
    f.time = time.time() - t0; return st


def cutop(s, r, k, x): return 3, list(s.ics).index(r), k, sorted(s.v).index(s.ics[r][1][k]) << 1 | x


KEY = lambda on: (2, 1 << WI if on else 0, on)
GO = lambda ms: (1, int(ms * MS))


def ready(make, keys):
    """(種, 前の中身) ごとに、書込みのスイッチを入れた所までを Python で動かす。"""
    sims = {}
    for k in keys:
        if k not in sims: s = make(*k); s.load(G.LA, G.WORD); s.switch(write=True); sims[k] = s
    return sims


SPAN = lambda: (71, 111) if G.REC else (40, 80)                # guard.py seeds の、切ってから戻すまで [ms]


def back(jobs):
    """guard.py の back を、全部の組でまとめて。"""
    a, b = SPAN(); norm = [(*j[:3], a, b, 1, j[3]) if len(j) == 4 else (*j[:6], *(j[6:] or (7,))) for j in jobs]   # 4 つ組は (足, 値, 種) だけの記録
    sims = ready(lambda seed, same: G.S(seed, lambda i: G.WORD if same and i == G.LA else G.OLD), {(j[6], j[5]): 0 for j in norm}); no = {k: i for i, k in enumerate(sims)}; W = G.WAIT; todo = []
    for r, k, x, a, b, same, seed in norm: todo.append((no[seed, same], [KEY(1), GO(a), cutop(sims[seed, same], r, k, x), GO(b - a), (4,), GO(W + 25 - b), KEY(0), GO(35)]))
    v, n = simulate(list(sims.values()), todo); return [(j, G.look(x) if x else G.back(j)[1]) for j, x in zip(norm, v)], n, sum(x is None for x in v)


def one(jobs):
    """pin_open.py の one を、全部の組でまとめて。判定は元の関数へ、控えた値を読ませて任せる。"""
    sims = ready(lambda seed: P.S(seed, lambda a: P.OLD), {(j[4],): 0 for j in jobs}); no = {k: i for i, k in enumerate(sims)}; W = P.WAIT; todo = []
    for r, k, x, at, seed in jobs:
        c = cutop(sims[seed,], r, k, x); p = [c, GO(20)] if at is None else []
        for n in (0, 1): p += [(6,), KEY(1)] + ([(1, at), c, (1, (W + 25) * MS - at)] if n == 0 and at is not None else [GO(W + 25)]) + [KEY(0), GO(35), (6,), (7,)]
        todo.append((no[seed,], p))
    v, n = simulate(list(sims.values()), todo); out = [judge(j, x) if x else P.one(j) for j, x in zip(jobs, v)]
    return out, n, sum(x is None for x in v)


class Replay:
    """終わった組を、pin_open.one の手順どおりに読み直させる。番地・語は控えた順に返し、終わりの読みは View に任せる。"""
    def __init__(s, x): s.x, s.i, s.v = x, -1, x.v
    def __getattr__(s, k): return getattr(s.x, k)
    def load(s, *a, **k): pass
    switch = set_keys = go = load
    def num(s, name, w):
        if name == "LA": s.i += 1                    # one は 1 回の押しにつき LA → LD → LC（前）→ LC（後）の順に読む
        if name == "LC" and s.after: s.after = 0; s.i += 1; return s.x.snap[s.i][2]
        s.after = name == "LC"; return s.x.snap[s.i][("LA", "LD", "LC").index(name)]


def judge(j, x):
    keep = P.S, P.cut
    try: P.S, P.cut = lambda *a: Replay(x), lambda *a: None; return P.one(j)
    finally: P.S, P.cut = keep


def logic_test():
    """部品ごとに、乱数の入力・記憶・立上りで、C と Python の出力と記憶を比べる。"""
    global G_PARTS
    G.init("82"); s = G.S(1, lambda i: G.OLD); G_PARTS = {r: p for r, (p, _) in s.ics.items()}; f = Form(s); rnd = random.Random(1); bad = 0; u = ctypes.c_uint32
    for i, p in enumerate(PARTS):
        n = 0
        for _ in range(20000):
            g = rnd.getrandbits(32) | (rnd.getrandbits(32) if rnd.random() < .5 else 0); q = [rnd.getrandbits(4 if p in NIB else 1) for _ in range(8)]; edge = [k for k in range(1, 20) if rnd.random() < .2]; up = [k if g >> k & 1 else -k for k in edge]
            if p == "74x688" and rnd.random() < .7:
                for k in (2, 4, 6, 8, 11, 13, 15, 17): g = g & ~(2 << k) | (g >> k & 1) << k + 1
                g &= ~2
            Q, V, E = u(packq(p, q)), u(), u(); f.so.part_logic(i, u(g), ctypes.byref(Q), u(sum(1 << k for k in up if k > 0)), u(sum(1 << -k for k in up if k < 0)), ctypes.byref(V), ctypes.byref(E))
            o = G.R.K.logic(p, lambda k: g >> k & 1, q, up); mine = {k: V.value >> k & 1 if E.value >> k & 1 else None for k in o}; n += mine != o or E.value & ~sum(1 << k for k in o) or Q.value != packq(p, q) and p != "74x4060"
        if n: print(f"違う: {p} {n}")
        bad += n
    print(f"部品 {len(PARTS)} 種 × 20,000 通り: 違い {bad}"); return bad


def deep(job):
    """同じ 1 組を Python で動かし、終わりの状態そのもの（全部の線・記憶・EEPROM・事象の数）を C と比べる。"""
    keep, last = G.look, []; G.look = lambda s: last.append(s) or keep(s)
    try: G.back(job)
    finally: G.look = keep
    s = last[0]; (_, _, lost), v = back([job]), Form.views[0]; x, f = v.x, Form.last
    diff = [n for n in f.nets if n != "NC" and s.v[n] != v.v[n]] + [r for i, r in enumerate(f.refs) if packq(s.ics[r][0], s.q[r]) != x["q"][i]]
    diff += [f"記憶 {i} {a:02X}h" for i, m in enumerate(s.mem + getattr(s, "rec", [])) for a in range(256) if m.cells[cell(a)] != x["cells"][i][a]]
    return diff + ["時刻"] * int(s.t != x["t"]) + ["書込みの合図"] * ((s.we_seen, getattr(s, "seen_r", 0)) != (v.we_seen, v.seen_r))


def main():
    what, *arg = sys.argv[1:]
    if what == "logic": sys.exit(logic_test() > 0)
    name, f = arg[0], Path(arg[1]); guard = name in G.FORMS and what != "open"
    if guard: G.init(name)
    else: P.init(name)
    if what == "state":                                # kernel.py state 73 N: 無作為の N 組
        rnd = random.Random(5); pins = G.pins(); bad = 0
        for _ in range(int(arg[1])):
            a = rnd.randint(5, 90); j = (*rnd.choice(pins), rnd.getrandbits(1), a, a + rnd.randint(1, 60), rnd.getrandbits(1), rnd.randint(1, 16)); d = deep(j); bad += bool(d)
            if d: print("  ", j, d[:12], flush=True)
        print(f"形 {name}: {arg[1]} 組の終わりの状態、違い {bad}"); sys.exit(bool(bad))
    if what == "wide":                                 # guard.py の一巡を、切る区間・前の中身・種を広げて回す。kernel.py wide 73 FILE 1,2,3
        spans = ((2, 8), (12, 38), (39, 70), (71, 111), (71, 79), (111, 150)) if G.REC else ((2, 8), (12, 30), (40, 80), (72, 80), (72, 102), (100, 130)); lines = []; total = Counter(); t = time.time()
        for sd in map(int, arg[2].split(",")):
            got, n, lost = back([(r, k, x, a, b, same, sd) for r, k in G.pins() for x in (0, 1) for a, b in spans for same in (0, 1)])
            for j, (kind, bad) in got: total[j[3:6], kind] += 1; lines += [json.dumps([j, [kind, bad]], ensure_ascii=False) + "\n"] * (kind not in ("正しく書けた・印なし", "進まない・異常の印"))
            print(f"種 {sd}: {len(got)} 組、Python へ回した組 {lost}、ここまで {time.time() - t:.0f} 秒", flush=True)
        f.write_text("".join(lines), encoding="utf-8"); cols = sorted({c for c, _ in total})
        print("|結果|" + "|".join(f"{a}〜{b} ms・{'同じ' if same else '違う'}" for a, b, same in cols) + "|\n|---|" + "---:|" * len(cols))
        for k in sorted({k for _, k in total}): print(f"|{k}|" + "|".join(str(total[c, k]) for c in cols) + "|")
        for l in lines:
            j, (kind, bad) = json.loads(l)
            if "異常の印" not in kind and ("ほか" in kind or "進む" in kind): print(f"- {j[0]}.{j[1]}={'LH'[j[2]]}、{j[3]}〜{j[4]} ms、種 {j[6]}、前の中身は{'同じ' if j[5] else '違う'}: {kind} {'・'.join(bad)}")
        sys.exit()
    if what == "near":                                 # 短い書込みの組のまわりだけを細かく。組の始まりの時刻は、故障なしの同じ種から取る
        t = time.time(); total, quiet = Counter(), {}
        with f.open("w", encoding="utf-8") as o:
            for sd in map(int, arg[2].split(",")):
                s = ready(lambda seed: G.S(seed, lambda i: G.OLD), {(sd,): 0})[sd,]; s = deepcopy(s); t0 = s.t; s.watch, s.log = {"PWP_n" if name in ("73", "82") else "PWE_n"}, []; s.set_keys({G.WI}); s.go((G.WAIT + 25) * MS); w = [(u - t0) / MS for u, _, x in s.log if not x]
                first = w[::4]; assert len(w) == (16 if G.REC else 12) and all(b - a < 0.2 for g in range(0, len(w), 4) for a, b in zip(w[g:g + 4], w[g + 1:g + 4]))
                spans = [(g, a := round(b + d, 3), round(a + n, 3), n) for g, b in enumerate(first) for d in (-.1, -.03, .03, .09, .15, .21, .27, .33, .39, .45, .55) for n in (.3, 20)]
                got, n, lost = back([(r, k, x, a, b, 0, sd) for r, k in G.pins() for x in (0, 1) for _, a, b, _ in spans]); at = {(a, b): (g, n) for g, a, b, n in spans}
                for j, (kind, bad) in got:
                    g, n = at[j[3], j[4]]; total[(g, n), kind] += 1; no = "異常の印" not in kind and ("ほか" in kind or "進む" in kind)
                    if no: quiet.setdefault((f"{j[0]}.{j[1]}={'LH'[j[2]]}", kind, "・".join(bad)), []).append((sd, g + 1, n, round(j[3] - first[g], 2)))
                    if kind not in ("正しく書けた・印なし", "進まない・異常の印"): o.write(json.dumps([j, [kind, bad]], ensure_ascii=False) + "\n")
                print(f"種 {sd}: {len(got)} 組、Python へ回した組 {lost}、ここまで {time.time() - t:.0f} 秒", flush=True)
        cols = sorted({c for c, _ in total}); print("|結果|" + "|".join(f"{g + 1} 組目・{n} ms" for g, n in cols) + "|\n|---|" + "---:|" * len(cols))
        for k in sorted({k for _, k in total}): print(f"|{k}|" + "|".join(str(total[c, k]) for c in cols) + "|")
        for (p, kind, bad), v in sorted(quiet.items()): print(f"- {p}: {kind} {bad} {len(v)} 通り（種 {sorted({q[0] for q in v})}、{sorted({q[1] for q in v})} 組目、長さ {sorted({q[2] for q in v})} ms、始まりから {min(q[3] for q in v)}〜{max(q[3] for q in v)} ms）")
        sys.exit()
    if what == "same":
        old = [json.loads(l) for l in f.read_text(encoding="utf-8").splitlines()]; opened = isinstance(old[0][0], str); want = [(tuple(j), (o if isinstance(o, str) else tuple([o[0], o[1]]))) for o, j in ([(c, j) for c, j in old] if opened else [(o, j) for j, o in old])]
        if opened and name in ("71", "79"): P.init(name)          # この 2 つの外したままの記録は pin_open.py のもの（直す前の配線）。guard.py の 71・79 は直した配線
        elif opened and guard: P.S, P.WAIT = G.S, G.WAIT
        t = time.time(); got, n, lost = (one if opened else back)([j for j, _ in want]); d = time.time() - t; res = [g[0] if opened else g[1] for g in got]; bad = [(j, o, r) for (j, o), r in zip(want, res) if o != r]
        print(f"形 {name}: {len(want)} 組、違い {len(bad)}、Python へ回した組 {lost}。事象 {n:,}、計算 {Form.last.time:.1f} 秒（準備と判定を入れて {d:.1f} 秒、{'GPU' if GPU else 'CPU 4 本'}）", flush=True); [print("  ", *b) for b in bad[:20]]; sys.exit(bool(bad))
    if what == "seeds":
        P.same(f, f"guard seeds {name}"); a, b = SPAN(); jobs = [(r, k, x, a, b, 1, s) for s in map(int, arg[2].split(",")) for r, k in G.pins() for x in (0, 1)]; run, row = back, lambda r: [r[0], r[1]]
    elif what == "open":
        P.same(f, f"pin_open {name} 時刻の種 1 模型の種 7"); rnd = random.Random(1); jobs = [(r, k, x, at, 7) for r, k in P.pins(name) for x in (1, 0) for at in (None, rnd.randint(14, 120) * MS)]; run, row = one, list
    done = {json.dumps(json.loads(l)[0 if what == "seeds" else 1]) for l in f.read_text(encoding="utf-8").splitlines()} if f.exists() else set(); jobs = [j for j in jobs if json.dumps(j) not in done]
    t = time.time(); got, n, lost = run(jobs) if jobs else ([], 0, 0)
    with f.open("a", encoding="utf-8") as o: o.writelines(json.dumps(row(r), ensure_ascii=False) + "\n" for r in got)
    print(f"形 {name}: {len(jobs)} 組、Python へ回した組 {lost}、{time.time() - t:.1f} 秒（{'GPU' if GPU else 'CPU 4 本'}）")


if __name__ == "__main__": main()
