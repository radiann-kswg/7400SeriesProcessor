"""ローダ基板の下書き。card.json を書き出す。引数に出力先を付けると、配線表・回路図・ERC も作る。hw/ には書かない。"""
import json, os, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
C = "書込みの手順（書込みロック付き EEPROM の案）"


def ic(ref, part, device, role, wires):
    pins = {str(i): n for i, n in enumerate(wires.split(), 1)}
    return dict(ref=ref, part=part, device=device, role=role, pins=pins, nc={k: "使わない出力" for k, n in pins.items() if n == "NC"})


def two(kind, ref, value, role, a, b):
    return dict(ref=ref, kind=kind, value=value, role=role, pins={"1": a, "2": b})


def u157(ref, dev, role, sel, a, b, y, g):
    return ic(ref, "74x157", dev, role, f"{sel} {a[0]} {b[0]} {y[0]} {a[1]} {b[1]} {y[1]} GND {y[2]} {b[2]} {a[2]} {y[3]} {b[3]} {a[3]} {g} VCC")


def r(name, lo, n=4):
    return [f"{name}{i}" for i in range(lo, lo + n)]


def parts():
    ld, lc, pd = r("LD", 0, 16), r("LC", 0, 8), r("PD", 0, 16)
    k = r("K", 0)
    u = [
        ic("U1", "74x4060", "SN74HC4060N", "32.768 kHz の水晶発振", "NC NC NC NC NC NC NC GND OSC XO XI GND NC NC NC VCC"),
        ic("U2", "74x393", "HCT 級", "1 区間を 8 つに割る 3 bit と、走査位置 5 bit", "OSC GND P0 P1 P2 S0 GND S4 S3 S2 S1 GND S0 VCC"),
        ic("U3", "74x14", "HC14", "投入時の初期化、スイッチの整形、LBUF_n の反転", "POR_RC POR POR POR_n RUN_K RUNREQ GND RDM RD_K WRM WR_K LBUF LBUF_n VCC"),
        ic("U4", "74x156", "SN74LS156N", "キーの行の選択", "S4 GND S3 ROW7_n ROW6_n NC ROW4_n GND ROW0_n ROW1_n ROW2_n ROW3_n S2 GND S4 VCC"),
        ic("U5", "74x153", "HCT 級", "キーの列の読取り", "GND S1 COL3 COL2 COL1 COL0 HIT_n GND NC GND GND GND GND S0 VCC VCC"),
        # U6・U8 は保持時間 0 ns の 273（Codex の代案、2026-12-23）。使わない D は GND
        ic("U6", "74x273", "SN74HCT273N", "押された位置と「1 個だけ」の記憶", "FCLR_n K0 S0 S1 K1 K2 S2 S3 K3 GND KCK K4 S4 SEEN_n ONE NC GND GND NC VCC"),
        ic("U7", "74x74", "HCT 級", "列の値の取込みと「押された」の記憶", "VCC HIT_n P2 VCC NC HQ GND SEEN_n NC VCC KCK VCC FCLR_n VCC"),
        ic("U8", "74x273", "SN74HCT273N", "前の周の記憶と、実行の許可、周の終わりに取り込んだ RUN", "POR_n IDLE SEEN_n A1_D A1 GO GO_D RUN RUNQ GND UPD NC GND GND NC NC GND GND NC VCC"),
        ic("U9", "74x138", "HCT 級", "走査の終わりの 4 つの合図（P0 が H の間だけ。393 の順送りのひげを避ける）", "P0 S1 S2 P1 FZ_n IDX3 FCLR_n GND NC UPD NC PH3_n NC PH1_n NC VCC"),
        ic("U10", "74x138", "AHCT 級", "機能キーの振り分け", "K0 K1 K2 PH1_n ACC_n K4 NC GND NC NC NC RD_n RI_n WI_n AS_n VCC"),
        ic("U11", "74x11", "HCT 級", "AND", "HQ P1 ONE IDLE EN A1_D GND RDY SEEN_n RDM LOCK_n KCK P2 VCC"),
        ic("U12", "74x27", "HCT 級", "NOR", "PH1_n ACC_n PH3_n LOCK RUNX SHOW GND EN RUNREQ RUN LOCK LDCK K4 VCC"),
        ic("U13", "74x00", "HCT 級", "NAND", "ONE A1 ACC_n RUNREQ RUN GN1 GND GN2 RUNREQ RDY2 GO_D GN1 GN2 VCC"),
        ic("U14", "74x08", "ACT 級（IOH −24 mA）", "RUN_SW の出力ほか", "GO RUNREQ RUN_SW RI_n DONE_n UP_n GND IDX3 P2 S0 BCLR_n DONE_n POR_n VCC"),
        ic("U15", "74x273", "SN74HCT273N", "入力語の下位", "POR_n LD0 K0 K1 LD1 LD2 K2 K3 LD3 GND LDCK LD4 LD0 LD1 LD5 LD6 LD2 LD3 LD7 VCC"),
        ic("U16", "74x273", "SN74AHCT273N", "入力語の上位", "POR_n LD8 LD4 LD5 LD9 LD10 LD6 LD7 LD11 GND LDCK LD12 LD8 LD9 LD13 LD14 LD10 LD11 LD15 VCC"),
        ic("U17", "74x193", "SN74HC193N", "番地の下位", "LD1 LC1 LC0 RD_n UP_n LC2 LC3 GND LD3 LD2 AS_n CO_n BO_n POR LD0 VCC"),
        ic("U18", "74x193", "SN74LS193N", "番地の上位", "LD5 LC5 LC4 BO_n CO_n LC6 LC7 GND LD7 LD6 AS_n NC NC POR LD4 VCC"),
        # 541 の 2 本の許可は別の線。片方は pmem が返す LBUF_n、もう片方はローダ自身の区間の合図（WOE_n・MOE_n・UOE_n。どれも LOE_n が L の間だけ L）。
        # 線 1 本が L に固着しても、要求と許可の両方がそろった間しか PD を出さない（2026-12-24）
        ic("U19", "74x541", "SN74HCT541N", "PD への出力、下位。片方向（所有者 12/23 16:33）", " ".join(["WOE_n", *ld[:8], "GND", *pd[7::-1], "LBUF_n", "VCC"])),
        ic("U20", "74x541", "SN74AHCT541N", "PD への出力、上位", " ".join(["WOE_n", *ld[8:], "GND", *pd[15:7:-1], "LBUF_n", "VCC"])),
        # ここから書込みの手順
        ic("U21", "74x161", "HCT 級", C + "。書く語の番号と待ちの数え。投入時の初期化で 0 にする", "POR_n UPD GND GND VCC GND VCC GND LOCK ERR_n G1 G0 W1 W0 RCO VCC"),
        ic("U22", "74x74", "HCT 級", C + "。書込み中と異常の記憶", "BCLR_n WRM WI_n VCC LOCK LOCK_n GND ERR_n ERR VCC VZ_n NE POR_n VCC"),
        ic("U23", "74x138", "HCT 級", C + "。書く区間と読み返す区間", "W0 W1 S1 ROW6_n ERR LOCK VZ_n GND NC NC LOE_n NC NC NC NC VCC"),
        ic("U24", "74x08", "HCT 級", C + "。AND。周の終わりの 8 区間（FZ_n）もここで作る（引上げの線を ACT で受けない）", "ROW6_n ROW7_n FZ_n RDY LBUF_n RDY2 GND MARK GY3_n LOCK NE EQW_n EQM_n VCC"),
        ic("U25", "74x139", "HCT 級", C + "。PWE_n と、語・印の出力の許可", "LOE_n P0 P1 NC PWE_n NC NC GND MOE_n WOE_n NC NC IDX3 MARK LOE_n VCC"),
        ic("U26", "74x139", "AHCT 級", C + "。書く語の番号と終わりの合図", "LOCK_n G0 G1 NC GY1_n NC GY3_n GND NC NC DONE_n NC EQW_n RCO UPD VCC"),
        ic("U27", "74x02", "HCT 級", C + "。NOR", "CMD LOE_n IDX3 CMDO P2 S0 GND GY1_n CMD ST P2 GND P2_n VCC"),
        u157("U28", "HCT 級", C + "。番地の下位の切替", "CMD", lc[:4], ["P2_n", "P2", "P2_n", "P2"], r("LA", 0), "ST"),
        u157("U29", "AHCT 級", C + "。番地の上位の切替", "CMD", lc[4:], ["P2_n", "P2", "P2_n", "P2"], r("LA", 4), "ST"),
        ic("U30", "74x32", "HCT 級", C + "。印の間は入力語との比較を止める。止まった直後の表示の合図を止める。解錠の型の出力の許可", "LBUF MARK WG RUN RUNQ RUNX GND UOE_n LOE_n IDX3 NC GND GND VCC"),
    ]
    pat = "P2 CMDO P2 CMDO P2 P2_n P2 P2_n"
    mark = [*lc, "G1", "GND", "GND", *["VCC"] * 5]
    for ref, dev, lo, src, oe, role in (("U31", "HCT 級", 0, pat.split(), ("LBUF_n", "UOE_n"), "解錠の型"), ("U32", "AHCT 級", 8, pat.split(), ("LBUF_n", "UOE_n"), "解錠の型"),
                                        ("U33", "HCT 級", 0, mark[:8], ("MOE_n", "LBUF_n"), "印の下位（番地）"), ("U34", "AHCT 級", 8, mark[8:], ("MOE_n", "LBUF_n"), "印の上位（1 回目 F8、2 回目 F9）")):
        u.append(ic(ref, "74x541", dev, C + "。" + role, " ".join([oe[0], *src, "GND", *pd[lo:lo + 8][::-1], oe[1], "VCC"])))
    want = [(f"PD{i}", f"LD{i}") for i in range(16)]
    for ref, dev, g, pairs, y, role in (("U35", "HCT 級", "WG", want[:8], "EQL_n", "読み返しと入力語の比較、下位"), ("U36", "HCT 級", "EQL_n", want[8:], "EQW_n", "読み返しと入力語の比較、上位"),
            ("U37", "HCT 級", "GND", [("PD8", "G1"), ("LBUF_n", "VCC"), ("MARK", "VCC"), *((f"PD{i}", "VCC") for i in range(11, 16))], "EQM_n", "読み返しと印の比較（上位だけ。F8〜FF はどれも HLT）")):
        w = [x for p in pairs for x in p]
        u.append(ic(ref, "74x688", dev, C + "。" + role, " ".join([g, *w[:8], "GND", *w[8:], y, "VCC"])))
    return u


