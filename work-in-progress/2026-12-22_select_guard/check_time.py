"""選択の窓（check_select.mjs の tick_live）の遅れの足し算。単位は ns。4.5 V・50 pF の資料の最大値だけ。配線・負荷の差は入れていない。"""
import json
from pathlib import Path
E = Path(__file__).resolve().parents[2] / "hw/elec"
d = lambda n: json.loads((E / f"{n}.json").read_text(encoding="utf-8"))
ff, hct132, sram = d("SN74HCT74"), d("CD74HCT132")["delay_ns"]["gate_max"], d("AS6C6264")["delay_ns"]
Q, SU = ff["delay_ns"]["CLK_Q_max"], ff["timing_ns"]["setup_min"]
AHCT = 10          # SN74AHCT132N、TI SCLS366I 6.6 節（−40〜85 ℃、50 pF、tPLH の最大。tPHL は 8）
CE = 10            # MAX691A CE_IN → CE_OUT（50 Ω・50 pF）。Codex が Rev.12 p.4 を読んだ値
TICK = 500         # Codex の仮の周期
RC = 767.6         # RC が最も早く時間切れにする時間（rc_guard.py の bounds）
for name, g in (("CD74HCT132", hct132), ("SN74AHCT132", AHCT)):
    start = Q + 2 * g + CE            # TICK↑ → OPEN_n → SELH → SEL_n → CE
    off = 3 * g + CE                  # WE_n↓ → RD_n → SELH → SEL_n → CE
    print(f"Y2 = {name}: 選択が始まるまで {start}、書ける幅 {TICK - start} 以上（tCW {sram['tCW']}・tWP {sram['tWP']}）、"
          f"選択が終わるまで TICK から {TICK + start} 以下（RC の最短 {RC}）")
    print(f"  読出し中に WE_n が L に壊れてから選択が外れるまで {off}（tWP {sram['tWP']}）")
    print(f"  DONE が次の TICK に間に合う余り {TICK - (Q + hct132 + Q + g + SU)}")
    assert TICK - start > max(sram["tCW"], sram["tWP"]) and TICK + start < RC
