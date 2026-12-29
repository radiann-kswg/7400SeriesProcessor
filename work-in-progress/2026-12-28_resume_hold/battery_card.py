"""電池の側の回路（B12・B14・B15 と MOSFET 8 個）だけの回路図の下書き。card.json と足した部品の pinspec を書き出す（審査前、採用していない）。
図の端子だけから動きを照合し、足の開放と短絡を 1 か所ずつ試す。
    python3 -B battery_card.py            card.json・pinspec と、生成器の検査、動きの照合
    python3 -B battery_card.py 出力先     さらに配線表と回路図を書き、kicad-cli があれば ERC
    python3 -B battery_card.py 出力先 --図だけ   図と生成器の検査だけ（動きの照合と故障 1 か所の試験〈約 4 分〉を飛ばす）
番地 8 bit と期待値 16 bit も電池で保つ形（word_hold.py）の図も card24.json と loader_hold24 に書く。写しの所は生成器の検査だけで、動きの照合と故障の試験は止める印の範囲（card.json と、card24.json に入れた closed.py の直し C〈MOSFET 3 個〉を足した形）。
接続口 X1 は図の境目で、実物には無い（ローダの基板の中で、ほかの IC につながる）。hw/ には何も書かない。"""
import itertools, json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent; ROOT = HERE.parents[1]; CARD = "loader_hold"
sys.path[:0] = [str(ROOT / "scripts"), str(HERE.parent / "2026-12-22_nixie_iso")]
import gen_card
from build_iso import P, ic, spec, two

SIG = "SETC", "REL2", "DONE", "REL3", "DONE2"; LOW = {n: n + "_G" for n in SIG}
PULL = {"HOLD_n": ("SETC",), "FREE1_n": ("REL2", "DONE"), "FREE2_n": ("REL3", "DONE2", "Q1")}    # battery.py の PULL と同じこと


def specs():
    return [spec("NMOS-SGD", "onsemi 2N7000/D Rev. 8 (2011-04), p.1", [("S", P), ("G", P), ("D", P)], 90,
                      "2N7000G。p.1 の外形の図（TO-92、CASE 29 STYLE 22）を目視: 1 = Source、2 = Gate、3 = Drain。印字の面を手前、足を下にして左から 1・2・3。別のメーカーの品を使うときは照合し直す", "2026-12-28"),
            spec("MCP111-TO92", "Microchip DS20001889F, p.1", [("VOUT", P), ("VDD", P), ("VSS", P)], 50,
                 "p.1 の TO-92 の図の並び（VOUT・VDD・VSS）を目視。番号は回路図の中だけの仮のもの。図を上から見たものか足の側から見たものかを確かめるまで基板にしない", "2026-12-28")]


SKIP = ("BT1", "R14", "D1", "C9", "C10", "B14", "B15")    # 電源の側。故障 1 か所の試験では電池の線が 2.4 V より上にあるとする


def fet(ref, role, wires): return ic(ref, "NMOS-SGD", "2N7000（候補）", role, wires)


