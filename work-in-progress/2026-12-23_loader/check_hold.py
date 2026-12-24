"""ローダの配線（card.json）で、FF の時計の縁とデータの変化が同じ元の縁から来て競う経路を洗い出し、資料の保持時間と突き合わせる。

模型（sim_loader.py）を check_loader.py の操作で動かし、線が変わるたびに「どの縁から、どの IC の出力を通って来たか」を付けて回る。
FF の時計の縁の前後 W ns にデータ（または消去の解除）が変わり、両方が同じ元の縁（OSC の立下り）から来ていれば 1 件と数える。
元が別（キー・スイッチ・本体・記憶）のものは、時計と無関係に変わる入力として、配線から別に洗い出す。
操作は check_loader.py の 3 種類（1 個ずつ・同時押し・RUN と WI の競合）と、読み返しが合わず異常の記憶が立つ場合（miss）。
引数: 種の数（省くと 12）。slip を付けると、保持時間が外れた場合にどちらへ倒れるかの試験だけ。slip16 を付けると、桁送りの 4 本（U15 → U16）が外れた場合の試験だけ。電圧は見ない。動かした操作に出てこない経路は、配線から数えた一覧（同じ時計の線で動く FF どうし）と、走査の位置の表で補う。
"""
import random, sys
from multiprocessing import Pool

import check_loader
from sim_loader import CARD, CLOCKS, FF, Sim, logic

W = 2000                # この幅 [ns] の中の前後を「競う」とみなす（OSC の 1 周期は 30,518 ns）
T0 = 4_000_000          # 投入時の初期化が済むまでは数えない（模型と同じ）
SEQ = {"74x74", "74x174", "74x175", "74x273", "74x161", "74x163", "74x393", "74x193"}
# 模型の FF 表に無い分。193 は LOAD_n（11 番）が H に戻るときにデータを離す。RELEASE は、消去・設定の線が H に戻る縁と時計の縁。
LATCH = {"74x193": ((15, 11), (1, 11), (10, 11), (9, 11))}
RELEASE = {"74x74": ((1, 3), (4, 3), (13, 11), (10, 11)), "74x174": ((1, 9),), "74x175": ((1, 9),), "74x273": ((1, 11),), "74x161": ((1, 2),)}
# 配線にはあるが、時計の縁では通らない経路（受ける IC, データの足, 時計の足, 送る FF の出力）。値は、その経路が必ず通る線。
# 配線から「この線を切れば経路が無くなること」、操作の全部で「時計の縁のとき、送る FF の出力を逆にしてもこの線が変わらないこと」を確かめ、
# 両方が成り立つときだけ「通らない」と数える。成り立たなければ「表に無い組」に入り、検査は通らない。
# U22.9 → U22.12: 異常の記憶 ERR は U23 を閉じて LOE_n を H にする。LOE_n は 541 の許可（WOE_n・MOE_n・UOE_n）になり、PD と比較を通って自分のデータ NE に戻る。
# 時計の VZ_n↑は ROW6_n↑で出る。そのとき U23 は ROW6_n で閉じていて、ERR が変わっても LOE_n は H のまま。
BLOCKED = {("U22", 12, 11, ("U22", 9)): "LOE_n"}
PULSE = {"74x74": (3, 11, 1, 13), "74x174": (9, 1), "74x175": (9, 1), "74x273": (11, 1), "74x163": (2,), "74x161": (2, 1), "74x393": (1, 13), "74x193": (4, 5, 11, 14)}


def _same(ys, ins): return {y: ins for y in ys}