NETS = {
    "XI": "水晶の入力側", "XO": "発振の反転出力", "XT": "水晶の駆動側", "OSC": "32.768 kHz", "P0": "1 区間の中の位置 0", "P1": "1 区間の中の位置 1", "P2": "1 区間の中の位置 2",
    "S0..4": "走査の区間 0〜31", "POR_RC": "投入時の RC", "POR": "投入時と「やり直し」で H", "POR_n": "POR の反転。表示基板の INIT_n",
    "RUN_K": "RUN/STOP の接点", "RD_K": "READ の接点", "WR_K": "WRITE の接点", "RUNREQ": "RUN の要求", "RDM": "READ の位置", "WRM": "WRITE の位置", "LBUF": "LBUF_n の反転", "LBUF_n": "J12。L のときローダが PD へ出してよい",
    "ROW0..4_n": "キーの行。L で選ぶ", "ROW6..7_n": "周の終わりの 4 区間ずつ", "COL0..3": "キーの列。L で押されている", "HIT_n": "選んでいる位置のキーが押されていると L", "HQ": "区間の中ほどで取り込んだ「押されている」", "KCK": "押された位置を記憶する合図",
    "K0..4": "押された位置", "SEEN_n": "この周で 1 回でも押されていれば L", "ONE": "この周で押されたのが 1 個だけなら H", "IDLE": "前の周は全部離れていた", "A1_D": "次の周で受け付けてよい条件", "A1": "前の周で 1 個だけになった", "ACC_n": "受付。1 回の押下につき 1 周だけ L",
    "FZ_n": "周の終わりの 8 区間", "PH1_n": "受け付けたキーを実行", "PH3_n": "表示を更新", "UPD": "周ごとの記憶を更新（立上り）", "FCLR_n": "周の記憶を消す",
    "AS_n": "番地を入れる", "WI_n": "書込みを始める", "RI_n": "番地 +1", "RD_n": "番地 −1", "UP_n": "番地 +1（キーと書込みの完了）", "CO_n": "下位の繰上がり", "BO_n": "下位の繰下がり", "LDCK": "入力語の桁送り",
    "EN": "キーを受け付けてよい", "RDY": "RUN にしてよい（途中）", "RDY2": "RUN にしてよい", "GN1": "GO を保つ側", "GN2": "GO を立てる側", "GO_D": "次の周の GO", "GO": "RUN の許可の記憶",
    "LD0..15": "入力語", "LC0..7": "番地カウンタ", "LK0..15": "LED の陰極",
    "LOCK": "書込み中か異常で H", "LOCK_n": "LOCK の反転", "ERR": "読み返しが違った。やり直しまで保つ", "ERR_n": "ERR の反転", "BCLR_n": "書込み中の記憶を消す", "DONE_n": "3 回とも一致した。番地 +1",
    "G0": "書く語の番号 0", "G1": "書く語の番号 1", "W0": "書く、待つ、待つ、読み返す", "W1": "同上", "RCO": "最後の読み返しの周", "VZ_n": "読み返す区間。立上りで判定", "NE": "読み返しが、入力語とも印とも違えば H", "EQL_n": "下位が一致で L", "EQW_n": "入力語と一致で L（印の間は H）", "EQM_n": "印の間だけ、印と一致で L", "WG": "H で入力語との比較を止める",
    "GY1_n": "1 回目（00 番地）で L", "GY3_n": "3 回目（入力語）で L", "MARK": "1・2 回目（印を書く、確かめる）で H", "CMD": "解錠の 3 バイトの間 H", "CMDO": "解錠の型の奇数側", "IDX3": "4 バイト目", "P2_n": "P2 の反転", "ST": "00 番地を出す", "WOE_n": "入力語を PD へ出す区間（LOE_n が L の間だけ）", "MOE_n": "印を PD へ出す区間（同上）", "UOE_n": "解錠の型を PD へ出す区間（LOE_n と IDX3 の OR）",
    "LE1": "異常の LED", "LE2": "書込み中の LED", "LE3": "一致の LED", "SHOW": "表示基板へ。立上りで取り込む", "RUNQ": "周の終わり（UPD）に取り込んだ RUN", "RUNX": "実行中と、止まってから次の周の終わりまで H。SHOW を止める",
    "LA0..7": "J12。番地", "PD0..15": "J12。命令の語", "LOE_n": "J12。L でローダが PD を使う要求", "PWE_n": "J12。書込み", "RUN_SW": "J12。RUN の要求", "RUN": "J12。本体が実行中",
}


