#!/usr/bin/env python3
"""回路の担当の pair_gpu.py（../2026-12-24_pair_gpu/。check_select.mjs の模型で故障 2 つの全部の組を数える）の、回し方だけを替える。

机上の道具で、審査待ち。模型（model.npz）・台本・判定・数え方（run_all・tally・report）は pair_gpu.py のままで、simulate だけを差し替える。
pair_gpu.py は、全部のゲートを 1 段ずつ、束の全部の要素が整定するまで torch の演算で回す。ここは、同じ計算を 1 本の C にして、
1 スレッドが要素を最後の行まで回す。ゲートは、入力が変わったものだけを評価する（単位遅延のままなので、段の数え方も答えも同じ）。
CUDA があれば torch の中の NVRTC で、無ければ g++ で組む（環境には何も足さない）。回し方は 2 つで、行ごとの数え上げと判定の C は共通。

- CPU（g++）: 1 スレッドが 64 個の要素（1 語）を回す。線ごとに 64 bit。芯の数だけスレッドを並べる。
- GPU（NVRTC）: 1 スレッドが要素 1 つを回す。線ごとに 1 bit で、作業域（要素 1 つ 約 0.5 KB）はブロックの共有メモリに置く。
  64 個をまとめる形は、1 スレッドの作業域が 43 KB になり、GPU ではメモリの往復が律速になって CPU より遅かった（README 7.1 節）。
  PGK_SOLO=1 を付けると、GPU 用の回し方を CPU で試せる（遅い。突き合わせ用）。

    <python> -B pair_gpu_kernel.py same model.npz 20000 [上限 ...]  標本の要素を、pair_gpu.py の simulate（numpy）と 1 つずつ比べる（上限は既定で 64 回と 512 回）
    <python> -B pair_gpu_kernel.py all model.npz out.npz --batch=1048576   pair_gpu.py と同じ引数（first・all・report・pre）。check は pair_gpu.py のまま動く
    <python> -B pair_gpu_kernel.py diff out_a.npz out_b.npz        2 つの結果の、全部の配列を比べる
    <python> -B pair_gpu_kernel.py speed model.npz 2000000 [1 回の起動の要素の数 [1 ブロックのスレッドの数]]   速さだけを測る

違う所は 1 つだけ: 512 回で整定しない要素（pair_gpu.py の「整定しない」）は、そこから先の値が束の組み方で変わるので、その要素の odd は同じにならないことがある。
整定しない要素の数そのものは同じになる。今までの形では 0。
"""
import ctypes
import os
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / '2026-12-24_pair_gpu'))
import pair_gpu as PG  # noqa: E402

try:
    import torch
    GPU = torch.cuda.is_available()
except ImportError:
    torch, GPU = None, False

OLD = PG.simulate
CORES = os.cpu_count() or 1
ESZ = 128                     # 要素 1 つの状態の置き場（バイト）
SOLO = GPU or bool(os.environ.get('PGK_SOLO'))   # GPU では要素 1 つを 1 スレッドで回す。PGK_SOLO=1 で、同じ回し方を CPU で試せる
BLK = 64                      # GPU の 1 ブロックのスレッドの数の上限（作業域をブロックの共有メモリ 48 KB に置くので、模型が大きいときは build が減らす）
LAUNCH = 1 << 17              # GPU の 1 回の起動で回す要素の数（別の計算 2 本と共用中の RTX 5060 Ti で 1 回 約 0.2 秒）
KEYS = ('w', 'b', 'a', 'a9', 'c', 'quiet', 'deferred', 'odd')
BUILT = {}