# 出力の足 → その出力を動かしうる入力の足。FF は時計を先頭に置く。selfcheck() が模型の論理と突き合わせる。
DEPS = {
    "74x14": {2: (1,), 4: (3,), 6: (5,), 8: (9,), 10: (11,), 12: (13,)},
    "74x156": _same((7, 6, 5, 4), (1, 2, 13, 3)) | _same((9, 10, 11, 12), (15, 14, 13, 3)),
    "74x153": {7: (1, 14, 2, 6, 5, 4, 3)},
    "74x138": _same((15, 14, 13, 12, 11, 10, 9, 7), (1, 2, 3, 4, 5, 6)),
    "74x139": _same((4, 5, 6, 7), (1, 2, 3)) | _same((12, 11, 10, 9), (15, 14, 13)),
    "74x11": {12: (1, 2, 13), 6: (3, 4, 5), 8: (9, 10, 11)},
    "74x27": {12: (1, 2, 13), 6: (3, 4, 5), 8: (9, 10, 11)},
    "74x00": {3: (1, 2), 6: (4, 5), 8: (9, 10), 11: (12, 13)},
    "74x08": {3: (1, 2), 6: (4, 5), 8: (9, 10), 11: (12, 13)},
    "74x32": {3: (1, 2), 6: (4, 5), 8: (9, 10), 11: (12, 13)},
    "74x02": {1: (2, 3), 4: (5, 6), 10: (8, 9), 13: (11, 12)},
    "74x157": {4: (1, 15, 2, 3), 7: (1, 15, 5, 6), 9: (1, 15, 11, 10), 12: (1, 15, 14, 13)},
    "74x541": {20 - a: (1, 19, a) for a in range(2, 10)},
    "74x688": {19: (1, *range(2, 10), *range(11, 19))},
    "74x74": {5: (3, 1, 4), 6: (3, 1, 4), 9: (11, 13, 10), 8: (11, 13, 10)},
    "74x174": _same((2, 5, 7, 10, 12, 15), (9, 1)),
    "74x175": _same((2, 3, 7, 6, 10, 11, 15, 14), (9, 1)),
    "74x273": _same((2, 5, 6, 9, 12, 15, 16, 19), (11, 1)),
    "74x163": _same((14, 13, 12, 11), (2,)) | {15: (2, 10)},
    "74x161": _same((14, 13, 12, 11), (2, 1)) | {15: (2, 10, 1)},
    "74x393": _same((3, 4, 5, 6), (1, 2)) | _same((11, 10, 9, 8), (13, 12)),
    "74x193": _same((3, 2, 6, 7, 12, 13), (5, 4, 11, 14, 15, 1, 10, 9)),
    "74x4060": {},
}


def selfcheck(n=400):
    """DEPS に無い入力を動かしても、その出力が変わらないこと（模型の論理で、乱数の状態から）。"""
    r = random.Random(1)
    for part in sorted({c["part"] for c in CARD["components"] if "part" in c}):
        for _ in range(n):
            v = {i: r.getrandbits(1) for i in range(1, 21)}
            q = [r.getrandbits(4) for _ in range(8)]
            if part not in SEQ: q = [0] * 8
            base = logic(part, v.__getitem__, list(q), ())
            assert set(base) == set(DEPS[part]), part
            for i in range(1, 21):
                if i in base: continue
                w = dict(v); w[i] ^= 1
                got = logic(part, w.__getitem__, list(q), (i if w[i] else -i,))
                for y in base:
                    assert got[y] == base[y] or i in DEPS[part][y], (part, y, i)


KIND = {"OSC": "OSC", "RUN_K": "スイッチ", "RD_K": "スイッチ", "WR_K": "スイッチ", "POR_RC": "初期化", "RUN": "本体の RUN"}