def card():
    comps = parts()
    n = len(comps)
    comps += [two("C", f"C{i}", "0.1u", f"U{i} の電源", "VCC", "GND") for i in range(1, n + 1)]
    comps += [two("Y", "Y1", "32.768 kHz", "走査と書込みの間隔の元", "XI", "XT"), two("R", "R1", "10M", "発振の帰還", "XI", "XO"),
              two("R", "R2", "330k", "水晶の駆動を弱める", "XO", "XT"), two("C", "C50", "15p", "水晶の負荷", "XI", "GND"), two("C", "C51", "15p", "水晶の負荷", "XT", "GND"),
              two("R", "R3", "100k", "投入時の初期化", "VCC", "POR_RC"), two("C", "C52", "1u", "投入時の初期化", "POR_RC", "GND")]
    for i, (name, sw, role) in enumerate((("RUN_K", "SW1", "RUN/STOP。閉で RUN の要求"), ("RD_K", "SW2", "READ/WRITE の READ 側。閉で READ"), ("WR_K", "SW3", "READ/WRITE の WRITE 側。閉で WRITE"))):
        comps += [two("R", f"R{4+i}", "10k", f"{name} の引上げ。断線で切り側", "VCC", name), two("C", f"C{53+i}", "1u", "接点の揺れよけ", name, "GND"), two("SW", sw, "保持式", role, name, "GND")]
    comps += [two("R", "R7", "10k", "J12 が抜けたら実行中とみなす", "VCC", "RUN"), two("R", "R8", "10k", "LBUF_n の断線で出力を止める", "VCC", "LBUF_n")]
    comps += [two("R", f"R{10+i}", "4.7k", "列の引上げ", "VCC", f"COL{i}") for i in range(4)]
    comps += [two("R", f"R{14+i}", "4.7k", "オープンコレクタの引上げ", "VCC", f"ROW{6+i}_n") for i in range(2)]
    names = [f"{i:X}" for i in range(16)] + ["AS", "WI", "RI", "RD"]
    comps += [two("SW", f"K{i+1}", nm, "押しボタン", f"ROW{i >> 2}_n", f"COL{i & 3}") for i, nm in enumerate(names)]
    comps += [two("SW", "SW4", "やり直し", "押しボタン。電源を入れ直したのと同じ初期化。異常の記憶も消える", "POR_RC", "GND")]
    comps += [two("LED", f"D{i+1}", "黄", f"入力語 {i}", f"LK{i}", f"LD{i}") for i in range(16)]
    comps += [dict(ref=f"RN{j+1}", kind="RN", value="1k x8", role="LED の電流", pins={"1": "GND", **{str(b + 2): f"LK{8 * j + b}" for b in range(8)}}) for j in (0, 1)]
    comps += [two("LED", "D17", "赤", "異常", "LE1", "ERR"), two("R", "R16", "1k", "LED の電流", "LE1", "GND"), two("LED", "D18", "黄", "書込み中", "LE2", "LOCK"), two("R", "R17", "1k", "LED の電流", "LE2", "GND"),
              two("LED", "D19", "緑", "PD と入力語が一致", "EQW_n", "LE3"), two("R", "R18", "1k", "LED の電流", "LE3", "VCC")]

    port = json.loads((ROOT / "hw/system.json").read_text(encoding="utf-8"))["ports"]["loader"]["signals"]
    j2 = [x for b in range(16) for x in ([f"LD{b}"] + (["GND"] if b % 4 == 3 else []))] + ["SHOW", "GND", "WRM", "POR_n", "GND", "GND"]
    return dict(card="loader", title="ローダ（キー入力・番地・入力語・書込みの手順、下書き）", roles=[], status="draft", nets=NETS,
                notes=["審査前。hw/ に入れない。発注に使わない。", "U21〜U37 は書込みロック付き EEPROM の案に限る。", "J1 は本体 J12 と同番。J2 は 16 進表示の基板へ（../2026-12-22_hex_view2/ の J2 と同番）。"],
                connector=dict(ref="J1", port="loader", note="本体 J12 と同番の 64 極", signals=port, nc={"61": "両基板とも未接続（D49）"}),
                extra_connectors=[dict(ref="J2", note="16 進表示の基板へ。26 極のリボン", signals=j2)], components=comps)


