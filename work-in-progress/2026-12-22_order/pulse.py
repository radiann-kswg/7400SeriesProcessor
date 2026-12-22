"""D50 最終段の試験回路。引数は本番外の作業用複製。"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEVICES = {"74": "SN74HCT74", "11": "CD74HCT11", "132": "CD74HCT132", "32": "SN74HCT32"}


def build():
    parts = []
    def add(key, role, wires):
        device = json.loads((ROOT / "hw/elec" / (DEVICES[key]+".json")).read_text(encoding="utf-8"))
        pins = {str(i): net for i, net in enumerate(wires.split(), 1)}
        parts.append(dict(ref=f"U{len(parts)+1}", part=device["part"], device=device["device"],
                          role=role, pins=pins, nc={i: "未使用出力" for i, v in pins.items() if v == "NC"}))

    # U1B は許可の最初の立上りだけを通す。失効しても再許可には INIT が要る。
    add("74", "許可の保持と再受付禁止",
        "KEEP ARM GRANT VCC TOKEN NC GND FREE NC VCC GRANT VCC INIT_n VCC")
    # 導通喪失は U1A を消す。開始済みの U2A は次の TICK で終える。
    add("74", "書込みパルスと使用済みの記憶",
        "SAFE GO TICK VCC PULSE WE_n GND UNUSED USED VCC TICK NEXT SAFE VCC")
    add("132", "返りの判定と非同期失効",
        "PWE_n PWE_n RESP LOE_n RESP ACK_n GND PASS_n MON BAD LBUF_n PROBE TOKEN VCC")
    add("11", "電源と固定値と異常の監視",
        "PWR STOP SAFE HOLD PASS_n KEEP GND HOLD FIX Z LOG SAFE INIT_n VCC")
    add("11", "初回の許可条件と監視中の要求",
        "IDLE HOLD LOE_n PWE_n VCC IDLE GND ASK TRACK FIRE PROBE ARM FREE VCC")
    add("32", "監視と再書込みの禁止",
        "ACK_n LBUF_n BAD USED PULSE NEXT GND MON TRACK PULSE NC GND GND VCC")
    add("11", "有効な応答を得た最初の書込みだけ通す",
        "LOE_n RESP ACK ASK TOKEN ACCEPT GND GO ACCEPT UNUSED WE_n ACK VCC VCC")
    # 書込みパルス中は TRACK が早く落ちても応答を監視する。
    for i in range(1, 8):
        parts.append(dict(ref=f"C{i}", kind="C", value="0.1u", role=f"U{i} の電源",
                          pins={"1":"VCC", "2":"GND"}))
    for i, sig in enumerate("INIT_n GRANT TICK PWR STOP FIX Z LOG PROBE TRACK FIRE LOE_n PWE_n".split(), 1):
        pull = sig in ("LOE_n", "PWE_n")
        parts.append(dict(ref=f"R{i}", kind="R", value="10k 5%" if pull else "47k 5%",
                          role="開放時の初期値", pins={"1":"VCC" if pull else "GND", "2":sig}))
    labels = {
        "INIT_n":"取引初期化中 L", "PWR":"両側電源正常かつ断予告なし", "STOP":"停止 T0・リセット解除",
        "FIX":"本体の番地と語が確定", "Z":"ローダ駆動の切離し済み", "LOG":"新規の処理中記録を確認済み",
        "GRANT":"最終許可の縁", "TICK":"書込み幅を定める独立クロック", "PROBE":"折返し確認期間",
        "TRACK":"応答確定後から往復待ち終了まで H", "FIRE":"開始要求", "LOE_n":"J12.19",
        "PWE_n":"J12.21", "LBUF_n":"確認時だけの J12.23 候補", "WE_n":"プログラム用 SRAM 書込み候補",
        "TOKEN":"許可有効。L で完了を禁止", "USED":"前の縁で書込み中だったことを保持", "ARM":"許可の取込値",
        "FREE":"初回受付前", "KEEP":"許可を保持できる", "SAFE":"電源・停止・初期化の積",
        "GO":"次の縁で 1 回書く", "NEXT":"次の使用済み状態", "UNUSED":"未使用",
        "RESP":"PWE_n の反転", "ACK_n":"返り 10 で L", "PASS_n":"監視中の応答喪失で L",
        "HOLD":"固定・切離し・記録済み", "IDLE":"返り 11", "ASK":"確認期間中の要求",
        "BAD":"返りが無効か確認終了", "ACK":"返り 10", "ACCEPT":"有効な要求と許可",
        "MON":"連続監視", "PULSE":"書込み中"}
    return dict(card="d50_pulse", title="書込みの最終許可と 1 パルス（試験用）", roles=[], status="draft",
                notes=["J1 は内部信号の試験境界。既存の J12、U12.11 へ直結しない。"],
                nets=labels, connector=dict(ref="J1", signals="VCC GND INIT_n PWR STOP FIX Z LOG GRANT GND TICK GND PROBE TRACK FIRE LOE_n PWE_n LBUF_n TOKEN USED WE_n GND".split()),
                components=parts)


class Gate:
    """ピンから定常値を求める。非同期 CLR はクロック間でも適用。遅延と準安定は対象外。"""
    def __init__(self, card):
        self.n = dict(VCC=1, GND=0)
        self.gates, self.ffs = [], []
        for c in card["components"]:
            if "part" not in c:
                continue
            p = [None] + [c["pins"][str(i)] for i in range(1, 15)]
            self.n.update(dict.fromkeys(set(p[1:]) - {"VCC", "GND", "NC"}, 0))
            if c["part"] == "74x74":
                for idx in [(1,2,3,4,5,6),(13,12,11,10,9,8)]:
                    clr,d,clk,pre,q,nq = (p[i] for i in idx)
                    assert pre == "VCC"
                    self.ffs.append((clr,d,clk,q,nq))
            else:
                fn = {"74x11": all,"74x32": any,"74x132": lambda a: not all(a)}[c["part"]]
                for idx in ([(1,2,13,12),(3,4,5,6),(9,10,11,8)] if fn is all else
                            [(1,2,3),(4,5,6),(9,10,8),(12,13,11)]):
                    self.gates.append((fn, [p[i] for i in idx[:-1]], p[idx[-1]]))

    def latch(self, q, nq, bit):
        if q != "NC":
            self.n[q] = bit
        if nq != "NC":
            self.n[nq] = 1-bit

    def set(self, **inputs):
        self.n.update(inputs)
        for _ in range(20):
            old = self.n.copy()
            for fn, pins, out in self.gates:
                if out != "NC":
                    self.n[out] = int(fn(self.n[s] for s in pins))
            if old == self.n:
                for clr, _, _, q, nq in self.ffs:
                    if not self.n[clr]:
                        self.latch(q, nq, 0)
                if old == self.n:
                    return
        raise AssertionError("定常状態なし")

    def edge(self, signal):
        old = self.n.copy()
        for clr, d, clk, q, nq in self.ffs:
            if clk == signal:
                self.latch(q, nq, old[clr] & old[d])
        self.set()


if __name__ == "__main__":
    target = Path(sys.argv[1]).resolve()
    if target == ROOT:
        raise SystemExit("検査用の複製を指定する")
    sys.path.insert(0, str(ROOT / "scripts"))
    import gen_card
    import wire_sheet
    wire_sheet.LAYOUT["d50_pulse"] = (
        "A2", (17, 45), [(111, 38), (181, 59), (113, 102), (68, 31),
                         (68, 76), (178, 106), (141, 63)],
        {f"R{i}": (40, 18+7*i) for i in range(1, 14)})
    data = build()
    comps, nets, warnings = gen_card.check_card(data)
    if warnings:
        raise ValueError(warnings)
    output = target/"d50_pulse"
    output.mkdir(parents=True, exist_ok=False)
    (output/"card.json").write_text(json.dumps(data, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    gen_card.write_schematic(data["card"], data, comps, wiring=output)
    print(len(nets), "nets")