class Trace(Sim):
    def __init__(s, *a, **k):
        s.cur, s.eclk, s.pairs, s.loose = {}, {}, {}, {}
        s.cpos, s.dpos, s.pw, s.chg, s.tick, s.lost, s.vague = {}, {}, {}, {}, 0, 0, 0
        s.nosc, s.cat, s.dat, s.same, s.blk = 0, {}, {}, {}, {}
        s.outs = {c["ref"]: set(DEPS[c["part"]]) for c in CARD["components"] if "part" in c}
        super().__init__(*a, **k)

    def chain(s, net, who):
        """いま net を変える who までの道筋。((元の種類, 時刻), 通った IC の出力の組)。"""
        if who not in s.ics:
            return ((KIND.get(net, "キー" if net.startswith("COL") else who) if who == "ext" else {"pmem": "LBUF_n", "mem": "記憶の PD"}.get(who, who), s.t), ())
        part, pin = s.ics[who]
        # 模型は、出力の値を「出す時刻の入力」で決める（sim_loader.py の go）。だから元は、その出力を動かしうる入力のうち、
        # いちばん後に動いたもの。組合せ回路では「その入力を戻すと出力も戻る」ものを先に採る。
        k = next(k for k in sorted(s.outs[who]) if pin[k] == net)
        seen = sorted(((s.cur[pin[i]][0], i) for i in DEPS[part][k] if pin[i] in s.cur), reverse=True)
        if not seen:
            s.lost += s.t > T0
            return (("不明", s.t), ())
        pick = seen[0][1]
        if part not in SEQ:
            now = logic(part, lambda n: s.v[pin[n]], s.q[who], ())[k]
            live = [i for _, i in seen if logic(part, lambda n: s.v[pin[n]] ^ (pin[n] == pin[i]), s.q[who], ())[k] != now]
            if live: pick = live[0]
            else:                                  # 絞れないとき、候補の元の縁が 2 つ以上あるものだけを数える
                since = s.cur[net][0] if net in s.cur else -1
                s.vague += s.t > T0 and len({s.cur[pin[i]][1][0] for t, i in seen if t >= since}) > 1
        c = s.cur[pin[pick]][1]
        return (c[0], c[1] + ((who, k),))

    def put(s, net, x, who):
        d = dict(s.drv.get(net, {})); d[who] = x
        vals = {y for y in d.values() if y is not None}
        if s.stuck.get(net, min(vals) if vals else 1) != s.v.get(net):
            s.cur[net] = (s.t, s.chain(net, who))
        super().put(net, x, who)
        if net == "OSC" and not s.v["OSC"]:      # 立下りで U2 が数える。S1〜S4 は S0 の立下りの後に動くので、先に数えておく
            q = s.q["U2"]; s.tick = ((q[1] + (q[0] == 0)) % 16) << 4 | q[0]; s.nosc += 1

    def note(s, r, d, c, side, dt, cd, cc):
        if cd[0] != cc[0]:
            k = (r, d, c, side, cd[0][0], cc[0][0]); s.loose[k] = min(s.loose.get(k, W), dt); return
        n = 0
        while n < min(len(cd[1]), len(cc[1])) and cd[1][n] == cc[1][n]: n += 1
        k = (r, d, c, side, cd[1][n:], cc[1][n:])
        lo, hi, cnt = s.pairs.get(k, (W, 0, 0))
        s.pairs[k] = (min(lo, dt), max(hi, dt), cnt + 1)

    def where(s, table, key, c, mine, other, k3):
        """走査の位置を書き留める。時計とデータが OSC の同じ周期の中で動いたら same にも入れる。"""
        table.setdefault(key, set()).add(s.tick if c[0][0] == "OSC" else c[0][0])
        if c[0][0] != "OSC": return
        mine[key] = s.nosc
        if other == s.nosc: s.same.setdefault(k3, set()).add(s.tick)

    def margin(s, r, ks):
        super().margin(r, ks)
        if s.t < T0: return
        part, pin = s.ics[r]
        for p in PULSE.get(part, ()):
            if (p in ks or -p in ks) and pin[p] not in ("VCC", "GND"):
                k = (r, p, int(-p in ks))             # 終わった側のレベル
                if (r, p) in s.chg: s.pw[k] = min(s.pw.get(k, 10**9), s.t - s.chg[r, p])
                s.chg[r, p] = s.t
        for key, gate in BLOCKED.items():      # 時計の縁のとき、送る FF の出力を逆にしても gate が変わらないか
            if key[0] == r and key[2] in ks:
                src = s.ics[key[3][0]][1][key[3][1]]
                g, k = next((g, k) for g in s.ics for k in s.outs[g] if s.ics[g][1][k] == gate)
                gp, gpin = s.ics[g]
                out = [logic(gp, lambda n: s.v[gpin[n]] ^ (flip and gpin[n] == src), s.q[g], ())[k] for flip in (0, 1)]
                b = s.blk.setdefault(key, [0, 0]); b[0] += 1; b[1] += out[0] != out[1]
        for d, c in FF.get(part, ()) + LATCH.get(part, ()) + RELEASE.get(part, ()):
            if pin[d] in ("VCC", "GND"): continue
            rel = (d, c) in RELEASE.get(part, ())
            if c in ks and pin[c] in s.cur:
                s.eclk[r, c] = s.cur[pin[c]]
                s.where(s.cpos, (r, c), s.eclk[r, c][1], s.cat, s.dat.get((r, d, c)), (r, d, c))
                if pin[d] in s.cur and s.t - s.cur[pin[d]][0] <= W and (not rel or s.v[pin[d]]):
                    s.note(r, d, c, "解除→縁" if rel else "前", s.t - s.cur[pin[d]][0], s.cur[pin[d]][1], s.eclk[r, c][1])
            if (d in ks or -d in ks and not rel) and pin[d] in s.cur:
                s.where(s.dpos, (r, d, c), s.cur[pin[d]][1], s.dat, s.cat.get((r, c)), (r, d, c))
                if (r, c) in s.eclk and s.t - s.eclk[r, c][0] <= W:
                    s.note(r, d, c, "縁→解除" if rel else "後", s.t - s.eclk[r, c][0], s.cur[pin[d]][1], s.eclk[r, c][1])