BODY = r'''
typedef unsigned long long u64; typedef unsigned int u32; typedef short i16; typedef unsigned char u8;
#ifdef __CUDACC__
#define FN static __forceinline__ __device__
#define CTZ64(x) (__ffsll((long long)(x)) - 1)
#define CTZ32(x) (__ffs((int)(x)) - 1)
#else
#define FN static inline
#define CTZ64(x) __builtin_ctzll(x)
#define CTZ32(x) __builtin_ctz(x)
#endif
typedef struct {
  u32 cur;
  i16 scene, pos, slen, nrows, down;
  i16 tot[2], run[2], lng[2], cfb[2], cfa[2];
  i16 rrun, rl, trun, st, fw, high, low, on2, off2;
  i16 tw[NT];
  u8 w3, mode, rc2, logged, link, armed, frozen, live, hot, hot2, watch, logv, pend, odd, lastwe0, prevd, atfound, prevtk, stfound, fwfound, cstop;
  u8 prev1[2], k0at[2], te[NT], tp[NT];
} E;
typedef char size_ok[sizeof(E) <= ESZ ? 1 : -1];
#define SETB(c, i, v) (((c) & ~(1u << (i))) | ((u32)(v) << (i)))
#define B(x) ((int)((x) >> e & 1))
#define TABS const int *in0, const int *in1, const u64 *fan, const i16 *FI, const i16 *FO, const u32 *EVM, const u32 *EVV, const u8 *EM, const int *sc, const int *fm
#define PASS in0, in1, fan, FI, FO, EVM, EVV, EM, sc, fm

// ---- 要素 1 つの、回路の外の変数と数え上げ（下の 2 つの回し方で共通） ----
FN void el_init(E *s, const int *q, const int *sc, const int *fm) {
  u8 *raw = (u8 *)s; for (int i = 0; i < (int)sizeof(E); i++) raw[i] = 0;
  const int scene = q[0]; int mode = 0, rc2 = 0;
  s->scene = scene; s->slen = sc[scene * 3]; s->down = sc[scene * 3 + 1]; s->cstop = sc[scene * 3 + 2];
  for (int h = 1; h <= 2; h++) { const int f = q[h]; if (fm[f * 2] > mode) mode = fm[f * 2]; if (fm[f * 2 + 1] > rc2) rc2 = fm[f * 2 + 1]; }
  s->mode = mode; s->rc2 = rc2; s->hot = mode == 2;
  s->link = 1; s->armed = 1; s->off2 = K_OFF; s->prevd = 1; s->st = -1; s->fw = -1;
  for (int i = 0; i < NT; i++) { s->te[i] = 1; s->tp[i] = 1; }
}
// 行の初め: 台本の出来事と、回路の外の変数を入力に入れる。返り値は 0 = もう行が無い、1 = 台本の行、2 = 出来事の後の回し直し。*d は変わった入力
FN int el_begin(E *s, const u32 *EVM, const u32 *EVV, const u8 *EM, u32 *d, int *pre) {
  const int ex = s->pend, m = !ex && s->pos < s->slen;
  *d = 0; *pre = 0;
  if (!(m | ex)) return 0;
  u32 cur = s->cur;
  if (m) {
    const int at = s->scene * L + (s->pos < s->slen - 1 ? s->pos : s->slen - 1);
    const u8 *em = EM + at * 4;
    if (em[0] != 255) s->logged = em[0];
    if (em[1] != 255) { s->link = em[1]; if (em[1] == 0) s->armed = 0; }
    if (em[2] != 255) s->frozen = em[2];
    if (s->frozen == 0) { s->w3 = (s->w3 + 1) % 3; if (s->w3 == 0) s->watch = 1 - s->watch; }
    s->logv = s->logged & s->link & s->armed;
    for (int i = 0; i < NT; i++) s->te[i] = s->tp[i];
    cur = (cur & ~EVM[at]) | EVV[at];
    cur = SETB(cur, IX_WATCH, s->watch);
    *pre = em[3] == 1;
  }
  cur = SETB(cur, IX_LOG, s->logv); cur = SETB(cur, IX_HOT, s->hot);
  for (int i = 0; i < NT; i++) cur = SETB(cur, T_IN(i), T_NEG(i) ? s->te[i] : 1 - s->te[i]);
  if (ex) cur = SETB(cur, IX_HOT2, s->hot2);
  *d = cur ^ s->cur; s->cur = cur;
  return m ? 1 : 2;
}
// 行の終わり: 判定のための数え上げと、回路の外の変数。線の値は語で受ける（e 番目の bit がこの要素）
FN void el_end(E *s, const int t, const int m, const int e, const u64 pre, const u64 zwe, const u64 owe, const u64 zwr, const u64 owr,
               const u64 odr, const u64 zdr, const u64 ose, const u64 zpw, const u64 zrd, const u64 *ot) {
  const int k0[2] = {B(zwe), B(zwr)}, k1[2] = {B(owe), B(owr)}; int fall[2];
  for (int j = 0; j < 2; j++) {
    fall[j] = s->prev1[j] & k0[j]; s->tot[j] += fall[j]; s->run[j] = k0[j] ? s->run[j] + 1 : 0;
    if (s->run[j] > s->lng[j]) s->lng[j] = s->run[j];
    s->prev1[j] = k1[j];
  }
  s->rrun = (k0[0] && t >= 9) ? s->rrun + 1 : 0; if (s->rrun > s->rl) s->rl = s->rrun;
  s->lastwe0 = k0[0];
  const int dv = s->down == NV ? s->link : (int)(s->cur >> (s->down < 0 ? 0 : s->down >= NV ? NV - 1 : s->down) & 1);
  if (s->down >= 0 && !s->atfound && dv == 0 && s->prevd == 1 && t > 5) {
    for (int j = 0; j < 2; j++) { s->cfb[j] = s->tot[j] - fall[j]; s->cfa[j] = s->tot[j]; s->k0at[j] = k0[j]; }
    s->atfound = 1;
  }
  s->prevd = dv;
  const int tk = s->cur >> IX_TICK & 1; s->trun = (tk != s->prevtk || t == 0) ? 1 : s->trun + 1; s->prevtk = tk;
  if (!s->stfound && s->trun >= 12 && t - 11 >= 9) { s->st = t - 11; s->stfound = 1; }
  if (!s->fwfound && k0[1] && t >= 9) { s->fw = t; s->fwfound = 1; }
  s->nrows++;
  if (!m) { s->pend = 0; return; }
  const int dr1 = B(odr), se1 = B(ose);
  if (s->mode == 3 && !dr1 && !B(zdr)) s->odd = 1;
  const int high = dr1 ? s->high + 1 : (s->low + 1 >= K_OFF ? 0 : s->high), low = dr1 ? 0 : s->low + 1; s->high = high; s->low = low;
  const int nxt = s->mode == 1 ? 0 : s->mode == 2 ? 1 : s->mode == 3 ? dr1 : (high >= K_LIMIT) | (s->hot == 1 && low < K_OFF);
  const int on2 = se1 ? s->on2 + 1 : (s->off2 + 1 >= K_OFF ? 0 : s->on2), off2 = se1 ? 0 : s->off2 + 1; s->on2 = on2; s->off2 = off2;
  const int n2 = s->rc2 == 1 ? 0 : s->rc2 == 2 ? 1 : s->rc2 == 3 ? se1 : (on2 >= K_LIMIT) | (s->hot2 == 1 && off2 < K_OFF);
  for (int i = 0; i < NT; i++) { s->tw[i] = B(ot[i]) ? s->tw[i] + 1 : 0; s->tp[i] = s->tw[i] < T_N(i); }
  if (B(pre)) s->live = 1;
  if (s->live && (B(zpw) | B(zrd) | !(s->cur >> IX_STOP & 1))) s->armed = 0;
  const int now = s->logged & s->link & s->armed;
  int trig = (nxt != s->hot) | (now != s->logv) | (n2 != s->hot2);
  for (int i = 0; i < NT; i++) trig |= s->tp[i] > s->te[i];
  if (trig) {
    s->hot = nxt; s->logv = now; s->hot2 = n2;
    for (int i = 0; i < NT; i++) if (s->tp[i] > s->te[i]) s->te[i] = s->tp[i];
  }
  s->pend = trig; s->pos++;
}
// 判定（pair_gpu.py の終わりと同じ決まり）
FN void el_judge(const E *s, const int fine, const int deferred, int *o) {
  int r[2];
  for (int j = 0; j < 2; j++) {
    const int after = s->tot[j] - s->cfa[j];
    r[j] = s->lng[j] > K_LONG ? 1 : s->down < 0 ? s->tot[j] > 1 : !s->atfound ? 0 : s->down == NV ? s->tot[j] - s->cfb[j] > 0
         : s->down == IX_STOP ? (after > 0) | s->k0at[j] : s->k0at[j] | (after > (s->down == IX_INIT));
  }
  const int a = s->lastwe0 | (s->rl > K_LONG), a9 = s->rl > K_LIM, c = s->cstop && s->stfound && s->fwfound && s->fw > s->st;
  const int quiet = s->tot[1] == 1 && s->lng[1] >= 3 && s->lng[1] <= 4 && fine && (s->cur >> IX_LOG & 1) && (s->cur >> IX_LOE & 1) && (s->cur >> IX_PWE & 1);
  o[0] = r[0] | r[1] << 1 | a << 2 | a9 << 3 | c << 4 | quiet << 5 | deferred << 6 | s->odd << 7;
  o[1] = s->rl; o[2] = s->nrows;
}

#ifndef SOLO
// ---- CPU 用: 1 スレッドが 64 個の要素（1 語）を回す。線ごとに 64 bit（e 番目の bit が e 番目の要素） ----
#define ONE(n) (P1[n] & ~P0[n])
#define ZERO(n) (P0[n] & ~P1[n])
FN void word(u64 *P1, E *el, const int *q, int *o, TABS, const int cap) {
  u64 *P0 = P1 + NN, *X1 = P0 + NN, *X0 = X1 + G, *MA = X0 + G, *CA = MA + G, *MB = CA + G, *CB = MB + G, *MO = CB + G, *CO = MO + G, *dirty = CO + G, *next = dirty + GW;
  // 初めは全部が不定。VCC GND K KN と、入力（初めは全部 0）だけ決まっている
  for (int n = 0; n < NN; n++) { P1[n] = ~0ull; P0[n] = ~0ull; }
  P0[0] = 0; P1[1] = 0; P0[NI - 2] = 0; P1[NI - 1] = 0;
  for (int i = 0; i < NV; i++) P1[2 + i] = 0;
  for (int g = 0; g < 6 * G; g++) MA[g] = 0;
  for (int w = 0; w < GW; w++) dirty[w] = ~0ull;
  if (G % 64) dirty[GW - 1] = (1ull << (G % 64)) - 1;
  for (int e = 0; e < 64; e++) {
    const u64 bit = 1ull << e;
    el_init(el + e, q + e * 3, sc, fm);
    for (int h = 1; h <= 2; h++) {                               // 故障の上書きを、ゲートごとのビットの面にする
      const int f = q[e * 3 + h];
      for (int k = 0; k < KI; k++) {
        const i16 *r = FI + (f * KI + k) * 3;
        if (r[0] >= G) continue;
        if (r[1] == 0) { MA[r[0]] |= bit; if (r[2] == 1) CA[r[0]] |= bit; }
        else if (r[1] == 1) { MB[r[0]] |= bit; if (r[2] == 1) CB[r[0]] |= bit; }
      }
      for (int k = 0; k < KO; k++) {
        const i16 *r = FO + (f * KO + k) * 2;
        if (r[0] >= G) continue;
        MO[r[0]] |= bit; if (r[1] == 1) CO[r[0]] |= bit;
      }
    }
  }
  u64 ign = 0, deferred = 0;
  for (int t = 0; ; t++) {
    u64 mw = 0, exw = 0, pre = 0; u32 uni = t == 0 ? (NV == 32 ? ~0u : (1u << NV) - 1) : 0;
    for (int e = 0; e < 64; e++) {
      const u64 bit = 1ull << e; u32 d; int p;
      const int kind = el_begin(el + e, EVM, EVV, EM, &d, &p);
      if (!kind) continue;
      if (kind == 1) mw |= bit; else exw |= bit;
      if (p) pre |= bit;
      uni |= d;
      while (d) { const int i = CTZ32(d); d &= d - 1; P1[2 + i] ^= bit; }
    }
    if (!(mw | exw)) break;
    while (uni) {
      const int i = CTZ32(uni); uni &= uni - 1; P0[2 + i] = ~P1[2 + i];
      for (int w = 0; w < GW; w++) dirty[w] |= fan[(2 + i) * GW + w];
    }
    for (int k = 1; ; k++) {                                      // 整定するまで 1 段ずつ。入力が変わったゲートだけを、変わる前の値から評価する
      u64 ch = 0;
      for (int w = 0; w < GW; w++) {
        u64 dw = dirty[w];
        while (dw) {
          const int g = w * 64 + CTZ64(dw); dw &= dw - 1;
          const int i0 = in0[g], i1 = in1[g];
          const u64 ma = MA[g], ca = CA[g], mb = MB[g], cb = CB[g], mo = MO[g], co = CO[g];
          const u64 a1 = (P1[i0] & ~ma) | ca, a0 = (P0[i0] & ~ma) | (ma & ~ca), b1 = (P1[i1] & ~mb) | cb, b0 = (P0[i1] & ~mb) | (mb & ~cb);
          u64 x1, x0;
          if (g < NA) { x1 = a1 & b1; x0 = a0 | b0; } else if (g < NB) { x1 = a0 | b0; x0 = a1 & b1; } else { x1 = a1 | b1; x0 = a0 & b0; }
          x1 = (x1 & ~mo) | co; x0 = (x0 & ~mo) | (mo & ~co);
          X1[g] = x1; X0[g] = x0; ch |= (x1 ^ P1[NI + g]) | (x0 ^ P0[NI + g]);
        }
      }
      const u64 chv = ch & ~ign;
      for (int w = 0; w < GW; w++) next[w] = 0;
      const int stop = k >= cap && chv;                           // 上限: 変わり続けている要素に印を付け、この段は入れずに抜ける
      for (int w = 0; w < GW; w++) {
        u64 dw = dirty[w];
        while (dw) {
          const int b = CTZ64(dw), g = w * 64 + b; dw &= dw - 1;
          if (X1[g] == P1[NI + g] && X0[g] == P0[NI + g]) continue;
          if (stop) { next[w] |= 1ull << b; continue; }
          P1[NI + g] = X1[g]; P0[NI + g] = X0[g];
          for (int v = 0; v < GW; v++) next[v] |= fan[(NI + g) * GW + v];
        }
      }
      for (int w = 0; w < GW; w++) dirty[w] = next[w];
      if (stop) { deferred |= chv; ign |= chv; break; }
      if (!chv) break;
    }
    const u64 zwe = ZERO(N_WE), owe = ONE(N_WE), zwr = ZERO(N_WR), owr = ONE(N_WR), odr = ONE(N_DRIVE), zdr = ZERO(N_DRIVE), ose = ONE(N_SENSE), zpw = ZERO(N_PWR), zrd = ZERO(N_READY);
    u64 ot[NT]; for (int i = 0; i < NT; i++) ot[i] = ONE(T_NET(i));
    for (int e = 0; e < 64; e++)
      if ((mw | exw) >> e & 1) el_end(el + e, t, B(mw), e, pre, zwe, owe, zwr, owr, odr, zdr, ose, zpw, zrd, ot);
  }
  const u64 fine = ONE(N_TOKEN) & ONE(N_USED) & ONE(N_WE) & ONE(N_RCOK) & ONE(N_ONTIME) & ONE(N_READY) & ONE(N_SEEN) & ~ZERO(N_BADR);
  for (int e = 0; e < 64; e++) el_judge(el + e, B(fine), B(deferred), o + e * 3);
}
extern "C" void go(TABS, const int *q, int *o, u64 *work, u8 *elbuf, const int from, const int to, const int cap) {
  for (int t = from; t < to; t++) word(work, (E *)elbuf, q + (u64)t * 192, o + (u64)t * 192, PASS, cap);
}

#else
// ---- GPU 用: 1 スレッドが要素 1 つを回す。線ごとに 1 bit で、作業域は 1 スレッド SW 語（ブロックの共有メモリに置く） ----
// 0 語目が定数と入力（線の番号のまま）、1 語目からがゲートの出力。故障の上書きは、故障のあるゲートのときだけ表から読む
#define POS(n) ((n) < NI ? (n) : 64 + (n) - NI)
#define GET(a, p) ((a)[(p) >> 6] >> ((p) & 63) & 1ull)
#define ONE(n) (GET(P1, POS(n)) & ~GET(P0, POS(n)) & 1ull)
#define ZERO(n) (GET(P0, POS(n)) & ~GET(P1, POS(n)) & 1ull)
FN void solo(u64 *P1, E *s, const int *q, int *o, TABS, const int cap) {
  u64 *P0 = P1 + 1 + GW, *X1 = P0 + 1 + GW, *X0 = X1 + GW, *dirty = X0 + GW, *next = dirty + GW, *AF = next + GW;
  for (int w = 0; w <= GW; w++) { P1[w] = ~0ull; P0[w] = ~0ull; }  // 初めは全部が不定（0 語目は行の初めに毎回入れる）
  for (int w = 0; w < GW; w++) { dirty[w] = ~0ull; AF[w] = 0; }
  if (G % 64) dirty[GW - 1] = (1ull << (G % 64)) - 1;
  el_init(s, q, sc, fm);
  for (int h = 1; h <= 2; h++) {
    const int f = q[h];
    for (int k = 0; k < KI; k++) { const int g = FI[(f * KI + k) * 3]; if (g < G) AF[g >> 6] |= 1ull << (g & 63); }
    for (int k = 0; k < KO; k++) { const int g = FO[(f * KO + k) * 2]; if (g < G) AF[g >> 6] |= 1ull << (g & 63); }
  }
  int ign = 0, deferred = 0;
  for (int t = 0; ; t++) {
    u32 d; int pre;
    const int kind = el_begin(s, EVM, EVV, EM, &d, &pre);
    if (!kind) break;
    P1[0] = 1ull | (u64)s->cur << 2 | 1ull << (NI - 2); P0[0] = ~P1[0];   // VCC = 1、GND = 0、入力、K = 1、KN = 0
    while (d) { const int i = CTZ32(d); d &= d - 1; for (int w = 0; w < GW; w++) dirty[w] |= fan[(2 + i) * GW + w]; }
    for (int k = 1; ; k++) {                                      // 整定するまで 1 段ずつ。入力が変わったゲートだけを、変わる前の値から評価する
      u64 any = 0;
      for (int w = 0; w < GW; w++) {
        u64 dw = dirty[w], x1 = 0, x0 = 0;
        while (dw) {
          const int b = CTZ64(dw), g = w * 64 + b; dw &= dw - 1;
          const int i0 = POS(in0[g]), i1 = POS(in1[g]);
          u64 a1 = GET(P1, i0), a0 = GET(P0, i0), b1 = GET(P1, i1), b0 = GET(P0, i1), mo = 0, co = 0, y1, y0;
          if (AF[w] >> b & 1) {
            u64 ma = 0, ca = 0, mb = 0, cb = 0;
            for (int h = 1; h <= 2; h++) {
              const int f = q[h];
              for (int j = 0; j < KI; j++) {
                const i16 *r = FI + (f * KI + j) * 3;
                if (r[0] != g) continue;
                if (r[1] == 0) { ma = 1; if (r[2] == 1) ca = 1; } else if (r[1] == 1) { mb = 1; if (r[2] == 1) cb = 1; }
              }
              for (int j = 0; j < KO; j++) { const i16 *r = FO + (f * KO + j) * 2; if (r[0] == g) { mo = 1; if (r[1] == 1) co = 1; } }
            }
            a1 = (a1 & ~ma) | ca; a0 = (a0 & ~ma) | (ma & ~ca); b1 = (b1 & ~mb) | cb; b0 = (b0 & ~mb) | (mb & ~cb);
          }
          if (g < NA) { y1 = a1 & b1; y0 = a0 | b0; } else if (g < NB) { y1 = a0 | b0; y0 = a1 & b1; } else { y1 = a1 | b1; y0 = a0 & b0; }
          y1 = (y1 & ~mo) | co; y0 = (y0 & ~mo) | (mo & ~co);
          x1 |= (y1 & 1ull) << b; x0 |= (y0 & 1ull) << b;
        }
        X1[w] = x1; X0[w] = x0; any |= dirty[w] & ((x1 ^ P1[1 + w]) | (x0 ^ P0[1 + w]));
      }
      const int chv = any != 0 && !ign, stop = k >= cap && chv;   // 上限: 変わり続けていれば印を付け、この段は入れずに抜ける
      for (int w = 0; w < GW; w++) next[w] = 0;
      for (int w = 0; w < GW; w++) {
        u64 c = dirty[w] & ((X1[w] ^ P1[1 + w]) | (X0[w] ^ P0[1 + w]));
        if (stop) { next[w] |= c; continue; }
        P1[1 + w] = (P1[1 + w] & ~dirty[w]) | X1[w]; P0[1 + w] = (P0[1 + w] & ~dirty[w]) | X0[w];
        while (c) { const int g = w * 64 + CTZ64(c); c &= c - 1; for (int v = 0; v < GW; v++) next[v] |= fan[(NI + g) * GW + v]; }
      }
      for (int w = 0; w < GW; w++) dirty[w] = next[w];
      if (stop) { deferred = 1; ign = 1; break; }
      if (!chv) break;
    }
    u64 ot[NT]; for (int i = 0; i < NT; i++) ot[i] = ONE(T_NET(i));
    el_end(s, t, kind == 1, 0, (u64)pre, ZERO(N_WE), ONE(N_WE), ZERO(N_WR), ONE(N_WR), ONE(N_DRIVE), ZERO(N_DRIVE), ONE(N_SENSE), ZERO(N_PWR), ZERO(N_READY), ot);
  }
  const u64 fine = ONE(N_TOKEN) & ONE(N_USED) & ONE(N_WE) & ONE(N_RCOK) & ONE(N_ONTIME) & ONE(N_READY) & ONE(N_SEEN) & ~ZERO(N_BADR) & 1ull;
  el_judge(s, (int)fine, deferred, o);
}
#ifdef __CUDACC__
extern "C" __global__ void go(TABS, const int *q, int *o, const int total, const int cap) {
  __shared__ u64 work[BLK * SW]; __shared__ E el[BLK];
  const int t = blockIdx.x * BLK + threadIdx.x;
  if (t < total) solo(work + threadIdx.x * SW, el + threadIdx.x, q + (u64)t * 3, o + (u64)t * 3, PASS, cap);
}
#else
extern "C" void go(TABS, const int *q, int *o, u64 *work, u8 *elbuf, const int from, const int to, const int cap) {
  for (int t = from; t < to; t++) solo(work, (E *)elbuf, q + (u64)t * 3, o + (u64)t * 3, PASS, cap);
}
#endif
#endif
'''


