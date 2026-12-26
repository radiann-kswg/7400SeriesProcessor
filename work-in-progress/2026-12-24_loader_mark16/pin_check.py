"""下書きの配線表の足の番号を、照合済みの端子表（pinspec）と機械で突き合わせる（向き・電源・未接続・書き漏らし）。

    python3 -B pin_check.py [端子表のフォルダ]     既定は collection/pcb-demo/_carrier/pinspec と hw/pinspec（同じ型番なら hw の方）

見るのは、EEPROM の案の 79 個の形（記録の EEPROM 2 個は表の外）と、SRAM の案の手順 24 個の形（共通部の U8・U14 などを含む）。ゲートごとの組と働きは見ない（README 9 章に、読み合わせの結果）。
"""
import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]; CARRIER = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "collection/pcb-demo/_carrier/pinspec"
sys.argv = sys.argv[:1]; sys.path.insert(0, str(ROOT / "work-in-progress/2026-12-25_sram_seq"))
import record_keep as K
import sim_loader

SPEC = {f.stem: json.loads(f.read_text(encoding="utf-8"))["pins"] for d in (CARRIER, ROOT / "hw/pinspec") for f in d.glob("74*.json")}
OUT = ("output", "tri_state", "open_collector")


def check(name, ics, outs):
    n = 0; bad, none = [], set()
    for r, (p, pin) in ics.items():
        if p not in SPEC: none.add(p); continue
        o = outs(r, p)
        for k, x in SPEC[p].items():
            net, d = pin.get(int(k)), x["dir"]; n += 1
            ok = net in (None, {"power": "VCC", "ground": "GND", "nc": "NC"}[d]) if d in ("power", "ground", "nc") else (int(k) in o or net in (None, "NC")) if d in OUT else net not in (None, "NC") and int(k) not in o
            if not ok: bad.append((r, p, k, x["name"], d, net))
    print(f"{name}: IC {len(ics)} 個、足 {n} 本、合わない {len(bad)} 本 {bad or ''}、端子表が無い {sorted(none) or 'なし'}")


if __name__ == "__main__":
    K.init(); s = K.Sim(1, lambda a: 0); check("EEPROM の案、79 個の形", s.ics, lambda r, p: sim_loader.logic(p, lambda n: 1, list(s.q[r]), ()))
    import accept_pin as P
    check("SRAM の案、take+rd+qcd", {r: x for r, x in P.parts("take+rd+qcd").items() if x[0].startswith("74")}, lambda r, p: P.OUTS[p])