def card():
    c = [ic("B12", "74x132", "SN74HC132N", "止める印。NAND 2 個ずつで、走ってよい（Q1）と書いてよい（Q2）を逆の向きに覚える",
            "FREE1_n Q1B Q1 HOLD_n Q1 Q1B GND Q2 HOLD_n Q2B Q2B FREE2_n Q2 VBK") | dict(supply="VBK"),
         ic("B14", "MAX691A", "MAX691ACPE", "主電源と電池の切替、主電源が低い間は RESET_n を L にする。使わない足は pmem の U10 と同じ扱い",
            "VBAT VBK VCC GND NC NC GND VBK GND NC NC NC GND NC RESET_n NC", n5="未使用出力", n6="未使用出力", n10="未使用出力", n11="監視タイマを使わないため指定どおり開放（Pin Description 11）", n12="未使用出力", n14="未使用出力", n16="未使用出力"),
         ic("B15", "MCP111-TO92", "MCP111-240", "電池の線が 2.262〜2.378 V を下回ると HOLD_n を L に引く", "HOLD_n VBK GND"),
         fet("Q1H", "HOLD の合図で引く（上）", "HOLD_S SETC_G HOLD_n"), fet("Q2H", "主電源が低い間は引かせない（下）。FREE の線とは共用しない", "GND RESET_n HOLD_S"),
         fet("Q3F", "1 の道: 解除の合図（上）", "FREE1_S REL2_G FREE1_n"), fet("Q4F", "1 の道: B1 が 256 語を数えた", "FREE_S DONE_G FREE1_S"),
         fet("Q5F", "2 の道: 2 つ目の接点の解除の合図（上）", "FREE2_S REL3_G FREE2_n"), fet("Q6F", "2 の道: B10 が 256 語を数えた", "FREE2_T DONE2_G FREE2_S"),
         fet("Q8F", "2 の道: 1 の道が済んでいる（Q1 が H）", "FREE_S Q1 FREE2_T"), fet("Q7F", "主電源が低い間は引かせない（下）。FREE の 2 本で共通", "GND RESET_n FREE_S")]
    for i, n in enumerate(PULL, 1):
        c += [two("R", f"R{i}", "100k", f"{n} の引上げ。電池の線へ", "VBK", n), two("C", f"C{i}", "1n", f"{n} を電池の線と一緒に動かす。GND へは付けない", "VBK", n)]
    for i, (n, g) in enumerate(LOW.items(), 4):
        c += [two("R", f"R{i}", "10k", f"{n} の RC。約 5 ms", n, g), two("C", f"C{i}", "470n", f"{n} の RC。220 nF より小さくしない", g, "GND"),
              two("R", f"R{i + 5}", "1M", f"{n} が来ないときにゲートを L にする。値は仮", g, "GND")]
    c += [two("BT", "BT1", "3x NiMH", "外付けの 3 直列。1 番が正。基板の上では充電しない（D110）", "BAT_POS", "GND"), two("R", "R14", "220 5%", "電池側の突入の制限", "BAT_POS", "BAT_R"),
          two("DIODE", "D1", "1N4148", "電池への逆流止め", "VBAT", "BAT_R"), two("C", "C9", "1u", "電池の線が下がる速さを抑え、B15 が間に合うようにする", "VBK", "GND"), two("C", "C10", "0.1u", "B14 の主電源", "VCC", "GND"),
          two("R", "R15", "1M", "B14.15 が開いたとき、MOSFET を切ったままにする（印が動かず、書けない側）。値は仮", "RESET_n", "GND")]
    return dict(card=CARD, title="ローダの止める印（電池で保つ側だけ）の下書き", roles=["LOADER"], status="draft",
                notes=["審査前。hw/ に入れない。部品は採用していない。", "X1 は図の境目で、実物の接続口ではない。", "SETC・REL2・DONE・REL3・DONE2 を出す門と、Q1・Q2・Q2B を受ける門（SN74AHCT08N・SN74AHCT02N・SN74AHCT132N・SN74AHCT32N）は主電源の側で、この図には無い。"],
                nets={"VBK": "電池で保つ線（B14 の VOUT）", "VBAT": "電池の線。逆流止めの後", "BAT_POS": "電池の正", "BAT_R": "突入の制限の後", "RESET_n": "主電源が低い間だけ L（B14）", "HOLD_n": "L で HOLD（走れない・書いてよい）", "FREE1_n": "L で Q1 を H にする", "FREE2_n": "L で Q2 を L にする",
                      "Q1": "走ってよい（B8.10・B17.3 へ）", "Q1B": "Q1 の反転", "Q2": "書いてよい（B13.1・2 へ。走る側が反転して使う）", "Q2B": "Q2 の反転（B9.4 へ。書く側が使う）", "SETC": "HOLD にする合図", "REL2": "解除の合図（1 の道）", "DONE": "B1 が 256 語を数えた", "REL3": "解除の合図（2 の道、別の接点）", "DONE2": "B10 が 256 語を数えた",
                      "HOLD_S": "HOLD_n の MOSFET の間", "FREE1_S": "FREE1_n の MOSFET の間", "FREE2_S": "FREE2_n の MOSFET の間（上）", "FREE2_T": "FREE2_n の MOSFET の間（下）", "FREE_S": "FREE の 2 組の下"} | {g: f"{n} のゲート" for n, g in LOW.items()},
                connector=dict(ref="X1", note="図の境目。実物には無い", signals=["VCC", "GND", *SIG, "Q1", "Q2", "Q2B"]), components=c)