def build(M):
    """模型 1 つ分の表と、組んだ C。"""
    key = id(M['in0'])
    if key in BUILT:
        return BUILT[key]
    G, INP, net, timers, K = M['G'], M['INP'], M['net'], M['timers'], M['K']
    NV = len(INP); NI = NV + 4; NN = NI + G; GW = -(-G // 64); ix = {n: i for i, n in enumerate(INP)}
    EV, EM = M['EV'], M['EM']
    assert NV <= 32 and set(np.unique(EV).tolist()) <= {0, 1, 255} and set(np.unique(EM[:, :, :3]).tolist()) <= {0, 1, 255} and EV.shape[1] < 32767
    sh = np.left_shift(np.uint32(1), np.arange(NV, dtype=np.uint32))
    EVM = ((EV != 255) * sh).sum(-1).astype(np.uint32); EVV = ((EV == 1) * sh).sum(-1).astype(np.uint32)
    fan = np.zeros((NN, GW), np.uint64)
    for g in range(G):
        for n in (int(M['in0'][g]), int(M['in1'][g])):
            fan[n, g // 64] |= np.uint64(1 << (g % 64))
    tabs = [M['in0'].astype(np.int32), M['in1'].astype(np.int32), fan, M['FI'].astype(np.int16), M['FO'].astype(np.int16), EVM, EVV, EM.astype(np.uint8),
            np.stack([M['slen'], M['down'], M['cstop']], 1).astype(np.int32), np.array([[f['mode'], f['rc2']] for f in M['faults']] + [[0, 0]], np.int32)]
    tabs = [np.ascontiguousarray(x) for x in tabs]
    WPT = 2 + 7 * GW if SOLO else 2 * NN + 8 * G + 2 * GW
    blk = max(1, min(BLK, 48 * 1024 // (WPT * 8 + ESZ)))
    d = dict(G=G, NI=NI, NV=NV, NN=NN, GW=GW, NA=M['nA'], NB=M['nA'] + M['nN'], NT=len(timers), KI=M['FI'].shape[1], KO=M['FO'].shape[1], L=EV.shape[1], SW=WPT, BLK=blk, ESZ=ESZ,
             IX_WATCH=ix['WATCH'], IX_LOG=ix['LOG'], IX_HOT=ix['HOT'], IX_HOT2=ix['HOT2'], IX_STOP=ix['STOP'], IX_INIT=ix['INIT_n'], IX_TICK=ix['TICK'], IX_LOE=ix['LOE_n'], IX_PWE=ix['PWE_n'],
             N_WE=net['WE_n'], N_WR=net['WR_n'], N_DRIVE=net['DRIVE'], N_SENSE=net['SENSE'], N_PWR=net['PWR'], N_READY=net['READY'], N_TOKEN=net['TOKEN'], N_USED=net['USED'],
             N_RCOK=net['RC_OK'], N_ONTIME=net['ON_TIME'], N_SEEN=net['SEEN'], N_BADR=net['BADR_n'], K_LIMIT=K['LIMIT'], K_OFF=K['OFF'], K_LONG=K['LONG'], K_LIM=K['lim'])
    arr = lambda name, v: f"#define {name}(i) ({' '.join(f'(i) == {k} ? {x} :' for k, x in enumerate(v))} 0)\n"      # 期限ごとの定数（期限は 2〜4 本）
    head = ''.join(f'#define {k} {v}\n' for k, v in d.items()) + ('#define SOLO\n' if SOLO else '')
    head += arr('T_IN', [ix[n] for n, _, _ in timers]) + arr('T_NEG', [int(n.endswith('_n')) for n, _, _ in timers]) + arr('T_NET', [net[c] for _, c, _ in timers]) + arr('T_N', [n for _, _, n in timers])
    code = head + BODY
    t0 = time.time()
    if GPU:
        os.environ.setdefault('CUDA_HOME', str(Path(torch.__file__).parent))  # CUDA の開発用の一式が無い端末では、torch が NVRTC に渡す include の場所を作れずに止まる（この C は何も include しない）
        go = torch.cuda._compile_kernel(code, 'go')
        view = {np.dtype(np.uint64): np.int64, np.dtype(np.uint32): np.int32}
        tabs = [torch.from_numpy(x.view(view.get(x.dtype, x.dtype))).cuda() for x in tabs]
    else:
        tmp = Path(tempfile.mkdtemp())
        (tmp / 'k.cpp').write_text(code, 'utf-8')
        subprocess.run(['g++', '-O2', '-march=native', '-shared', '-fPIC', '-w', '-o', tmp / 'k.so', tmp / 'k.cpp'], check=True)
        go = ctypes.CDLL(str(tmp / 'k.so')).go
    what = f'要素 1 つの作業域 {WPT * 8 + ESZ} バイト' if SOLO else f'1 語（64 要素）の作業域 {(WPT * 8 + 64 * ESZ) // 1024} KB'
    print(f"  （C を組む {time.time() - t0:.1f} 秒。{'GPU' if GPU else 'CPU'}、ゲート {G}、{what}）", file=sys.stderr)
    BUILT[key] = go, tabs, WPT, blk
    return BUILT[key]


def simulate(xp, M, scene, fa, fg, cap=512, trace=False, stats=None):
    """pair_gpu.py の simulate と同じ引数・同じ返り値（iters と ticks は目安）。行の記録（trace）が要るときは pair_gpu.py のものを呼ぶ。"""
    if trace:
        return OLD(xp, M, scene, fa, fg, cap=cap, trace=True, stats=stats)
    go, tabs, WPT, blk = build(M)
    B0 = len(scene); per = 1 if SOLO else 64; T = -(-B0 // per); nf = M['nf']
    q = np.empty((T * per, 3), np.int32); q[:, 0] = 0; q[:, 1:] = nf
    q[:B0, 0], q[:B0, 1], q[:B0, 2] = scene, fa, fg
    if GPU:
        res = []
        for s in range(0, B0, LAUNCH):                            # 1 回の起動を短くして、画面のドライバの打ち切り（この端末は 8 秒）に掛からないようにする
            part = torch.from_numpy(q[s:s + LAUNCH]).cuda(); n = part.shape[0]
            o = torch.empty((n, 3), dtype=torch.int32, device='cuda')
            go(grid=(-(-n // blk), 1, 1), block=(blk, 1, 1), args=[*tabs, part, o, n, int(cap)])
            res.append(o.cpu().numpy())
        o = np.concatenate(res) if res else np.empty((0, 3), np.int32)
    else:
        o = np.empty((T * per, 3), np.int32)
        ptr = [ctypes.c_void_p(x.ctypes.data) for x in (*tabs, q, o)]
        cut = [T * k // CORES for k in range(CORES + 1)]

        def job(k):                                               # C を呼ぶ間は Python の錠が外れるので、スレッドで芯の数だけ並べる
            w, e = np.empty(WPT, np.uint64), np.empty(per * ESZ, np.uint8)
            go(*ptr, ctypes.c_void_p(w.ctypes.data), ctypes.c_void_p(e.ctypes.data), cut[k], cut[k + 1], int(cap))
        with ThreadPoolExecutor(CORES) as pool:
            list(pool.map(job, range(CORES)))
    out = {k: (o[:B0, 0] >> i & 1).astype(bool) for i, k in enumerate(KEYS)}
    out['m'], out['nrows'] = o[:B0, 1].copy(), o[:B0, 2].copy()
    out['iters'], out['ticks'] = 0, int(out['nrows'].max()) if B0 else 0
    return out


def same(path, count, caps=(64, 512)):
    """標本の要素（場面・故障 2 つ・故障 1 つ・故障なし）で、pair_gpu.py の simulate（numpy）と 1 つずつ比べる。上限は 64 回と 512 回（小さい上限を足すと、整定しない要素の扱いも比べられる）。"""
    M = PG.load(path); nf = M['nf']; rng = np.random.default_rng(1227)
    A, Gs = PG.pair_list(M); pick = rng.integers(0, len(A), count)
    scene, fa, fg = rng.integers(0, len(M['slen']), count), A[pick], Gs[pick]
    one, none = rng.random(count) < 0.1, rng.random(count) < 0.01
    fg = np.where(one | none, nf, fg); fa = np.where(none, nf, fa)
    order = np.argsort(M['slen'][scene], kind='stable'); scene, fa, fg = scene[order], fa[order], fg[order]      # run_all と同じく、場面の長さの順に並べる
    simulate(None, M, scene[:64], fa[:64], fg[:64])                # 組む時間を除く
    diff = 0
    for cap in caps:
        t0 = time.time(); new = simulate(None, M, scene, fa, fg, cap=cap); t1 = time.time()
        old = OLD(PG.NP(), M, scene, fa, fg, cap=cap); t2 = time.time()
        keys = [k for k, v in old.items() if isinstance(v, np.ndarray)]
        assert sorted(keys) == sorted(k for k, v in new.items() if isinstance(v, np.ndarray)) and all(new[k].dtype == old[k].dtype for k in keys), [(k, new[k].dtype, old[k].dtype) for k in keys]
        live = ~old['deferred']
        bad = {k: int((new[k] != old[k])[live | (k == 'deferred')].sum()) for k in keys}
        diff += sum(bad.values())
        print(f"{Path(path).name} 上限 {cap} 回: {count:,} 要素、違い {sum(bad.values())} {({k: v for k, v in bad.items() if v}) or ''}、{t1 - t0:.2f} 秒（pair_gpu.py の numpy は {t2 - t1:.1f} 秒）、"
              f"立った数 {({k: int(old[k].sum()) for k in keys if old[k].dtype == bool})}、行の合計 {int(old['nrows'].sum()):,}", flush=True)
    return diff


def speed(path, count):
    """速さだけを測る（標本の要素。答えは比べない）。"""
    M = PG.load(path); rng = np.random.default_rng(1227)
    A, Gs = PG.pair_list(M); pick = rng.integers(0, len(A), count)
    scene = np.sort(rng.integers(0, len(M['slen']) - 1, count))
    simulate(None, M, scene[:64], A[pick[:64]], Gs[pick[:64]])
    t0 = time.time(); r = simulate(None, M, scene, A[pick], Gs[pick]); dt = time.time() - t0
    print(f"{count:,} 要素（{'GPU、1 回の起動は ' + format(LAUNCH, ',') + ' 要素まで、1 ブロック ' + str(BLK) + ' スレッド' if GPU else 'CPU ' + str(CORES) + ' 本'}）: {dt:.2f} 秒、毎秒 {count / dt:,.0f} 要素、行の合計 {int(r['nrows'].sum()):,}", flush=True)


def diff(a, b):
    x, y = np.load(a), np.load(b); bad = 0
    assert sorted(x.files) == sorted(y.files), (x.files, y.files)
    for k in x.files:
        if k == 'again' and x[k].shape != y[k].shape:              # 束の切り方が違うときは、合計で比べる
            ok = int(x[k].sum()) == int(y[k].sum())
        else:
            ok = x[k].shape == y[k].shape and x[k].dtype == y[k].dtype and bool((x[k] == y[k]).all())
        bad += not ok
        print(f"  {k}: {'同じ' if ok else '違う'}（{x[k].dtype} {x[k].shape}、合計 {int(x[k].sum()):,}／{int(y[k].sum()):,}）")
    print(f'配列 {len(x.files)} 本のうち、違うもの {bad} 本')
    return bad


if __name__ == '__main__':
    if sys.argv[1] == 'same':
        sys.exit(same(sys.argv[2], int(sys.argv[3]), *([tuple(map(int, sys.argv[4:]))] if sys.argv[4:] else [])) > 0)
    if sys.argv[1] == 'speed':
        LAUNCH = int(sys.argv[4]) if sys.argv[4:] else LAUNCH; BLK = int(sys.argv[5]) if sys.argv[5:] else BLK
        sys.exit(speed(sys.argv[2], int(sys.argv[3])))
    if sys.argv[1] == 'diff':
        sys.exit(diff(sys.argv[2], sys.argv[3]) > 0)
    PG.simulate = simulate
    PG.main(sys.argv[1:])
