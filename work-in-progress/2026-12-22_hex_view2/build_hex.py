"""16 進表示の作り直し（D115）。前の下書き ../2026-12-22_panel/cards/hex_view/card.json の表示部を使い、確定値を保持する段を足す。
引数: 回路図の出力先（省くと card.json だけ）。hw/ には何も書かない。"""
import json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CARD = "hex_view2"
BASE = HERE.parent / "2026-12-22_panel"

def ic(ref, part, device, role, wires, **nc):
    pins = {str(i): n for i, n in enumerate(wires.split(), 1)}
    return dict(ref=ref, part=part, device=device, role=role, pins=pins, nc={k[1:]: v for k, v in nc.items()})
def r(ref, value, role, a, b): return dict(ref=ref, kind="R", value=value, role=role, pins={"1": a, "2": b})
def hold(ref, role, oe, src, dst, start):
    d, q = [f"{src}{i}" for i in range(start, start + 8)], [f"{dst}{i}" for i in range(start, start + 8)]
    return ic(ref, "74x574", "HCT574（TTL 入力の CMOS）", role, " ".join([oe, *d, "GND", "SHOW_B", *reversed(q), "VCC"]))

def card():
    c = json.loads((BASE / "cards/hex_view/card.json").read_text(encoding="utf-8"))
    parts = {p["ref"]: p for p in c["components"]}
    # 値を選ぶ 240 の入力を、生の線から保持した値へ付け替える
    for u in ("U1", "U2", "U3"):
        for k, n in parts[u]["pins"].items():
            if n[:2] in ("LA", "PD") and n[2:].isdigit(): parts[u]["pins"][k] = {"LA": "HA", "PD": "HD"}[n[:2]] + n[2:]
    # SHOW の波形を整える（余っていたゲート 2 個）
    p = parts["U9"]; p["role"] = "発振と SHOW の整形"
    p["pins"].update({"5": "SHOW", "6": "SHOW_n", "9": "SHOW_n", "8": "SHOW_B"})
    for k in ("6", "8"): p["nc"].pop(k)
    parts["U8"]["pins"]["5"] = "BLANK"
    # 引上げた線の立上りを、受ける IC（U4・U5）の入力の遷移時間の上限 500 ns に近づける。前の下書きは 10 kΩ。
    # RN2 は、HX の線 1 本（最多 5 本のダイオード）の電流が U4 の試験の電流 4 mA に収まる最小の値。check_drive.py
    for ref, v in (("RN1", "1.2k x4"), ("RN2", "5.6k x7 ±2%")):
        assert parts[ref]["value"].startswith("10k"); parts[ref]["value"] = v
    # Codex の照合（2026-12-23 21:59）を受けた見直し。合否は抵抗の誤差の上側と容量の最大で見る。check_drive.py
    #  1 の字形は 5 本を消す。U4 の出力 1 本では、4 mA に収まる抵抗と 500 ns に収まる抵抗が両立しない。
    #  U5 の余りの 8 回路目で HX1_n の写し（HX1B_n）を作り、5 本のうち 2 本（e・f）をそちらへ移す。U4 の出力 1 本が引くのは 4 本まで。
    #  g は消灯中の形（0）でも 1 でも L なので、引き手の切れ目ができないよう U4 の側に残す
    u5 = parts["U5"]; assert (u5["pins"]["9"], u5["pins"]["11"]) == ("GND", "NC")
    u5["pins"].update({"9": "HX1_n", "11": "HX1B_n"}); u5["nc"].pop("11"); u5["role"] = "セグメントの駆動。8 回路目は HX1_n の写し"
    #  字形のダイオード 34 本は容量 2 pF 以下の型に限る（型番は未定）。セグメントの抵抗は 680 → 750 Ω（LED の順電圧が 1.18 V まで下がっても桁の 7 本が U6 の 40 mA に収まる）
    n = 0
    for p in c["components"]:
        if p.get("kind") == "DIODE" and p["pins"]["1"].startswith("HX"):
            assert p["value"] == "1N4148"; p["value"] = "小信号 Si（容量 2 pF 以下、型番未定）"; n += 1
            if p["pins"] in ({"1": "HX1_n", "2": "SE"}, {"1": "HX1_n", "2": "SF"}): p["pins"]["1"] = "HX1B_n"; n += 100
        if p["ref"] in {f"R{i}" for i in range(11, 18)}: assert p["value"] == "680"; p["value"] = "750"; n += 1
    assert n == 241
    c["components"] += [
        ic("U10", "74x273", "HCT273（TTL 入力の CMOS）", "番地の保持",
           "INIT_n HA0 LA0 LA1 HA1 HA2 LA2 LA3 HA3 GND SHOW_B HA4 LA4 LA5 HA5 HA6 LA6 LA7 HA7 VCC"),
        hold("U11", "読出語の下位の保持", "WRSEL", "PD", "HD", 0), hold("U12", "読出語の上位の保持", "WRSEL", "PD", "HD", 8),
        hold("U13", "入力語の下位の保持", "RDSEL", "LD", "XD", 0), hold("U14", "入力語の上位の保持", "RDSEL", "LD", "XD", 8),
        ic("U15", "74x74", "HCT74（TTL 入力の CMOS）", "読出語と入力語の選択、最初の SHOW までの消灯",
           "INIT_n WR SHOW_B VCC WRSEL RDSEL GND BLANK NC VCC SHOW_B VCC INIT_n VCC", n9="使わない側の出力")]
    c["components"] += [dict(ref=f"C{i+2}", kind="C", value="0.1u", role=f"U{i} の電源", pins={"1": "VCC", "2": "GND"}) for i in range(10, 16)]
    c["components"] += [r("R4", "10k", "J2 が抜けたら SHOW を L", "SHOW", "GND"), r("R5", "10k", "J2 が抜けたら消灯", "INIT_n", "GND"), r("R6", "10k", "J2 が抜けたときの入力を決める", "WR", "GND")]
    # 2 組の 574 が同時に出しても（切替の重なり、U15 の故障）、1 本 3.7 mA・IC 1 個 29 mA までにする。check_time.py
    c["components"] += [r(f"R{21+i}", "1.5k", "直列。2 組の出力が重なったときの電流を抑える", f"XD{i}", f"HD{i}") for i in range(16)]
    c["components"] += [dict(ref=f"RN{3+i}", kind="RN", value="47k x8", role="J2 が抜けたときの入力を決める", pins={"1": "GND", **{str(b+2): f"LD{8*i+b}" for b in range(8)}}) for i in (0, 1)]
    c["card"], c["title"] = CARD, "16 進 6 桁表示（確定した値だけを取り込む形、下書き）"
    c["notes"] = ["D101・D115。Codex の審査前。hw/ に入れない。", "J1 は J12 のリボンの途中に圧接する。J2 はローダの基板から来る。",
                  "SHOW の立上りでだけ表示が変わる。保護処理の間は SHOW を出さない。"]
    c["nets"].update({"LD0..15": "ローダの入力語（桁送りの後）", "HA0..7": "保持した番地", "HD0..15": "保持した 16 bit。読出語か入力語", "XD0..15": "入力語の保持の出力。直列抵抗の手前", "SHOW": "確定の合図。立上りで取り込む",
        "SHOW_n": "整形の途中", "SHOW_B": "整形した確定の合図", "WR": "H で入力語、L で読出語を選ぶ", "WRSEL": "保持した選択。H で入力語", "RDSEL": "WRSEL の反転",
        "INIT_n": "投入時とローダの初期化で L", "BLANK": "最初の SHOW までは H で消灯", "HX1B_n": "HX1_n の写し（U5 の 8 回路目）。1 の字形の e・f を消す"})
    c["nets"]["LA0..7"] = "J12 の番地。保護処理中は通信に使われる"; c["nets"]["PD0..15"] = "J12 のデータ。保護処理中は通信に使われる"
    j2 = [x for b in range(16) for x in ([f"LD{b}"] + (["GND"] if b % 4 == 3 else []))] + ["SHOW", "GND", "WR", "INIT_n", "GND", "GND"]
    c["extra_connectors"].insert(0, dict(ref="J2", note="ローダから。26 極のリボン", signals=j2))
    return c