def fold(d):
    """closed.py の直し C: 電源を入れた直後（POR が H の間）、FREE でない形（Q2 か Q1B が H）はどれも HOLD へ戻す。"""
    d["components"] += [fet("Q10H", "直し C: 書いてよい（Q2 が H）なら HOLD へ", "POR_S Q2 HOLD_n"), fet("Q11H", "直し C: 走ってよくない（Q1B が H）なら HOLD へ", "POR_S Q1B HOLD_n"), fet("Q12H", "直し C: 電源を入れた直後だけ", "GND POR POR_S"),
                        two("R", "R22", "1M", "POR が来ないときにゲートを L にする。値は仮", "POR", "GND")]
    d["nets"] |= {"POR": "電源を入れた直後だけ H（元のローダの初期化）", "POR_S": "直し C の MOSFET の間"}; d["connector"]["signals"].append("POR"); return d


def card24():
    """card() に、写し M1〜M3（番地と期待値）と、主電源が低い間に出力を切り離す MOSFET、B14 の CE の門を足す。"""
    d = fold(card()); by = {x["ref"]: x for x in d["components"]}; LD, WC, LC, AC = ([f"{n}{i}" for i in range(k)] for n, k in (("LD", 16), ("WC", 16), ("LC", 8), ("AC", 8)))
    def reg(ref, role, D, Q): return ic(ref, "74x374", "SN74HC374N", role, f"KOE_n {Q[0]} {D[0]} {D[1]} {Q[1]} {Q[2]} {D[2]} {D[3]} {Q[3]} GND HCK {Q[4]} {D[4]} {D[5]} {Q[5]} {Q[6]} {D[6]} {D[7]} {Q[7]} VBK") | dict(supply="VBK")
    by["B14"]["pins"] |= {"13": "WK_n", "12": "HCK"}; by["B14"]["nc"].pop("12"); by["C9"].update(value="10u")
    d["components"] += [reg("M1", "期待値の下位", LD[:8], WC[:8]), reg("M2", "期待値の上位", LD[8:], WC[8:]), reg("M3", "番地", LC, AC),
                        fet("Q9F", "主電源がある間だけ写しの出力を出す", "GND RESET_n KOE_n"), two("R", "R16", "100k", "KOE_n の引上げ。電池の線へ", "VBK", "KOE_n"),
                        *(two("R", f"R{17 + i}", "10k", f"LC{4 + i} の引上げ。U18 が SN74LS193N のとき、HC の H に届かせる", "VCC", f"LC{4 + i}") for i in range(4)),
                        *(two("DIODE", f"D{2 + i}", "1N4148", f"B14 が RESET_n を L にしている間、{n} を上げない（初期化が写しの出力より先に解けない）", "RC_HOLD", n) for i, n in enumerate(("POR_RC", "RC2"))),
                        two("R", "R21", "1k", "POR_RC・RC2 の 1 uF を抜く電流の制限", "RC_HOLD", "RESET_n"),
                        *(two("C", f"C{11 + i}", "0.1u", f"M{1 + i} の電源", "VBK", "GND") for i in range(3))]
    d["nets"] |= {"WK_n": "写しを取る合図（B18.3 = WI_n OR OWN_n）", "HCK": "WK_n を B14 の CE の門に通したもの。主電源が低い間は H のまま", "KOE_n": "写しの出力の許可。主電源が低い間は H", "POR_RC": "電源投入の初期化の RC（元のローダ）", "RC2": "2 つ目の初期化の RC", "RC_HOLD": "RESET_n で 2 本の RC を L に保つ所"} | {n: "書く語" for n in LD} | {n: "語の写し" for n in WC} | {n: "番地" for n in LC} | {n: "番地の写し" for n in AC}
    d["connector"]["signals"] += ["WK_n", "POR_RC", "RC2", *LD, *LC, *WC, *AC]; return d | dict(card=CARD + "24", title=d["title"].replace("だけ", "と、番地・期待値の写し"))


class Need(Exception): pass