def miss(seed):
    """読み返しが合わない場合。PD0 を L に固定して、bit 0 が 1 の語を書く。異常の記憶（U22.9）が立つ縁を通す。"""
    s = check_loader.Sim(seed, lambda a: check_loader.OLD); s.switch(write=True)
    s.load(0x34, 0x2F01); s.fault("PD0", 0); s.press(check_loader.WI); check_loader.done(s)
    return 1, None if s.v["ERR"] else ("読み返しが合わないのに ERR が立たない", seed), s


def job(a):
    kind, seed = a
    check_loader.Sim = Trace
    n, bad, s = (globals().get(kind) or getattr(check_loader, kind))(seed)
    return bad, s.pairs, s.loose, s.cpos, s.dpos, s.same, s.pw, s.lost, s.vague, s.blk


class Slip(Sim):
    """保持時間が外れたとき。U6.14・U8.4 が、時計の縁で「同じ縁のあとの値」を取り込む（確率 rate）。"""
    who, rate, dice = (), 1.0, random.Random(0)

    def eval(s, r, ks):
        swap = {}
        if r in s.who and CLOCKS[s.ics[r][0]][0] in ks and s.dice.random() < s.rate:
            # U7 の 2 個目は D が VCC なので、KCK のあとの SEEN_n は必ず L。IDLE の次の値は SEEN_n（U8.3）
            swap = ({"SEEN_n": 0} if r == "U6" else {"A1_D": s.v["ONE"] & s.v["SEEN_n"] & s.v["EN"]} if r == "U8"
                    else {f"LD{4 + i}": s.v[f"LD{i}"] for i in range(4)})    # U16: LDCK のあとの LD4〜7 は、前の LD0〜3
        old = {n: s.v[n] for n in swap}; s.v.update(swap)
        super().eval(r, ks)
        s.v.update(old)


def slip(a):
    """キーを 16 回押す。1 回ごとに「正しく 1 回動く」か「何も起きない」のどちらかであること。"""
    who, rate, seed = a
    Slip.who, Slip.rate, Slip.dice = who, rate, random.Random(seed)
    s = Slip(seed, lambda a: check_loader.OLD); r = random.Random(seed); s.switch(write=True); took = lost = 0
    for _ in range(16):
        m = check_loader.Model(s); s.watch, s.log = check_loader.ACT, []
        k = r.choice([*range(16), check_loader.AS, check_loader.WI, check_loader.WI, check_loader.RI, check_loader.RD])
        s.press(k)
        acts = sum(x == (net == "LDCK") for _, net, x in s.log)
        if acts: m.key(k, True)
        if not check_loader.done(s) or acts > 1 or m.diff(s) or s.bad or s.v["ERR"]: return who, rate, took, lost, (seed, k, acts, m.diff(s)[:3])
        took += acts; lost += 1 - acts
    return who, rate, took, lost, None


def slip16(a):
    """桁送りの 4 本（U16.3・4・7・8）が後の値を取り込むとき。数字キーを 24 回押し、入力語が「正しい語」か「見立ての語」のどちらかであること。"""
    rate, seed = a
    Slip.who, Slip.rate, Slip.dice = ("U16",), rate, random.Random(seed)
    s = Slip(seed, lambda a: check_loader.OLD); r = random.Random(seed); s.switch(write=False); right = wrong = 0
    la, mem = s.num("LC", 8), {x: s.word(x) for x in range(256)}
    for _ in range(24):
        old, k = s.num("LD", 16), r.randrange(16); s.press(k)
        good = (old << 4 | k) & 0xFFFF
        slid = good & 0xF0FF | (old & 15) << 8                   # 上から 2 桁目に、1 つ下でなく 2 つ下の桁の前の値
        now = s.num("LD", 16)
        if not check_loader.done(s) or s.bad or s.v["ERR"] or now not in (good, slid) or s.num("LC", 8) != la or any(s.word(x) != mem[x] for x in range(256)):
            return rate, right, wrong, (seed, k, hex(old), hex(now), hex(good), hex(slid))
        if rate == 1.0 and now != slid: return rate, right, wrong, (seed, k, "毎回のはずが外れた", hex(old), hex(now))
        right += now == good; wrong += now != good
    return rate, right, wrong, None


