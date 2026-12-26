#!/usr/bin/env python3
"""書込み保護の比較用の形（slot＋wait）で、D152 の違反になる故障 2 つの組の「片方ずつ」が、どの線で・どの場面で見えるかを並べる（机上。審査待ち）。

枠の担当の議題 3 の案 3（両方の側の打ち切りを単独で試し、効かなければ印を出す）を見積もるための材料。点検の回路は作っていない。
模型と判定は ../2026-12-24_pair_gpu/pair_gpu.py（もとは ../2026-12-22_select_guard/check_select.mjs）をそのまま使い、足や線は変えない。

    python3 -B side_check.py model.json model.npz out.npz        （model.* と out.npz は pair_gpu の README 4 章の手順で作る）

見るもの:
  1. D152 の違反が新しく出る組を、2 つの側（A の打ち切りの側・B の打ち切りの側）に分ける。分かれなければ止まる。
  2. 側の故障を 1 つずつ入れ、IC の足につながる線の全部（入力の線を除く）を、正常な 1 語と 675 場面で、故障なしと比べる。
     比べ方は「線ごとの値の移り変わりの並び」（同じ値が続く行は 1 つに畳む）。行が 1 つずれるだけの違いは数えない（見える側に甘くしない）。
  3. A の線と B の線の対（TOKEN と PASS2 など）が、故障なしで同じ動きをするか。対を比べるだけの点検が成り立つかの目安。
  4. 点検に使う場面を少なく選ぶ（欲張り法。最小とは限らない）。「書かない場面」は、故障なしでも、その故障を入れても SRAM に届く書込み（WR_n = L）が
     1 度も出ない場面だけを使った場合。取引ごとの点検には、この条件が要る（点検が記憶を書き換えてはいけない）。
  5. 同じ選び方を「場面の終わりの値」だけで行う（途中の動きを見張らず、場面が終わった時に線を 1 回読むだけの点検で足りるか）。
"""
import json, re, sys
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "2026-12-24_pair_gpu"))
import pair_gpu as P                                    # noqa: E402

PIN = re.compile(r"n?[A-Z][A-Z0-9]*(_[A-Z0-9]+)*(_n)?")
TWINS = (("TOKEN", "PASS2"), ("SLOTA", "SLOTB"), ("PASTA_n", "PASTB_n"), ("FSEENA", "FSEENB"), ("T2A_n", "T2B_n"), ("EXPA_n", "EXPB_n"), ("HOT", "HOT2"),
         ("TRIP_n", "TRIP2_n"), ("SAFE", "SAFE2"), ("KEEP", "KEEP2"), ("DRIVE", "SENSE"), ("PULSE", "OPEN"))


def nets(src, M):
    """IC の足につながる線の名前と番号（prep と同じ並べ方）。NC1・NC2 は除く。"""
    d = json.load(open(src, encoding="utf-8")); base = d["base"]; kinds = ("AND", "NAND", "OR")
    order = sorted(range(len(base)), key=lambda i: kinds.index(base[i]["model"]))
    idx = {n: i for i, n in enumerate(d["inputs"])}
    for i, g in enumerate(order): idx[base[g]["out"]] = len(M["INP"]) + 4 + i
    assert all(idx[n] == M["net"][n] for n in M["net"])
    out = [n for g in base for n in [g["out"]] if PIN.fullmatch(n) and not n.startswith("NC")]
    return out, [n for n in M["INP"] if n in ("HOT", "HOT2", "EXPA_n", "EXPB_n")], idx          # 入力のうち、回路の状態で決まる 4 本（RC の模型）も見る


def runs(xp, M, fault, scenes):
    """故障 1 つを全部の場面に入れ、場面ごとに「線ごとの値の移り変わり」を返す。"""
    nf = M["nf"]; r = P.simulate(xp, M, scenes, [fault] * len(scenes), [nf] * len(scenes), cap=512, trace=True)
    act = np.stack([a for a, _ in r["rows"]]); v = np.stack([x for _, x in r["rows"]])          # (行, 場面)、(行, 線, 場面)
    out = []
    for e in range(len(scenes)):
        if r["deferred"][e]: out.append(None); continue
        x = v[act[:, e], :, e]                                                                  # (行, 線)
        out.append([tuple(c[np.r_[True, c[1:] != c[:-1]]]) for c in x.T])
    return out