if __name__ == "__main__":
    data = card()
    (HERE / "card.json").write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    sys.path.insert(0, str(ROOT / "scripts"))
    import gen_card
    gen_card.PASSIVES["Y"] = ("1", "2")
    gen_card.PINSPEC_DIRS += [HERE / "pinspec", HERE.parent / "2026-12-22_panel/pinspec", ROOT.parent / "7400SeriesCollection/pcb-demo/_carrier/pinspec"]
    gen_card.rel = lambda p: Path(os.path.relpath(p, ROOT)).as_posix()
    comps, nets, warnings = gen_card.check_card(data)
    print(f"IC {sum('part' in c['def'] for c in comps)}、部品 {len(comps)}、ネット {len(nets)}、警告 {len(warnings)}")
    for w in warnings: print(" ", w)
    if len(sys.argv) > 1:
        out = Path(sys.argv[1]).resolve(); (out / "loader").mkdir(parents=True, exist_ok=True)
        gen_card.CARDS = out
        gen_card.write_wiring("loader", data, comps, nets, warnings)
        sch = gen_card.write_schematic("loader", data, comps)
        cli = gen_card.find_cli()
        if cli:
            n = gen_card.run_erc(cli, sch); print(f"ERC 違反 {n} 件"); warnings += ["ERC"] * n
    raise SystemExit(bool(warnings))