# ---- 配線から: FF のデータの元をさかのぼる。返すのは、行き当たった FF の出力と、IC が出していない線（時計と無関係に変わりうる）
ICS = {c["ref"]: (c["part"], {int(k): v for k, v in c["pins"].items()}) for c in CARD["components"] if "part" in c}
ALSO = {f"PD{i}" for i in range(16)}       # J12。記憶も出す


def cone(net, seen):
    if net in seen or net in ("VCC", "GND"): return set(), set()
    seen.add(net)
    ffs, ext = set(), set()
    drv = [(r, k) for r, (p, pin) in ICS.items() for k in DEPS[p] if pin[k] == net]
    if not drv or net in ALSO: ext.add(net)
    for r, k in drv:
        part, pin = ICS[r]
        if part in SEQ: ffs.add((r, k))
        for i in DEPS[part][k] if part not in SEQ else (10,) if (part, k) in (("74x163", 15), ("74x161", 15)) else ():
            a, b = cone(pin[i], seen); ffs |= a; ext |= b
    return ffs, ext


# ---- 資料の値 [ns]。th は保持時間、lo・typ は時計から出力（U11 は入力から出力）の最小・代表。lo の None は資料に値が無い。
# 型番の決まっていない所（card.json の「HCT 級」。U7・U11）は、TI の DIP の型で読んだ。代表値の条件は型ごとに違う（CD は 5 V・15 pF、SN は 4.5 V・50 pF）。
# SN74HCT273 のこの版の表は 2 行とも入力の欄が CLR で、CLK → Q の行を選べない。2 行の代表 15・17 ns の小さい方を置いた（判定には使わない）。
DS = {
    "U6": ("SN74HCT273N", dict(th=0, lo=None, typ=15), "SCLS068H p.5・p.6"),
    "U7": ("SN74HCT74N", dict(th=0, lo=None, typ=20), "SCLS169G p.5・p.6"),
    "U8": ("SN74HCT273N", dict(th=0, lo=None, typ=15), "SCLS068H p.5・p.6"),
    "U11": ("CD74HCT11E", dict(lo=None, typ=11), "SCHS405 p.5"),
    "U15": ("SN74HCT273N", dict(th=0, lo=None, typ=15), "SCLS068H p.5・p.6"),
    "U16": ("SN74AHCT273N", dict(th=0, lo=1, typ=6.5), "SCLS375G p.5・p.6"),
}


def hops(h): return " → ".join(f"{r}.{k}" for r, k in h) or "（同じ線）"


def spots(x):
    """走査の位置の集まりを「P6: S0〜19」の形に。OSC から来ていないものは名前で。"""
    by = {}
    for t in sorted(a for a in x if isinstance(a, int)): by.setdefault(t & 7, []).append(t >> 3)
    out = []
    for p, ss in sorted(by.items()):
        runs, a = [], ss[0]
        for u, v in zip(ss, ss[1:] + [None]):
            if v != u + 1: runs.append(f"{a}" if a == u else f"{a}〜{u}"); a = v
        out.append(f"P{p}: S" + "・".join(runs))
    return "、".join(out + sorted(a for a in x if not isinstance(a, int))) or "動かない"