def main(src, npz, res):
    M = P.load(npz); xp = P.NP(); z = np.load(res); F = M["faults"]; nf = M["nf"]; S = len(M["slen"]) - 1
    names, rc, idx = nets(src, M); watch = names + rc
    M["names"] = watch; M["nameidx"] = [idx[n] for n in watch]
    # 1. 2 つの側
    A, G = z["fa"], z["fg"]; hit = z["b"] > 0; sq = z["squiet"][:nf]
    adj = {}
    for a, g in zip(A[hit], G[hit]): adj.setdefault(int(a), set()).add(int(g)); adj.setdefault(int(g), set()).add(int(a))
    col = {}
    for s0 in adj:
        if s0 in col: continue
        col[s0] = 0; todo = [s0]
        while todo:
            u = todo.pop()
            for w in adj[u]:
                if w not in col: col[w] = 1 - col[u]; todo.append(w)
                assert col[w] != col[u], "2 つの側に分かれない"
    comp = len({min(_reach(adj, s)) for s in adj})
    flip = next(col[i] for i in col if F[i]["name"].startswith("RX")); side = {i: "A" if c == flip else "B" for i, c in col.items()}
    print(f"D152 の違反が新しく出る組 {int(hit.sum())}（故障 {len(adj)} 種。つながったかたまり {comp} つ）。2 つとも単独では気づけない組 {int((hit & sq[A] & sq[G]).sum())}")
    for s in "AB":
        m = sorted(i for i in side if side[i] == s)
        print(f"- {s} の側 {len(m)} 種（単独では気づけない {sum(sq[i] for i in m)} 種）: " + "、".join(F[i]["name"] + ("" if sq[i] else "〔気づける〕") for i in m))
    # 2. 片方ずつの見え方
    scenes = list(range(S + 1)); base = runs(xp, M, nf, scenes); assert all(b is not None for b in base)
    kind = [M["KIND"][k] for k in M["kind"][:S]]
    quiet = sorted(i for i in side if sq[i]); see = {}; kept = {}
    print(f"\n見る線 {len(watch)} 本（IC の足につながる線 {len(names)} 本と、RC の模型の線 {len(rc)} 本）。場面は正常な 1 語と {S} 場面\n")
    print("|側|故障（単独では気づけない）|正常な 1 語で違う線|675 場面のどれかで違う線|違う場面の数|違う場面の種類|\n|---|---|---|---|---:|---|")
    for i in quiet:
        got = kept[i] = runs(xp, M, i, scenes)
        d = [set() if g is None else {watch[k] for k in range(len(watch)) if g[k] != b[k]} for g, b in zip(got, base)]
        see[i] = d; one = d[S]; any_ = set().union(*d[:S]); ns = [s for s in range(S) if d[s]]
        ks = sorted({kind[s] for s in ns})
        print(f"|{side[i]}|{F[i]['name']}|{'、'.join(sorted(one)) or '無い'}|{'、'.join(sorted(any_)) or '無い'}|{len(ns)}|{'、'.join(ks) or '—'}|", flush=True)
    # 見る線を少なく選ぶ（欲張り法。最小とは限らない）
    for title, pick in (("正常な 1 語だけ", lambda d: d[S]), ("675 場面のどれか", lambda d: set().union(*d[:S])), ("時計が止まる場面（TICKの停止・両方の停止）だけ", lambda d: set().union(*[d[s] for s in range(S) if "停止" in kind[s] and "離脱" not in kind[s] and "電源" not in kind[s] and "初期化" not in kind[s]]))):
        left = {i: pick(see[i]) for i in quiet}; none = sorted(i for i in left if not left[i]); chosen = []
        left = {i: v for i, v in left.items() if v}
        while left:
            n = max(watch, key=lambda n: sum(n in v for v in left.values())); c = [i for i, v in left.items() if n in v]
            chosen.append(f"{n}（{len(c)} 種）"); left = {i: v for i, v in left.items() if n not in v}
        print(f"\n- {title}: 違いが出る故障 {len(quiet) - len(none)}／{len(quiet)} 種。線を欲張りに選ぶと {len(chosen)} 本: " + "、".join(chosen)
              + ("。どの線にも出ない: " + "、".join(f"{F[i]['name']}（{side[i]}）" for i in none) if none else ""))
    # 3. A の線と B の線の対
    print("\n|A の線・B の線|故障なしで動きが違う場面（正常な 1 語／675 場面）|気づけない故障のうち、故障なしで同じ動きの場面で対がずれるもの（A の側／B の側）|\n|---|---|---|")
    w = {n: k for k, n in enumerate(watch)}
    for a, b in TWINS:
        if a not in w or b not in w: print(f"|{a}・{b}|線が無い|—|"); continue
        same = [base[s][w[a]] == base[s][w[b]] for s in scenes]; cnt = {"A": 0, "B": 0}
        for i in quiet:
            if any(same[s] and g is not None and g[w[a]] != g[w[b]] for s, g in zip(scenes, kept[i])): cnt[side[i]] += 1
        print(f"|{a}・{b}|{'違う' if not same[S] else '同じ'}／{S - sum(same[:S])}|{cnt['A']}／{cnt['B']}|", flush=True)

    # 4. 場面を少なく選ぶ
    sc = json.load(open(src, encoding="utf-8"))["scenes"]; iw = w["WR_n"] if "WR_n" in w else None
    wrote = lambda r, s: r[s] is None or 0 in r[s][iw]
    text = lambda s: "正常な 1 語" if s == S else f"{kind[s]} " + json.dumps({k: v for k, v in sc[s]["x"].items() if k != "down"}, ensure_ascii=False, separators=(",", ":"))
    dry = [s for s in scenes if not wrote(base, s)]
    print(f"\n故障なしで SRAM に届く書込みが 1 度も出ない場面 {len(dry)}／{S + 1}")
    dryset = set(dry); any_ok = lambda i, s: True; dry_ok = lambda i, s: s in dryset and not wrote(kept[i], s)
    end = {i: [set() if g is None else {watch[k] for k in range(len(watch)) if g[k][-1] != b[k][-1]} for g, b in zip(kept[i], base)] for i in quiet}
    for title, ok, see in (("書く場面も使う", any_ok, see), ("書かない場面だけ", dry_ok, see), ("書く場面も使い、場面の終わりの値だけを見る", any_ok, end), ("書かない場面だけで、終わりの値だけを見る", dry_ok, end)):
        left = {i: {s for s in scenes if see[i][s] and ok(i, s)} for i in quiet}
        none = [i for i in quiet if not left[i]]; left = {i: v for i, v in left.items() if v}; used = []
        while left:
            s = max(scenes, key=lambda s: sum(s in v for v in left.values())); c = [i for i, v in left.items() if s in v]
            used.append((s, c)); left = {i: v for i, v in left.items() if s not in v}
        print(f"\n- {title}: {len(quiet) - len(none)}／{len(quiet)} 種が {len(used)} 場面で見える。見えない: " + ("、".join(f"{F[i]['name']}（{side[i]}）" for i in none) or "無い"))
        for s, c in used:
            L = {i: see[i][s] for i in c}; ch = []
            while L:
                n = max(watch, key=lambda n: sum(n in v for v in L.values())); ch.append(n); L = {i: v for i, v in L.items() if n not in v}
            print(f"  - {text(s)}: {len(c)} 種（見る線 {'・'.join(ch)}）: " + "、".join(f"{F[i]['name']}" for i in c))


def _reach(adj, s):
    seen = {s}; todo = [s]
    while todo:
        for w in adj[todo.pop()]:
            if w not in seen: seen.add(w); todo.append(w)
    return seen


if __name__ == "__main__":
    if len(sys.argv) != 4: sys.exit(__doc__)
    main(*sys.argv[1:])