if __name__ == "__main__":
    data = card()
    (HERE / "card.json").write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    sys.path.insert(0, str(ROOT / "scripts"))
    import gen_card
    gen_card.PINSPEC_DIRS.append(BASE / "pinspec")
    comps, nets, warnings = gen_card.check_card(data)
    # U11・U12 か、直列抵抗を通して U13・U14 のどちらかが常に出す線。生成器は 3 状態の出力を駆動元に数えない。check_hex.py で確かめる
    known = {f"ネット HD{i} に駆動元が無い（直流経路なし）" for i in range(16)}
    assert known <= set(warnings); warnings = [w for w in warnings if w not in known]
    print(f"IC {sum('part' in c['def'] for c in comps)}、部品 {len(comps)}、ネット {len(nets)}、警告 {len(warnings)}（ほかに HD0〜15 の既知の 16 件）")
    for w in warnings: print(" ", w)
    if len(sys.argv) > 1:
        out = Path(sys.argv[1]).resolve(); (out / CARD).mkdir(parents=True, exist_ok=True)
        gen_card.CARDS = out
        gen_card.write_wiring(CARD, data, comps, nets, warnings)
        sch = gen_card.write_schematic(CARD, data, comps)
        cli = gen_card.find_cli()
        if cli:
            n = gen_card.run_erc(cli, sch); print(f"ERC 違反 {n} 件"); warnings += ["ERC"] * n
    raise SystemExit(bool(warnings))