if __name__ == "__main__":
    selfcheck()
    if "slip" in sys.argv:
        tally, bad = {}, []
        with Pool(3) as pool:
            for who, rate, took, lost, b in pool.imap_unordered(slip, [(w, p, i) for w in (("U6",), ("U8",), ("U6", "U8")) for p in (1.0, 0.5) for i in (1, 2, 3)]):
                t = tally.setdefault((who, rate), [0, 0]); t[0] += took; t[1] += lost; bad += [b] * bool(b)
        for (who, rate), (took, lost) in sorted(tally.items()):
            print(f"{'・'.join(who)} が {rate:.0%} の割合で後の値を取り込む: 正しく動いた {took} 回、何も起きない {lost} 回")
        print(f"それ以外の動き（誤った語・番地、2 回動く、止まる、異常の印） {len(bad)} 件", *bad, sep="\n  ")
        raise SystemExit(bool(bad))
    if "slip16" in sys.argv:
        tally, bad = {}, []
        with Pool(3) as pool:
            for rate, right, wrong, b in pool.imap_unordered(slip16, [(p, i) for p in (1.0, 0.5) for i in (1, 2, 3)]):
                t = tally.setdefault(rate, [0, 0]); t[0] += right; t[1] += wrong; bad += [b] * bool(b)
        for rate, (right, wrong) in sorted(tally.items()):
            print(f"U16 が {rate:.0%} の割合で後の値を取り込む: 入力語が正しい {right} 回、上から 2 桁目に 2 つ下の桁の前の値が入った {wrong} 回")
        print(f"見立てと違う動き（別の語、番地や記憶が変わる、止まる、異常の印） {len(bad)} 件", *bad, sep="\n  ")
        raise SystemExit(bool(bad))
    n = next((int(a) for a in sys.argv[1:] if a.isdigit()), 12)
    pairs, loose, cpos, dpos, same, pw, bad, lost, vague, blk = {}, {}, {}, {}, {}, {}, [], 0, 0, {}
    with Pool(3) as pool:
        for b, p, lo, cp, dp, sm, w, ls, vg, bk in pool.imap_unordered(job, [(k, i) for k in ("keys", "chord", "race", "miss") for i in range(1, n + 1)]):
            bad += [b] * bool(b); lost += ls; vague += vg
            for k, (edges, moved) in bk.items(): t = blk.setdefault(k, [0, 0]); t[0] += edges; t[1] += moved
            for k, (a, z, c) in p.items():
                a0, z0, c0 = pairs.get(k, (W, 0, 0)); pairs[k] = (min(a, a0), max(z, z0), c + c0)
            for k, v in lo.items(): loose[k] = min(loose.get(k, W), v)
            for src, dst in ((cp, cpos), (dp, dpos), (sm, same)):
                for k, v in src.items(): dst.setdefault(k, set()).update(v)
            for k, v in w.items(): pw[k] = min(pw.get(k, 10**9), v)
    print(f"種 {n}（1 個ずつ・同時押し・RUN と WI の競合・読み返しが合わない場合）。操作の外れ {len(bad)}、元をたどれなかった変化 {lost}、元の縁を 1 つに絞れなかった変化 {vague}")

    print("\n== 1. 同じ元の縁から出て、時計の縁の前後 2 µs に入るデータの変化")
    undecided = unknown = cross = 0
    for (r, d, c, side, hd, hc), (a, z, cnt) in sorted(pairs.items(), key=lambda x: (int(x[0][0][1:]), x[0][1])):
        line = f"{r}.{d}（時計 {c} 番 {ICS[r][1][c]}）{side} {a}〜{z} ns ×{cnt}: データ {hops(hd)} ／ 時計 {hops(hc)}"
        if side != "後" or hc or r not in DS or any(x not in DS for x, _ in hd):
            unknown += 1; print(line, "→ 資料の表に無い組。手で見る"); continue
        th = DS[r][1]["th"]
        lo = [DS[x][1]["lo"] for x, _ in hd]; typ = sum(DS[x][1]["typ"] for x, _ in hd)
        if th == 0 and hd[0][0] == r: verdict = "資料で成り立つ（送る FF と受ける FF が同じ IC。保持時間 0 ns）"
        elif th == 0: cross += 1; verdict = f"時計の線を {r} へ先に（か同時に）届ける配線が条件（送る FF は別の IC の {hd[0][0]}。保持時間 0 ns、前段の最小の遅れは資料に無く、代表 {typ} ns）"
        elif None not in lo and sum(lo) >= th: verdict = "資料で成り立つ"
        else: undecided += 1; verdict = f"資料では決まらない（前段の最小の遅れが載っていない）。代表値では {typ} − {th} = +{typ - th} ns"
        print(line, "→", verdict)

    # 配線から数えた「同じ時計の線で動く FF の出力 → 組合せ回路 → FF のデータ」が、全部上の表に出ていること
    wired = {(r, d, c, src) for r, (part, pin) in ICS.items() for d, c in FF.get(part, ()) + LATCH.get(part, ())
             for src in cone(pin[d], set())[0] if pin[c] in {ICS[src[0]][1][i] for i in DEPS[ICS[src[0]][0]][src[1]][:1 if ICS[src[0]][0] != "74x193" else 3]}}
    seen = {(r, d, c, hd[0]) for (r, d, c, side, hd, hc) in pairs if hd}
    shut = 0
    for k in sorted(wired - seen):
        r, d, c, src = k
        gate, (edges, moved) = BLOCKED.get(k), blk.get(k, (0, 0))
        if gate and src not in cone(ICS[r][1][d], {gate})[0] and edges and not moved:
            shut += 1; print(f"配線にあるが、時計の縁では通らない: {src[0]}.{src[1]} → {r}.{d}（時計 {ICS[r][1][c]}）。{gate} を切ると配線の経路が無くなり、縁の {edges} 回とも、{ICS[src[0]][1][src[1]]} を逆にしても {gate} は変わらない")
        else: unknown += 1; print(f"配線にあるが操作では動かなかった: {src[0]}.{src[1]} → {r}.{d}（時計 {ICS[r][1][c]}）")
    for r, d, c, src in sorted(seen - wired): print(f"表にあるが配線からは数えていない: {src[0]}.{src[1]} → {r}.{d}（時計 {ICS[r][1][c]}）")
    unknown += len(seen - wired)
    print(f"配線から数えた、同じ時計の線で動く FF どうしの経路は {len(wired)} 本。上の表に出たもの {len(wired & seen)} 本、時計の縁では通らないもの {shut} 本、どちらでもないもの {len(wired ^ seen) - shut} 本")

    print("\n== 2. FF ごとの、時計の縁とデータの変化の走査位置（P は 1 区間の中の刻み 0〜7、S は区間 0〜31）")
    odd = 0                                    # 同じ周の同じ位置で動いたのに、1 の表に出ていない組
    for (r, d, c), dp in sorted(dpos.items(), key=lambda x: (int(x[0][0][1:]), x[0][1])):
        cp = cpos.get((r, c), set())
        both, near = same.get((r, d, c), set()), {a for a in dp & cp if isinstance(a, int)}
        note = f" ／ 同じ周の同じ位置 {spots(both)}" if both else " ／ 位置は重なるが、同じ周で動いた回は無い" if near else ""
        print(f"{r}.{d} {ICS[r][1][d]}: 時計 {ICS[r][1][c]} = {spots(cp)} ／ データ = {spots(dp)}{note}")
        odd += bool(both) and not any(k[:3] == (r, d, c) for k in pairs)

    print("\n== 3. 時計と無関係に変わる線が、データの元に入っている FF（配線から）")
    for r, (part, pin) in sorted(ICS.items(), key=lambda x: int(x[0][1:])):
        for d, c in FF.get(part, ()) + LATCH.get(part, ()):
            ext = cone(pin[d], set())[1]
            if ext: print(f"{r}.{d} {pin[d]}（時計 {pin[c]}）← {' '.join(sorted(ext))}")
    for k, v in sorted(loose.items()): print(f"  操作の中で 2 µs 以内に重なった例: {k[0]}.{k[1]} {k[3]} {v} ns（データの元 {k[4]}、時計の元 {k[5]}）")

    print("\n== 4. 時計・消去の足の、いちばん短いパルス [ns]（H の幅・L の幅）")
    for r, (part, pin) in sorted(ICS.items(), key=lambda x: int(x[0][1:])):
        row = [f"{p} 番 {pin[p]} {pw.get((r, p, 1), '—')}・{pw.get((r, p, 0), '—')}" for p in PULSE.get(part, ()) if pin[p] not in ("VCC", "GND")]
        if row: print(f"{r}: " + "、".join(row))
    print(f"\n資料で決まらない経路 {undecided} 件、時計の届く順が条件の経路 {cross} 件、配線にあるが時計の縁では通らない経路 {shut} 件、表に無い組 {unknown} 件、同じ周の同じ位置で動いたのに 1 の表に無い組 {odd} 件")
    raise SystemExit(bool(bad or lost or unknown or odd))