def settle(d, inp, q, opened=None, short=None, guess=()):
    """図の端子だけから落ち着く先の線のレベルを求める。opened = (部品, 足) を外し、short = (線, 線) をつなぐ。決まらない線は Need で知らせ、呼ぶ側が L と H の両方を試す。
    強さ: 門・入力・電源と、通っている MOSFET が 3、10 kΩ が 2、100 kΩ が 1、1 MΩ が 0。コンデンサは直流では切れているとする。"""
    part = {x["ref"]: {k: (f"{x['ref']}.{k}" if (x["ref"], k) == opened else n) for k, n in x["pins"].items() if n != "NC"} | {"kind": x.get("kind", x.get("part")), "value": x.get("value")} for x in d["components"] if x["ref"] not in SKIP}
    guess = dict(guess); v = dict(zip(("Q1", "Q1B", "Q2", "Q2B"), q)); nets = {n for p in part.values() for k, n in p.items() if k.isdigit()} | set(inp); b = part["B12"]; seen = []
    for _ in range(40):
        drive = [(n, x, 3) for n, x in dict(inp, GND=0, VBK=1, VCC=1).items()] + [(b[y], 1 - (v.get(b[a], 1) & v.get(b[c], 1)) if _ else v.get(b[y], 1), 3) for a, c, y in (("1", "2", "3"), ("4", "5", "6"), ("10", "9", "8"), ("12", "13", "11"))]
        link = [(short, 3)] if short else []
        for r, p in part.items():
            if p["kind"] == "NMOS-SGD" and v.get(p["2"], 0): link.append(((p["1"], p["3"]), 3))
            if p["kind"] == "R" and p["value"] in ("10k", "100k", "1M"): link.append(((p["1"], p["2"]), {"10k": 2, "100k": 1, "1M": 0}[p["value"]]))
        new = {}
        for n in sorted(nets):
            best = {n: 3}; todo = [n]                                             # n から見た、つながりの強さ（いちばん弱い所）。電源と門の先へは通り抜けない
            while todo:
                a = todo.pop()
                if a != n and any(a == m for m, _x, _s in drive): continue
                for (x, y), w in link:
                    for f, t in ((x, y), (y, x)):
                        if f == a and min(best[a], w) > best.get(t, -1): best[t] = min(best[a], w); todo.append(t)
            hit = [(best[m], x) for m, x, _s in drive if m in best]; top = max((w for w, _x in hit), default=-1); xs = {x for w, x in hit if w == top}
            if len(xs) != 1:
                if n not in guess: raise Need(n)
                xs = {guess[n]}
            new[n] = xs.pop()
        if new == v: return v
        if new in seen: return {n for n in new if any(o[n] != new[n] for o in seen[seen.index(new):])}      # 振動。動いている線を返す
        seen.append(new); v = new
    raise RuntimeError("落ち着かない")


def reach(d, inp, q, **fault):
    """落ち着く先を全部返す。FF の 2 本が同時に放されて振動するときは、どちらに転ぶこともあるとして、動いている FF を両方の値から始め直す。それでも落ち着かないものは、動いている FF がどの値にもなりうるとし、wild の印を付ける。"""
    out, todo = [], [((), q)]
    while todo:
        g, at = todo.pop()
        try: v = settle(d, inp, at, guess=g, **fault)
        except Need as e: todo += [(g + ((e.args[0], x),), at) for x in (0, 1)]; continue
        if isinstance(v, dict): out.append(v)
        else:
            new = [a + b for a in (((0, 1), (1, 0)) if v & {"Q1", "Q1B"} else (q[:2],)) for b in (((0, 1), (1, 0)) if v & {"Q2", "Q2B"} else (q[2:],)) if a + b != q] if at == q else []
            if new: todo += [(g, x) for x in new]
            else:                                                                  # それでも落ち着かない線は、どの値もありうるとする
                both = lambda names, now: ((0, 1), (1, 0), (1, 1)) if v & set(names) else (now,)
                out += [dict(zip(("Q1", "Q1B", "Q2", "Q2B"), a + b), wild=1) for a in both(("Q1", "Q1B"), at[:2]) for b in both(("Q2", "Q2B"), at[2:])]
    return out


def every(d, ban=False):
    names = (*SIG, "RESET_n", *(["POR"] if "POR" in d["nets"] else []))
    for t in itertools.product((0, 1), repeat=len(names)):
        i = dict(zip(names, t))
        if not (ban and (i["REL2"] and i["DONE"] or i["REL3"] and i["DONE2"])): yield i


def moves(d):
    """故障なし: 合図と覚えている値の全部の組で次の値を求め、決まりと比べる。"""
    bad = n = 0
    for i, q in itertools.product(every(d), ((0, 1, 1, 0), (1, 0, 0, 1), (1, 0, 1, 0))):
        on = i["RESET_n"]; hold = i["SETC"] & on | i.get("POR", 0) & (q[1] | q[2]); one = i["REL2"] & i["DONE"] & on; q1 = one | (q[0] & (1 - hold)); two = i["REL3"] & i["DONE2"] & q1 & on; want = q1, hold | (q[2] & (1 - two))
        n += 1; bad += any("wild" in v or (v["Q1"], v["Q2"]) != want or any(v[k] != 1 - (on & all({**v, **i}[s] for s in by) | (k == "HOLD_n") & i.get("POR", 0) & (v["Q2"] | v["Q1B"])) for k, by in PULL.items()) for v in reach(d, i, q))
    print(f"動きの照合 {n} 通り、違い {bad}"); return bad


def singles(d):
    """足 1 本の開放と、隣り合う足・部品の 2 本の足の短絡を 1 か所ずつ。HOLD から、どちらの道でも解除の合図と 256 語の印がそろわない入力だけを何度でも与えて、走ってよい形（Q1 = H・Q2 = L）に届くか。"""
    part = {x["ref"]: x for x in d["components"]}; todo = [("足が開く", dict(opened=(r, k)), f"{r}.{k}") for r, x in part.items() for k, n in x["pins"].items() if n != "NC" and r not in SKIP]
    done = set()
    for r, x in part.items():
        ks = sorted(x["pins"], key=int)
        for a, b in list(zip(ks, ks[1:])) + ([(ks[0], ks[2])] if len(ks) == 3 else []):
            pair = tuple(sorted((x["pins"][a], x["pins"][b])))
            if pair[0] != pair[1] and "NC" not in pair and pair not in done and not {"BAT_POS", "BAT_R", "VBAT"} & set(pair) and set(pair) not in ({"VBK", "GND"}, {"VCC", "GND"}, {"VBK", "VCC"}): done.add(pair); todo.append(("短絡", dict(short=pair), "—".join(pair)))
    bad = []; swing = set()
    for what, f, name in todo:
        seen, new = set(), {(0, 1, 1, 0)}
        while new:
            q = new.pop(); seen.add(q)
            for i in every(d, ban=True):
                for v in reach(d, i, q, **f):
                    if "wild" in v: swing.add(name)
                    if v["Q1"] and not v["Q2"] and name not in bad: bad.append(name); print(f"  {what} {name}: {i} で走ってよい形になる")
                    t = tuple(v[k] for k in ("Q1", "Q1B", "Q2", "Q2B"))
                    if t not in seen: new.add(t)
    print(f"故障 1 か所 {len(todo)} 通り（開放 {sum(w == '足が開く' for w, *_ in todo)}、短絡 {sum(w == '短絡' for w, *_ in todo)}）、照合の前に走ってよい形になったもの {len(bad)}、線が落ち着かず、どの値もありうるとして見たもの {len(swing)}"); return bad


if __name__ == "__main__":
    (HERE / "pinspec").mkdir(exist_ok=True); bad = 0
    def dump(p, x): p.write_text(json.dumps(x, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    for s in specs(): dump(HERE / "pinspec" / (s["part"] + ".json"), s)
    gen_card.PINSPEC_DIRS[:0] = [HERE / "pinspec"]
    for data, name in ((card(), "card.json"), (card24(), "card24.json")):
        dump(HERE / name, data); comps, nets, warnings = gen_card.check_card(data); print(f"{name}: 部品 {len(comps)}、ネット {len(nets)}、警告 {len(warnings)}"); bad += len(warnings)
        for w in warnings: print(" ", w)
        if len(sys.argv) > 1:
            out = Path(sys.argv[1]).resolve(); (out / data["card"]).mkdir(parents=True, exist_ok=True); gen_card.CARDS = out
            gen_card.write_wiring(data["card"], data, comps, nets, warnings); sch = gen_card.write_schematic(data["card"], data, comps); cli = gen_card.find_cli()
            if cli: n = gen_card.run_erc(cli, sch); print(f"ERC 違反 {n} 件"); bad += n
            else: print("kicad-cli が無いので ERC は未実施")
    if "--図だけ" not in sys.argv: 
        for d in (card(), fold(card())): bad += moves(d); singles(d)
    raise SystemExit(bool(bad))
